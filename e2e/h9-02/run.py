#!/usr/bin/env python3
"""H9-02 / #65 — arayüzden seçilen LLM yöntemlerinin gerçek yerel modelle (Ollama) uçtan uca doğrulanması.

Çalışan Compose yığınına (nginx frontend + /api vekili) karşı koşar. Gerçek servisler: PostgreSQL, Redis, Celery
worker, Ollama (``OLLAMA_MODEL``, kurulumda indirilen küçük model), Docker sandbox. Sahte istemci veya API taklidi
yoktur; bulut LLM anahtarı gerekmez ve kullanılmaz.

* LLM-UI — ``llm_ui.cjs``: kullanıcı proje sayfasında yöntemi (LLM tabanlı / Hibrit), sağlayıcıyı (Ollama) ve
           sunucu izin listesindeki modeli seçer, fallback'i kapatır ve analizi başlatır. Analiz bitince özet
           ekranındaki istenen ↔ kullanılan yöntem/model, istem sürümü ve test ayrıntısındaki model bilgisi
           kontrol edilir.
* LLM-API — kayıt API'den doğrulanır: seçilen yöntem/sağlayıcı/model aynen kaydedildi; fallback yok; kullanılan
           model istenenle aynı; LLM etiketli test var; geçersiz testler sandbox'a gönderilmedi, geçerli testler
           gerçekten yürütüldü; düzeltme en fazla bir kez.
* LLM-DB — PostgreSQL'deki ``LlmCall`` kayıtları: yalnızca seçilen sağlayıcı/model, başarılı çağrılar, gerçek gecikme.

Fallback kapalıdır: model başarısız olursa sonuç kural tabanlı üretimle maskelenmez, adım FAIL olur. Model çıktısı
deterministik değildir; bu yüzden belirli bir test sayısı değil, kayıtların kendi içinde ve arayüzle tutarlılığı
doğrulanır.

Kullanım (klonun kökünde, yığın ayaktayken; Playwright NODE_PATH'te):
    python e2e/h9-02/run.py --base http://127.0.0.1:8080 --out <dizin>
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("verify_compose", ROOT / "e2e/h8-01/verify_compose.py")
vc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc)

METHODS = ("DIRECT_LLM", "HYBRID")
TERMINAL_EXEC = {"PASS", "FAIL", "ERROR", "TIMEOUT", "SKIPPED"}
DB_PROBE = (
    "import json, os; from core.models import LlmCall; rid=int(os.environ['TK_RUN']); "
    "q=LlmCall.objects.filter(analysis_run_id=rid); "
    "print('TK_RESULT '+json.dumps({'calls': q.count(), "
    "'pairs': sorted({f'{c.provider}|{c.model}' for c in q}), "
    "'statuses': sorted({c.status for c in q}), "
    "'purposes': sorted({c.purpose for c in q}), "
    "'with_latency': q.filter(latency_ms__gt=0).count()}))"
)


def all_pages(api, token: str, path: str) -> list:
    out, url = [], path
    while url:
        _s, body = api.call("GET", url, token)
        if isinstance(body, list):
            return out + body
        out += (body or {}).get("results", [])
        nxt = (body or {}).get("next")
        url = nxt[nxt.index("/api/"):] if nxt else None
    return out


def db_llm_calls(run_id: int) -> dict:
    res = vc.compose("exec", "-T", "-e", "TK_RUN", "backend", "python", "manage.py", "shell", "-c", DB_PROBE,
                     env={"TK_RUN": str(run_id)})
    marker = [ln for ln in res.stdout.splitlines() if ln.startswith("TK_RESULT ")]
    return json.loads(marker[-1][10:]) if marker else {"error": (res.stderr or res.stdout)[-500:]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8080")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--timeout", type=float, default=900, help="analiz başına üst süre (sn)")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rep, api = vc.Report("h9-02-llm"), vc.Api(args.base)
    rep.data.update({"report": "H9-02 arayüzden seçilen LLM yöntemleri — gerçek Ollama", "issue": "#65"})

    stamp = secrets.token_hex(3)
    user = (f"h902_llm_{stamp}", secrets.token_urlsafe(18))
    vc.create_user(*user)
    token = api.login(*user)
    _s, options = api.call("GET", "/api/analysis-runs/generation-options/", token)
    ollama = next((p for p in (options or {}).get("providers", []) if p.get("provider") == "OLLAMA"), {})
    model = ollama.get("default_model")
    rep.step("LLM-00", "Ollama sunucu izin listesinde ve yapılandırılmış (anahtar/adres dönmez)",
             bool(ollama.get("configured") and model and model in ollama.get("models", []))
             and "11434" not in json.dumps(options),
             {"provider": ollama, "default_provider": (options or {}).get("default_provider")})
    if not model:
        return rep.finish(args.out / "h9-02-llm.json")

    # Kurulum verisi (konu değil): her yöntem için ayrı kontrollü destek_api projesi + bağımsız referans.
    projects = []
    for method in METHODS:
        body, ctype = vc.multipart({"name": f"H9-02 {method} {stamp}", "description": "H9-02 gerçek Ollama"},
                                   "archive", "destek_api.zip", vc.zip_fixture())
        _s, proj = api.call("POST", "/api/projects/", token, raw=body, content_type=ctype, timeout=120)
        for r in json.loads(vc.REFERENCE.read_text(encoding="utf-8")):
            api.call("POST", "/api/reference-requirements/", token, body={**r, "project": proj["id"]})
        projects.append({"method": method, "project": proj["id"]})

    fd, cred = tempfile.mkstemp(prefix="h902-", suffix=".json")
    os.close(fd)
    os.chmod(cred, 0o600)
    Path(cred).write_text(json.dumps({"username": user[0], "password": user[1]}), encoding="utf-8")
    try:
        proc = subprocess.run(["node", str(ROOT / "e2e/h9-02/llm_ui.cjs")], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=args.timeout * len(METHODS) + 300,
                              env={**os.environ, "H902_FRONT": args.base, "H902_CRED": cred, "H902_OUT": str(args.out),
                                   "H902_MODEL": model, "H902_PROJECTS": json.dumps(projects),
                                   "H902_TIMEOUT_MS": str(int(args.timeout * 1000))})
    finally:
        os.unlink(cred)
    try:
        ui = json.loads((args.out / "llm-ui.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ui = {"error": (proc.stderr or "")[-1500:], "runs": []}

    for item in projects:
        method = item["method"]
        u = next((r for r in ui.get("runs", []) if r.get("method") == method), {})
        rid = u.get("run_id")
        rep.step(f"LLM-UI-{method}", f"{method}: arayüzden Ollama + izinli model + fallback kapalı seçilerek başlatıldı;"
                 " özet ve test ayrıntısı gerçek kayıtla aynı model ve istem sürümünü gösteriyor",
                 bool(rid) and all(c.get("ok") for c in u.get("checks", {}).values()) and bool(u.get("checks")), u)
        if not rid:
            continue
        _s, d = api.call("GET", f"/api/analysis-runs/{rid}/", token)
        g = (d or {}).get("generation") or {}
        tests = all_pages(api, token, f"/api/generated-tests/?analysis_run={rid}")
        rows = all_pages(api, token, f"/api/analysis-runs/{rid}/executions/")
        executed = {r["generated_test"] for r in rows}
        valid = [t for t in tests if t["validation_status"] == "VALID"]
        not_valid = [t for t in tests if t["validation_status"] != "VALID"]
        llm_tests = [t for t in tests if t["generation_method"] == "LLM"]
        prompt = (g.get("protocol") or {}).get("prompt_version")
        checks = {
            "kayit_yontem_saglayici_model": (d.get("method"), d.get("llm_provider"), d.get("llm_model"),
                                              d.get("fallback_enabled")) == (method, "OLLAMA", model, False),
            "tamamlandi": d.get("status") == "COMPLETED",
            "kullanilan_yontem_ve_model": (g.get("method_used"), g.get("provider_used"), g.get("model_used"),
                                           g.get("fallback_applied"), g.get("llm_error_code"))
            == (method, "OLLAMA", model, False, ""),
            "istem_surumu_ve_cagri_ayarlari": bool(prompt) and bool(g.get("llm_settings"))
            and all(s.get("prompt_version") == prompt for s in g["llm_settings"]),
            "llm_etiketli_test_var": len(llm_tests) > 0,
            "dogrudan_llm_yalnizca_llm_testi": method != "DIRECT_LLM" or len(llm_tests) == len(tests),
            "gecersiz_test_yurutulmedi": all(t["id"] not in executed and t["latest_execution_status"] is None
                                              for t in not_valid),
            # Yürütmeye yalnızca VALID + execution_ready testler alınır (core/test_execution.eligible_tests).
            "yurutulen_her_test_gecerli": bool(executed) and executed <= {t["id"] for t in valid},
            "yurutme_uc_durumda": bool(rows) and all(r["status"] in TERMINAL_EXEC for r in rows)
            and len(rows) == len(executed),
            "duzeltme_en_fazla_bir": all(t["repair_count"] <= 1 for t in tests),
        }
        rep.step(f"LLM-API-{method}", f"{method}: API kaydı seçimle aynı; fallback yok; geçersiz test yürütülmedi; "
                 "geçerli testler sandbox'ta gerçekten yürütüldü", all(checks.values()),
                 {"run": rid, "checks": checks, "status": d.get("status"), "generation": g,
                  "tests": len(tests), "llm_tests": len(llm_tests), "valid": len(valid),
                  "not_valid": [{"id": t["id"], "validation_status": t["validation_status"]} for t in not_valid],
                  "repaired": sum(1 for t in tests if t["repair_count"]),
                  "executions": dict(sorted({s: sum(1 for r in rows if r["status"] == s)
                                             for s in {r["status"] for r in rows}}.items()))})
        db = db_llm_calls(rid)
        rep.step(f"LLM-DB-{method}", f"{method}: PostgreSQL LlmCall kayıtları yalnızca seçilen Ollama modelini ve "
                 "başarılı, gecikmesi ölçülmüş çağrıları içeriyor",
                 db.get("calls", 0) > 0 and db.get("pairs") == [f"OLLAMA|{model}"] and db.get("statuses") == ["SUCCESS"]
                 and db.get("with_latency") == db.get("calls"), db)

    rep.data["note"] = ("Gerçek yerel LLM (Ollama) çağrısıdır; bulut sağlayıcı (Groq/Gemini) çağrılmaz. Model çıktısı "
                        "deterministik değildir: test sayısı değil, kayıtların ve arayüzün tutarlılığı doğrulanır.")
    return rep.finish(args.out / "h9-02-llm.json")


if __name__ == "__main__":
    sys.exit(main())
