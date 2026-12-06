"""LLM üretim teşhisi (Hafta 1–7 geriye dönük denetimi). Yalnızca GELİŞTİRME fixture'ları kullanılır.

Gerçek ürün yolu: API ile arşiv + referans yükleme → analiz (DIRECT_LLM veya HYBRID, gerçek Ollama) → doğrulama →
gerçek Docker sandbox yürütmesi. Ürün kodu değiştirilmez; yalnızca LLM istemcisi bu süreçte sarmalanarak istem ve
ham model yanıtı kaydedilir. Mühürlü H3-03 kümesi okunmaz.

Kullanım (backend/ içinden, Django ortam değişkenleriyle): python ../experiments/audit_llm_diag/diagnose.py <çıktı>
"""
from __future__ import annotations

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
# PDQ-4B: isteğe bağlı ek referans klasörü; ``<klasör>/<proje>.json`` varsa öğeleri temel referansın ARDINA eklenir.
# Tanımsızsa davranış aynıdır (tarihsel referans dosyaları değiştirilmez).
EXTRA_REFERENCES = Path(os.environ["DIAG_EXTRA_REFERENCES"]) if os.environ.get("DIAG_EXTRA_REFERENCES") else None


def references(name: str) -> list[dict]:
    items = json.loads(PROJECTS[name][1].read_text(encoding="utf-8"))
    extra = EXTRA_REFERENCES / f"{name}.json" if EXTRA_REFERENCES else None
    if extra and extra.exists():
        items += json.loads(extra.read_text(encoding="utf-8"))
    return items


SELECTED = [p for p in os.environ.get("DIAG_PROJECTS", "destek_api,ekipman_api,rota_api").split(",") if p]
METHODS = tuple(os.environ.get("DIAG_METHODS", "DIRECT_LLM").split(","))
MODEL = os.environ.get("DIAG_MODEL", "")
PROVIDER = os.environ.get("DIAG_PROVIDER", "OLLAMA").upper()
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
            if p.is_file() and "__pycache__" not in p.parts:
                z.writestr(f"{name}/{p.relative_to(path).as_posix()}", p.read_bytes())
    return buf.getvalue()


def ok(resp, code):
    assert resp.status_code == code, f"{resp.status_code} != {code}: {resp.content[:400]!r}"
    return resp.json()


def execution_row(e: TestExecution) -> dict:
    return {"status": e.status, "observed_status": e.observed_status, "error_type": e.error_type,
            "error_origin": e.error_origin, "duration_ms": e.duration_ms, "error_summary": e.error_summary,
            "output_excerpt": e.output_excerpt[:3000], "result_details": e.result_details}


def diagnose(name: str, method: str, client: APIClient) -> dict:
    path = PROJECTS[name][0]
    archive = SimpleUploadedFile(f"{name}.zip", zip_project(path, name), content_type="application/zip")
    project = ok(client.post("/api/projects/", {"name": f"diag-{name}-{method}", "archive": archive},
                             format="multipart"), 201)
    for item in references(name):
        ok(client.post("/api/reference-requirements/", {**item, "project": project["id"], "source": "JSON_UPLOAD"},
                       format="json"), 201)
    captured.clear()
    payload = {"project": project["id"], "method": method, "fallback_enabled": False}
    if method != "RULE_BASED":
        payload.update({"llm_provider": PROVIDER, "llm_model": MODEL})
    created = ok(client.post("/api/analysis-runs/", payload, format="json"), 201)
    run = AnalysisRun.objects.get(pk=created["id"])
    rows = []
    for t in GeneratedTest.objects.filter(analysis_run=run).order_by("requirement_code", "id"):
        ex = TestExecution.objects.filter(generated_test=t).order_by("-attempt_number").first()
        calls = list(LlmCall.objects.filter(generated_test=t).values("prompt_tokens", "completion_tokens",
                                                                       "latency_ms", "status", "model"))
        rows.append({"scenario": t.requirement_code, "test_name": t.test_name, "engine": t.generation_method,
                     "db_llm_calls": calls,
                     "db_validation": t.validation_status, "repair_count": t.repair_count,
                     "validation": (t.generation_metadata or {}).get("validation"),
                     "source_code": t.source_code, "original_source_code": t.original_source_code,
                     "execution": execution_row(ex) if ex else None})
    # İstem ↔ test eşlemesi: her istem sürümü test fonksiyon adını AYNEN içerir (v1–v4 "Fonksiyon adı tam olarak",
    # v5 iskeleti "def <ad>("). Önceki "Senaryo kimliği:" deseni v5 istemiyle eşleşmiyordu → llm kaydı boş kalıyordu.
    # Proje adını tutan ``name`` parametresi burada ezilmez (önceki sürümde çıktının "project" alanı son testin adı
    # oluyor, proje bazlı hibrit/F1 hesapları bozuluyordu).
    for r in rows:
        pattern = re.escape(r["test_name"] or "")
        match = [c for c in captured if pattern and re.search(rf"\b{pattern}\b", c["prompt"])]
        r["llm"] = match[0] if len(match) == 1 else None
        r["llm_match_count"] = len(match)
    entries = (((run.processing_metadata or {}).get("generation") or {}).get("inputs") or {}).get("reference", {})
    gen = (run.processing_metadata or {}).get("generation") or {}
    findings = [{"source": f.source, "rule_id": f.rule_id, "classification": f.classification,
                 "owasp": f.owasp_category, "severity": f.severity, "details": f.details,
                 "recommendation_key": f.recommendation_key}
                for f in SecurityFinding.objects.filter(analysis_run=run)]
    return {"project": name, "method": method, "run_status": run.status, "error_code": run.error_code,
            "protocol": gen.get("protocol"), "method_used": gen.get("method_used"), "findings": findings,
            "reference": references(name), "extra_references": str(EXTRA_REFERENCES or ""),
            "fallback_applied": gen.get("fallback_applied"), "diagnostics": gen.get("diagnostics"),
            "llm_calls": LlmCall.objects.filter(analysis_run=run).count(), "captured_llm_calls": len(captured),
            # PDQ-AI (D-5): iskelet protokolünde model yanıtı yalnızca assert olup iskelete yerleştirilen çağrı sayısı.
            "scaffold_assembled": sum(1 for c in gen.get("llm_calls") or [] if c.get("scaffold_assembled")),
            "skipped":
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
            print(name, method, result["run_status"], result["error_code"], len(result["tests"]), flush=True)
        summary[method] = dict(total)
    data = {"commit": os.environ.get("GITHUB_SHA"), "model": f"{PROVIDER}/{MODEL}", "variant": os.environ.get("DIAG_VARIANT"),
            "prompt_version": os.environ.get("LLM_PROMPT_VERSION") or None,
            "direct_reference_filter": os.environ.get("GENERATION_DIRECT_LLM_REFERENCE_FILTER", "true"),
            "summary": summary, "runs": runs}
    text = json.dumps(data, ensure_ascii=False, indent=1, default=str)
    if SECRET.search(text):
        raise SystemExit("kanıtta sır benzeri değer var")
    (out / "diagnostic.json").write_text(text + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
