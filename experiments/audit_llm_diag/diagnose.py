"""LLM üretim teşhisi (Hafta 1–7 geriye dönük denetimi). Yalnızca GELİŞTİRME fixture'ları kullanılır.

Gerçek ürün yolu: API ile arşiv + referans yükleme → analiz (DIRECT_LLM veya HYBRID, gerçek Ollama) → doğrulama →
gerçek Docker sandbox yürütmesi. Ürün kodu değiştirilmez; yalnızca LLM istemcisi bu süreçte sarmalanarak istem ve
ham model yanıtı kaydedilir. Mühürlü H3-03 kümesi okunmaz.

Kullanım (backend/ içinden, Django ortam değişkenleriyle): python ../experiments/audit_llm_diag/diagnose.py <çıktı>
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

from core.generation import providers  # noqa: E402
from core.models import AnalysisRun, GeneratedTest, LlmCall, SecurityFinding, TestExecution  # noqa: E402

H703 = ROOT / "experiments/h7_03_surprise_inputs"
DIAG = ROOT / "experiments/audit_llm_diag"
PROJECTS = {
    "destek_api": (H703 / "fixtures/destek_api", H703 / "references/destek_api.json"),
    "ekipman_api": (H703 / "fixtures/ekipman_api", H703 / "references/ekipman_api.json"),
    "rota_api": (DIAG / "fixtures/rota_api", DIAG / "references/rota_api.json"),
    "siparis_api": (ROOT / "experiments/phase2_dev_corpus/fixtures/siparis_api",
                    ROOT / "experiments/phase2_dev_corpus/references/siparis_api.json"),
    "kurs_api": (ROOT / "experiments/phase2_dev_corpus/fixtures/kurs_api",
                 ROOT / "experiments/phase2_dev_corpus/references/kurs_api.json"),
}
# PyGoat (yalnızca geliştirme modülleri; experiments/pygoat_eval/split.json). Kaynak depoya kopyalanmaz: CI'da sabit
# commit'ten klonlanır (PYGOAT_DIR). Hedef koda dokunulmaz; yalnızca dışarıdan sağlanan kullanıcı fixture'ı (veri)
# arşive eklenir ve özeti kayda yazılır.
PYGOAT = ROOT / "experiments/pygoat_eval"
if os.environ.get("PYGOAT_DIR"):
    PROJECTS["pygoat"] = (Path(os.environ["PYGOAT_DIR"]), PYGOAT / "references/pygoat_dev.json")
EXTRA_FILES = {"pygoat": {"introduction/fixtures/tk_kullanicilar.json": PYGOAT / "fixtures/tk_kullanicilar.json"}}
SELECTED = [p for p in os.environ.get("DIAG_PROJECTS", "destek_api,ekipman_api,rota_api").split(",") if p]
# H10-02 nihai koşu / deneme koşusu (experiments/final_eval): çözülmüş kümenin kökü verilirse yalnızca o kümenin
# uygulamaları koşulur. Ürüne yalnızca ``proje/`` ve ``reference.json`` gider; ``ground_truth.json`` okunmaz.
if os.environ.get("DIAG_SET_DIR"):
    _set = Path(os.environ["DIAG_SET_DIR"])
    PROJECTS = {d.name: (d / "proje", d / "reference.json") for d in sorted(_set.iterdir())
                if (d / "reference.json").is_file()}
    SELECTED = sorted(PROJECTS)
METHODS = tuple(os.environ.get("DIAG_METHODS", "DIRECT_LLM").split(","))
MODEL = os.environ.get("DIAG_MODEL", "")
SECRET = re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ|gsk_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{35}")

captured: list[dict] = []
_original = providers.LLMClient.complete


def _recording(self, system, user):
    comp = _original(self, system, user)
    captured.append({"system": system, "prompt": user, "raw_response": comp.text, "provider": comp.provider,
                     "model": comp.model, "temperature": self.temperature, "max_tokens": self.max_tokens,
                     "prompt_tokens": comp.prompt_tokens, "completion_tokens": comp.completion_tokens,
                     "latency_ms": comp.latency_ms})
    return comp


providers.LLMClient.complete = _recording


def zip_project(path: Path, name: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for p in sorted(path.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts:
                z.writestr(f"{name}/{p.relative_to(path).as_posix()}", p.read_bytes())
        for rel, src in EXTRA_FILES.get(name, {}).items():
            z.writestr(f"{name}/{rel}", src.read_bytes())
    return buf.getvalue()


def ok(resp, code):
    assert resp.status_code == code, f"{resp.status_code} != {code}: {resp.content[:400]!r}"
    return resp.json()


def execution_row(e: TestExecution) -> dict:
    return {"status": e.status, "observed_status": e.observed_status, "error_type": e.error_type,
            "error_origin": e.error_origin, "duration_ms": e.duration_ms, "error_summary": e.error_summary,
            "output_excerpt": e.output_excerpt[:3000], "result_details": e.result_details}


def diagnose(name: str, method: str, client: APIClient) -> dict:
    path, ref = PROJECTS[name]
    archive = SimpleUploadedFile(f"{name}.zip", zip_project(path, name), content_type="application/zip")
    project = ok(client.post("/api/projects/", {"name": f"diag-{name}-{method}", "archive": archive},
                             format="multipart"), 201)
    for item in json.loads(ref.read_text(encoding="utf-8")):
        ok(client.post("/api/reference-requirements/", {**item, "project": project["id"], "source": "JSON_UPLOAD"},
                       format="json"), 201)
    captured.clear()
    payload = {"project": project["id"], "method": method, "fallback_enabled": False}
    if method != "RULE_BASED":
        payload.update({"llm_provider": "OLLAMA", "llm_model": MODEL})
    created = ok(client.post("/api/analysis-runs/", payload, format="json"), 201)
    run = AnalysisRun.objects.get(pk=created["id"])
    rows = []
    for t in GeneratedTest.objects.filter(analysis_run=run).order_by("requirement_code", "id"):
        ex = TestExecution.objects.filter(generated_test=t).order_by("-attempt_number").first()
        rows.append({"scenario": t.requirement_code, "test_name": t.test_name, "engine": t.generation_method,
                     "db_validation": t.validation_status, "repair_count": t.repair_count,
                     "validation": (t.generation_metadata or {}).get("validation"),
                     "source_code": t.source_code, "original_source_code": t.original_source_code,
                     "execution": execution_row(ex) if ex else None})
    # Üretim sırası, planlanan LLM vakalarının sırasıdır: istem içindeki senaryo kimliğiyle eşlenir
    # (v1–v4 "Senaryo kimliği: X", v5_scaffold "Senaryo: X — ...").
    by_scenario = {}
    for c in captured:
        m = re.search(r"Senaryo(?: kimliği)?: ([A-Z0-9][\w-]*)", c["prompt"])
        by_scenario[m.group(1) if m else str(len(by_scenario))] = c
    for r in rows:
        r["llm"] = by_scenario.get(r["scenario"])
    entries = (((run.processing_metadata or {}).get("generation") or {}).get("inputs") or {}).get("reference", {})
    gen = (run.processing_metadata or {}).get("generation") or {}
    findings = [{"source": f.source, "rule_id": f.rule_id, "classification": f.classification,
                 "owasp": f.owasp_category, "severity": f.severity, "details": f.details,
                 "recommendation_key": f.recommendation_key}
                for f in SecurityFinding.objects.filter(analysis_run=run)]
    meta = run.processing_metadata or {}
    timing = {"created_at": run.created_at, "finished_at": run.finished_at,
              "execution": {k: (meta.get("execution") or {}).get(k) for k in ("started_at", "finished_at", "eligible",
                                                                                "collected", "outcome")},
              "llm_latency_ms": sum((c.get("latency_ms") or 0) for c in captured),
              "prompt_tokens": sum((c.get("prompt_tokens") or 0) for c in captured),
              "completion_tokens": sum((c.get("completion_tokens") or 0) for c in captured)}
    coverage = None
    if os.environ.get("DIAG_COVERAGE_IMAGE"):
        sys.path.insert(0, str(ROOT / "experiments/code_coverage"))
        from measure import measure
        try:
            coverage = measure(run, os.environ["DIAG_COVERAGE_IMAGE"])
        except Exception as exc:  # noqa: BLE001 — ölçüm hatası koşu sonucunu değiştirmez; kayda yazılır
            coverage = {"status": "MEASUREMENT_ERROR", "error": f"{type(exc).__name__}: {exc}"[:500]}
    return {"project": name, "method": method, "run_id": run.pk, "timing": timing, "code_coverage": coverage,
            "extra_files": {rel: hashlib.sha256(src.read_bytes()).hexdigest()
                            for rel, src in EXTRA_FILES.get(name, {}).items()}, "run_status": run.status, "error_code": run.error_code,
            "protocol": gen.get("protocol"), "method_used": gen.get("method_used"), "findings": findings,
            "reference": json.loads(ref.read_text(encoding="utf-8")),
            "fallback_applied": gen.get("fallback_applied"), "diagnostics": gen.get("diagnostics"),
            "planned": [{k: e.get(k) for k in ("scenario_id", "role", "user", "expected_status", "endpoint_id")}
                        for e in entries.get("entries", []) if e.get("status") == "PLANNED"],
            "llm_calls": LlmCall.objects.filter(analysis_run=run).count(), "skipped":
            [e for e in entries.get("entries", []) if e.get("status") == "SKIPPED"], "tests": rows}


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    user, _ = get_user_model().objects.get_or_create(username="diag_denetim")
    client = APIClient()
    client.force_authenticate(user=user)
    runs, summary = [], {}
    for method in METHODS:
        total = Counter()
        for name in SELECTED:
            result = diagnose(name, method, client)
            runs.append(result)
            for t in result["tests"]:
                ex = t["execution"]
                key = ex["status"] if ex else f"NOT_EXECUTED_{t['db_validation']}"
                total[key] += 1
                if ex and "NoReverseMatch" in (ex["error_summary"] + ex["output_excerpt"]):
                    total["NoReverseMatch"] += 1
                if not ex:  # F-026: REJECTED_POLICY referans uyuşmazlığı ile güvenlik politikasını birlikte kapsar
                    for issue_type in sorted({i.get("type") for i in (t.get("validation") or {}).get("issues") or []}):
                        total[f"ISSUE_{issue_type}"] += 1
                if t.get("engine") == "RULE_BASED" and method != "RULE_BASED":
                    total["FALLBACK_RULE_BASED"] += 1
            print(name, method, result["run_status"], result["error_code"], len(result["tests"]), flush=True)
        summary[method] = dict(total)
    data = {"commit": os.environ.get("GITHUB_SHA"), "model": f"OLLAMA/{MODEL}", "variant": os.environ.get("DIAG_VARIANT"),
            "prompt_version": os.environ.get("LLM_PROMPT_VERSION") or None,
            "direct_reference_filter": os.environ.get("GENERATION_DIRECT_LLM_REFERENCE_FILTER", "true"),
            "method_key": os.environ.get("DIAG_METHOD_KEY") or None, "rep": os.environ.get("DIAG_REP") or None,
            "summary": summary, "runs": runs}
    text = json.dumps(data, ensure_ascii=False, indent=1, default=str)
    if SECRET.search(text):
        raise SystemExit("kanıtta sır benzeri değer var")
    (out / "diagnostic.json").write_text(text + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
