#!/usr/bin/env python3
"""H8-03 / #60 — Docker dağıtım ortamında AI test üretimi servisinin doğrulanması.

Çalışan bir Compose yığınına (frontend vekili üzerinden API) karşı koşar ve şunları kanıtlar:

* ENV  — worker/backend container'ında bağımlılıklar, sağlayıcı yapılandırma durumu (değer değil, yalnızca
         dolu/boş), Celery işçisi, sağlayıcıların gerçek model listesi; Ollama servis erişimi ve model kalıcılığı.
* GEN  — kural tabanlı, LLM tabanlı ve hibrit üretim; anahtarı olan her sağlayıcı (Groq, Gemini, Ollama) için
         gerçek model çağrısı. Kontrollü Django/DRF fixture'ı (destek_api) + bağımsız referans JSON, gerçek AST.
         Ana matriste fallback KAPALIDIR: model başarısızsa sonuç kural tabanlı üretimle maskelenmez.
* FLT  — dağıtımda gerçekten tetiklenen model hataları (geçersiz anahtar, olmayan model, bağlantı kesintisi,
         zaman aşımı); fallback açık ve kapalı. Kota/hız sınırı ve geçersiz model çıktısı güvenle gerçek
         tetiklenemez: bunlar birim testleriyle (simüle) ayrıca belgelenir, burada "gerçek" sayılmaz.
* MET  — ilk geçişte geçerlilik / düzeltme sonrası geçerlilik / çalıştırılabilirlik, fallback'ten ayrı.
* SEC  — API anahtarları ve sahte (kanarya) anahtar API yanıtlarında, container loglarında, veritabanında ve
         depoda yok.

Ortam geçersiz kılmaları (FLT) yalnızca bu Compose projesinin worker/backend container'larını geçici olarak yeniden
oluşturur; adım sonunda ``.env`` ile özgün hâline döndürülür ve ENV yoklamasıyla doğrulanır.

Kullanım (depo kökünden, yığın ayaktayken):
    python e2e/h8-03/run.py --base http://127.0.0.1:18080 --out <dizin>
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import secrets
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE = Path(__file__).with_name("probe.py")
_spec = importlib.util.spec_from_file_location("verify_compose", ROOT / "e2e/h8-01/verify_compose.py")
vc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc)

FINAL = {"COMPLETED", "FAILED", "CANCELLED"}
EXECUTION_ACTIVE = {"QUEUED", "RUNNING", "SCANNING"}
HTTP_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
EXECUTABLE = {"PASS", "FAIL"}          # test bir doğrulamaya ulaşıp sonuç verdi
NOT_EXECUTABLE = {"ERROR", "TIMEOUT"}  # test çalıştırılamadı / zaman aşımı
MISSING_MODEL = "h803-olmayan-model:latest"
PROVIDERS = ("OLLAMA", "GROQ", "GEMINI")


# Sağlayıcı hata mesajlarındaki hesap tanımlayıcıları (Groq kuruluş kimliği, Google proje numarası) gizli değildir ama
# kişiye/hesaba aittir; açık depodaki kanıta yazılmadan önce maskelenir.
_ACCOUNT_ID_RE = re.compile(r"\borg_[A-Za-z0-9]{8,}|\bprojects/\d{6,}")


def scrub(text: str) -> str:
    return _ACCOUNT_ID_RE.sub(lambda m: m.group(0).split("_")[0] + "_***" if m.group(0).startswith("org_")
                              else "projects/***", text)


def write_text(path: Path, text: str) -> None:
    path.write_text(scrub(text), encoding="utf-8", newline="\n")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------------------------------ rapor
class Report:
    def __init__(self):
        self.steps: list[dict] = []

    def step(self, sid: str, title: str, ok: bool, observed, *, evidence: str = "gerçek") -> bool:
        self.steps.append({"id": sid, "title": title, "result": "PASS" if ok else "FAIL", "evidence": evidence,
                           "observed": observed, "utc": now()})
        print(f"[{'PASS' if ok else 'FAIL'}] {sid} {title}", flush=True)
        return ok

    def pending(self, sid: str, title: str, reason: str) -> None:
        """Doğrulanamayan madde: başarılı SAYILMAZ, nedeniyle kaydedilir."""
        self.steps.append({"id": sid, "title": title, "result": "NOT_VERIFIED", "evidence": "yok",
                           "observed": {"reason": reason}, "utc": now()})
        print(f"[NOT_VERIFIED] {sid} {title}: {reason}", flush=True)


# ------------------------------------------------------------------------------------------ container
def probe(kind: str, *, service: str = "worker", extra_env: dict | None = None) -> dict:
    args = ["exec", "-T", "-e", f"H803_PROBE={kind}"]
    for k in (extra_env or {}):
        args += ["-e", k]
    res = vc.compose(*args, service, "python", "manage.py", "shell",
                     stdin=PROBE.read_text(encoding="utf-8"), env=extra_env)
    for line in reversed(res.stdout.splitlines()):
        if line.startswith("@@H803@@"):
            return json.loads(line[len("@@H803@@"):])
    raise RuntimeError(f"yoklama '{kind}' çıktı vermedi: {res.stderr.strip()[-400:]}")


_WORKER_LOGS: list[str] = []
_LOG_SINCE = {"t": None}


def snapshot_worker_logs() -> None:
    """Worker yeniden oluşturulunca eski container'ın logu kaybolur; önce o ana kadarki satırlar saklanır."""
    if _LOG_SINCE["t"]:
        _WORKER_LOGS.extend(vc.compose("logs", "--no-color", "--since", _LOG_SINCE["t"], "worker").stdout.splitlines())


def recreate(services: list[str], overrides: dict | None = None) -> dict:
    """Servisleri (yalnızca bunları) verilen ortam geçersiz kılmalarıyla yeniden oluşturur ve sağlıklı bekler.

    Compose, kabuk ortamındaki değişkeni ``.env``'deki değere tercih eder; geçersiz kılma yalnızca bu çağrıda
    geçerlidir. ``overrides=None`` özgün ``.env`` yapılandırmasına döner."""
    if "worker" in services:
        snapshot_worker_logs()
    env = {k: v for k, v in os.environ.items() if k not in _OVERRIDABLE}
    env.update(overrides or {})
    res = subprocess.run(["docker", "compose", "up", "-d", "--no-deps", "--force-recreate", "--wait", *services],
                         cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                         timeout=300)
    return {"services": services, "overrides": sorted((overrides or {}).keys()), "exit": res.returncode}


_OVERRIDABLE = {"GROQ_API_KEY", "GEMINI_API_KEY", "OLLAMA_ALLOWED_MODELS", "LLM_REQUEST_TIMEOUT",
                "LLM_TRANSIENT_RETRIES", "LLM_RETRY_MAX_WAIT_S"}


def wait_service_healthy(service: str, timeout: float = 180) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        res = vc.compose("ps", "--format", "{{.Health}}", service)
        if res.stdout.strip() == "healthy":
            return True
        time.sleep(2)
    return False


def worker_log_lines(task_ids: set[str]) -> list[str]:
    snapshot_worker_logs()
    seen, out = set(), []
    for ln in _WORKER_LOGS:
        if any(t in ln for t in task_ids) and ln not in seen:
            seen.add(ln)
            out.append(ln.strip())
    return out


# ------------------------------------------------------------------------------------------ analiz
def is_terminal(run: dict) -> bool:
    status = run.get("status")
    if status in FINAL:
        return True
    if status == "GENERATED":  # yürütme durumu yazılana kadar bekle (sandbox kapalıysa UNAVAILABLE gelir)
        state = (run.get("execution") or {}).get("state")
        return bool(state) and state not in EXECUTION_ACTIVE
    return False


def start_run(api, token, project_id, method, provider=None, model=None, fallback=False):
    body = {"project": project_id, "method": method, "fallback_enabled": fallback}
    if provider:
        body.update(llm_provider=provider, llm_model=model)
    return api.call("POST", "/api/analysis-runs/", token, body=body)


def follow(api, token, run_id: int, timeout: float = 1500) -> tuple[dict, list[dict]]:
    """Durum geçişlerini (ilk görülme zamanıyla) kaydederek kaydı son duruma kadar izler."""
    t0, transitions, last = time.time(), [], None
    run: dict = {}
    while time.time() - t0 < timeout:
        s, run = api.call("GET", f"/api/analysis-runs/{run_id}/", token)
        if s == 200:
            key = (run["status"], (run.get("execution") or {}).get("state"))
            if key != last:
                transitions.append({"t_s": round(time.time() - t0, 1), "status": key[0], "execution_state": key[1]})
                last = key
            if is_terminal(run):
                return run, transitions
        time.sleep(0.5)
    return run, transitions + [{"t_s": round(time.time() - t0, 1), "status": "İZLEME_ZAMAN_AŞIMI"}]


def collect(api, token, run_id: int) -> dict:
    s, run = api.call("GET", f"/api/analysis-runs/{run_id}/", token)
    _, ast = api.call("GET", f"/api/analysis-runs/{run_id}/ast/", token)
    _, execs = api.call("GET", f"/api/analysis-runs/{run_id}/executions/", token)
    db = probe("run", extra_env={"H803_RUN_ID": str(run_id)})
    ops = (ast or {}).get("operations") or []
    exec_rows = execs.get("results", execs) if isinstance(execs, dict) else (execs or [])
    return {"api_run": run, "ast_methods": sorted({o.get("http_method") for o in ops}), "ast_operations": len(ops),
            "api_execution_count": len(exec_rows), "db": db}


def invariants(c: dict, *, provider: str | None, model: str | None, method: str, expect_llm: bool) -> dict:
    """Her üretim kaydında doğru olması gereken kurallar (kalite oranı değil; oranlar MET'te)."""
    db, gen, run = c["db"], c["db"]["generation"], c["api_run"]
    tests = db["tests"]
    api_gen = run.get("generation") or {}
    checks = {
        "celery_task_id": bool(db["run"]["celery_task_id"]),
        "method_requested_recorded": gen["method_requested"] == method and api_gen.get("method_requested") == method,
        "ast_five_methods": set(HTTP_METHODS) <= set(c["ast_methods"]),
        "input_source_ast_analysis": gen.get("input_source") == "ast_analysis",
        "repair_at_most_once": all(t["repair_count"] <= 1 for t in tests),
        "repaired_keeps_original": all(t["has_original_source"] for t in tests if t["repair_count"] == 1),
        "invalid_not_executed": all(not t["executions"] for t in tests if t["validation_status"] != "VALID"),
        "valid_tests_executed": all(t["executions"] for t in tests if t["validation_status"] == "VALID")
        if run.get("status") == "COMPLETED" else True,
        "executions_linked_to_run": c["api_execution_count"] == sum(len(t["executions"]) for t in tests),
    }
    if expect_llm:
        llm_tests = [t for t in tests if t["engine"] == "LLM"]
        ok_calls = [x for x in db["llm_calls"] if x["status"] == "SUCCESS"]
        checks.update({
            "real_llm_calls_recorded": bool(ok_calls) and all((x["completion_tokens"] or 0) > 0 for x in ok_calls),
            "llm_call_provider_model": all(x["provider"] == provider and x["model"] == model for x in db["llm_calls"]),
            "no_fallback": not gen["fallback_applied"] and not api_gen.get("fallback_applied"),
            "provider_used_recorded": gen["provider_used"] == provider and api_gen.get("provider_used") == provider,
            "model_used_recorded": gen["model_used"] == model and api_gen.get("model_used") == model,
            "method_used_recorded": gen["method_used"] == method,
            "llm_tests_present": bool(llm_tests),
        })
    else:
        checks.update({"method_used_rule_based": gen["method_used"] == "RULE_BASED",
                       "no_llm_calls": not db["llm_calls"]})
    return checks


def metrics(c: dict) -> dict:
    """Gerçek kayıttan oranlar. Aday = motorun ürettiği test; hibritte yerine kural tabanlı konan LLM adayı da sayılır."""
    tests = c["db"]["tests"]
    llm = [t for t in tests if t["engine"] == "LLM"]
    replaced = [t for t in tests if (t.get("hybrid_replaced") or {}).get("engine") == "LLM"]
    rule = [t for t in tests if t["engine"] == "RULE_BASED" and not t.get("hybrid_replaced")]

    def rate(n, d):
        return {"n": n, "d": d, "pct": round(100 * n / d, 1) if d else None}

    def block(cands, replaced_cands=()):
        d = len(cands) + len(replaced_cands)
        first_valid = sum(t["first_pass_outcome"] == "VALID" for t in cands)
        after = sum(t["outcome"] in ("VALID", "REPAIRED") for t in cands)
        executed = [t for t in cands if t["executions"]]
        last = [t["executions"][-1] for t in executed]
        return {
            "candidates": d,
            "first_pass_valid": rate(first_valid, d),
            "valid_after_one_repair": rate(after, d),
            "repaired": sum(t["repair_applied"] for t in cands),
            "replaced_by_rule_based": len(replaced_cands),
            "executed": len(executed),
            "executable_of_valid": rate(sum(s in EXECUTABLE for s in last), len(executed)),
            "pass_of_executed": rate(sum(s == "PASS" for s in last), len(executed)),
            "invalid_by_status": dict(Counter(t["validation_status"] for t in cands if t["validation_status"] != "VALID")),
            "issue_types": dict(Counter(i for t in cands for i in t["issue_types"])),
        }

    out = {}
    if llm or replaced:
        out["llm"] = block(llm, replaced)
    if rule:
        out["rule_based"] = block(rule)
    return out


def error_classes(c: dict) -> dict:
    """Model servis hatası / teknik üretim hatası / geçerli testin başarısızlığı / yürütme hatası ayrımı."""
    db = c["db"]
    tests = db["tests"]
    last = {t["id"]: (t["executions"][-1] if t["executions"] else None) for t in tests}
    return {
        "model_service_errors": [{"status": x["status"], "error": x["error_message"][:200]}
                                 for x in db["llm_calls"] if x["status"] != "SUCCESS"],
        "llm_error_code": (c["api_run"].get("generation") or {}).get("llm_error_code") or "",
        "technical_generation_errors": sum(t["validation_status"] != "VALID" for t in tests),
        "valid_test_failures": sum(last[t["id"]] == "FAIL" for t in tests if t["validation_status"] == "VALID"),
        "execution_errors": sum(last[t["id"]] in NOT_EXECUTABLE for t in tests),
    }


def sample_sources(api, token, c: dict, label: str, out_dir: Path) -> list[str]:
    """Her motor için bir örnek Pytest çıktısı (gerçek kayıttan) yazar."""
    written = []
    for engine in ("LLM", "RULE_BASED"):
        t = next((t for t in c["db"]["tests"] if t["engine"] == engine and t["validation_status"] == "VALID"), None)
        if not t:
            continue
        s, body = api.call("GET", f"/api/generated-tests/{t['id']}/", token)
        if s != 200:
            continue
        name = f"{label}--{engine.lower()}--{body['test_name']}.py"
        header = (f"# H8-03 / #60 örnek çıktı — kayıt #{c['db']['run']['id']}, yöntem {label}, motor {engine}\n"
                  f"# doğrulama: {body['validation_status']}, düzeltme: {body['repair_count']}, "
                  f"son yürütme: {body.get('latest_execution_status')}\n")
        source = body["source_code"] if body["source_code"].endswith("\n") else body["source_code"] + "\n"
        (out_dir / name).write_text(header + source, encoding="utf-8", newline="\n")
        written.append(name)
    return written


# ------------------------------------------------------------------------------------------ akış
def run_case(rep, api, token, project, sid, title, method, provider, model, *, fallback=False, expect=None,
             store=None, samples_dir=None, label=None):
    """Bir analiz kaydı başlatır, izler, toplar ve beklentiye göre değerlendirir."""
    s, body = start_run(api, token, project, method, provider, model, fallback)
    if s != 201:
        rep.step(sid, title, False, {"create_http": s, "body": body})
        return None
    run, transitions = follow(api, token, body["id"])
    c = collect(api, token, body["id"])
    c.update({"id": sid, "transitions": transitions, "request": {"method": method, "provider": provider,
                                                                "model": model, "fallback_enabled": fallback}})
    c["metrics"], c["errors"] = metrics(c), error_classes(c)
    if samples_dir is not None and label:
        c["samples"] = sample_sources(api, token, c, label, samples_dir)
    ok, observed = (expect or (lambda _c: (True, {})))(c)
    summary = {"run": body["id"], "status": run.get("status"), "error_code": run.get("error_code"),
               "transitions": [t["status"] for t in transitions], **observed}
    rep.step(sid, title, ok, summary)
    if store is not None:
        store.append(c)
    return c


def expect_generation(provider, model, method, expect_llm):
    def check(c):
        inv = invariants(c, provider=provider, model=model, method=method, expect_llm=expect_llm)
        terminal_ok = c["api_run"]["status"] == "COMPLETED"
        return terminal_ok and all(inv.values()), {"invariants": inv, "metrics": c["metrics"],
                                                   "llm_call_retries": c["db"]["generation"].get("llm_call_retries")}
    return check


def expect_fallback(code, fallback):
    """Fallback açık: COMPLETED + kural tabanlı + hata kodu izlenir. Kapalı: FAILED + aynı kod + test yok."""
    def check(c):
        g = c["api_run"].get("generation") or {}
        db = c["db"]
        err_calls = [x for x in db["llm_calls"] if x["status"] != "SUCCESS"]
        common = {"llm_error_code": g.get("llm_error_code"), "fallback_applied": g.get("fallback_applied"),
                  "method_requested": g.get("method_requested"), "method_used": g.get("method_used"),
                  "fallback_reason_recorded": bool(db["generation"].get("fallback_reason")),
                  "error_llm_call_rows": [x["status"] for x in err_calls],
                  "llm_error_attempts": db["generation"].get("llm_error_attempts")}
        if fallback:
            ok = (c["api_run"]["status"] == "COMPLETED" and g.get("fallback_applied") is True
                  and g.get("method_used") == "RULE_BASED" and g.get("llm_error_code") == code
                  and bool(err_calls) and all(t["engine"] == "RULE_BASED" for t in db["tests"]) and bool(db["tests"])
                  and g.get("provider_used") is None)
        else:
            ok = (c["api_run"]["status"] == "FAILED" and c["api_run"]["error_code"] == code
                  and not db["tests"] and bool(err_calls) and not g.get("fallback_applied"))
        return ok, common
    return check


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="http://127.0.0.1:8080", help="Frontend (nginx vekili) adresi")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--skip-faults", action="store_true", help="FLT adımlarını atla (yalnız geliştirme için)")
    args = ap.parse_args()
    out = args.out
    samples = out / "ornek-pytest"
    samples.mkdir(parents=True, exist_ok=True)
    started, since = now(), datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    _LOG_SINCE["t"] = since
    rep = Report()
    report: dict = {"report": "H8-03 / #60 dağıtım ortamında AI test üretimi doğrulaması", "started_utc": started,
                    "base": args.base}

    # ---------------------------------------------------------------- ENV
    env0 = probe("env")
    report["environment"] = env0
    configured = [p for p in PROVIDERS if env0["providers"][p.lower()]["configured"]]
    rep.step("ENV-01", "AI üretim servisi bağımlılıkları ve Celery işçisi dağıtım container'ında hazır",
             env0["litellm"][0].isdigit() and bool(env0["celery_workers"]) and env0["celery_broker_scheme"] == "redis",
             {k: env0[k] for k in ("python", "django", "litellm", "celery_workers", "celery_broker_scheme",
                                   "llm_request_timeout_s", "sandbox_enabled")})
    rep.step("ENV-02", "Sağlayıcı yapılandırma durumu (gizli değer yazılmadan)", True,
             {p: {k: v for k, v in cfg.items()} for p, cfg in env0["providers"].items()})
    pm = probe("provider_models")
    report["provider_models"] = pm
    for i, name in enumerate(("groq", "gemini"), start=3):
        info = pm[name]
        if not info.get("configured"):
            rep.pending(f"ENV-0{i}", f"{name.title()} API bağlantısı ve model yapılandırması",
                        "API anahtarı tanımlı değil; gerçek bağlantı doğrulanamadı")
            continue
        rep.step(f"ENV-0{i}", f"{name.title()} API bağlantısı ve yapılandırılmış model sağlayıcı listesinde",
                 info.get("http_status") == 200 and info.get("model_available") is True,
                 {k: info.get(k) for k in ("model", "http_status", "model_available", "available_count",
                                           "error_type", "error_code")})
    tags = vc.ollama_tags("worker")
    oll = env0["providers"]["ollama"]
    rep.step("ENV-05", "Ollama servisine worker'dan erişiliyor; yapılandırılmış model yüklü",
             oll["model"] in (tags.get("models") or []), {"base_url": oll["base_url"], **tags})
    mounts = json.loads(subprocess.run(["docker", "inspect", "--format", "{{json .Mounts}}",
                                        vc.compose("ps", "-q", "ollama").stdout.strip()],
                                       capture_output=True, text=True).stdout or "[]")
    vol = next((m for m in mounts if m.get("Destination") == "/root/.ollama"), {})
    vc.compose("restart", "ollama")
    healthy = wait_service_healthy("ollama")
    tags2 = vc.ollama_tags("worker")
    rep.step("ENV-06", "Ollama modeli adlandırılmış volume'da kalıcı: yeniden başlatma sonrası indirme olmadan yüklü",
             vol.get("Type") == "volume" and healthy and oll["model"] in (tags2.get("models") or []),
             {"mount_type": vol.get("Type"), "volume": vol.get("Name"), "destination": vol.get("Destination"),
              "healthy_after_restart": healthy, "models_after_restart": tags2.get("models")})

    # ---------------------------------------------------------------- hazırlık
    stamp = secrets.token_hex(3)
    user = {"username": f"h803_{stamp}", "password": secrets.token_urlsafe(18)}
    vc.create_user(user["username"], user["password"])
    api = vc.Api(args.base)
    token = api.login(user["username"], user["password"])
    body, ctype = vc.multipart({"name": f"H8-03 destek_api {stamp}", "description": "H8-03 AI üretim doğrulaması"},
                               "archive", "destek_api.zip", vc.zip_fixture())
    s, proj = api.call("POST", "/api/projects/", token, raw=body, content_type=ctype, timeout=120)
    if s != 201:
        raise SystemExit(f"kontrollü proje oluşturulamadı: HTTP {s}")
    refs = json.loads(vc.REFERENCE.read_text(encoding="utf-8"))
    ref_ok = sum(api.call("POST", "/api/reference-requirements/", token, body={**r, "project": proj["id"]})[0] == 201
                 for r in refs)
    s, opts = api.call("GET", "/api/analysis-runs/generation-options/", token)
    report["generation_options"] = opts
    rep.step("ENV-07", "Kontrollü fixture + bağımsız referans JSON yüklendi; üretim seçenekleri API'den alınır",
             ref_ok == len(refs) and s == 200, {"project": proj["id"], "references": f"{ref_ok}/{len(refs)}",
                                               "options_http": s})
    # Token süresi (dakikalar) uzun koşuda dolabilir; her aşamada yenilenir.
    relogin = lambda: api.login(user["username"], user["password"])  # noqa: E731

    # ---------------------------------------------------------------- GEN (gerçek çağrılar, fallback kapalı)
    runs: list[dict] = []
    token = relogin()
    run_case(rep, api, token, proj["id"], "GEN-01", "Kural tabanlı üretim (dağıtım, gerçek AST, sandbox yürütmesi)",
             "RULE_BASED", None, None, expect=expect_generation(None, None, "RULE_BASED", False), store=runs,
             samples_dir=samples, label="RULE_BASED")
    n = 2
    for prov in PROVIDERS:
        model = env0["providers"][prov.lower()]["model"]
        for method in ("DIRECT_LLM", "HYBRID"):
            sid, title = f"GEN-{n:02d}", f"{method} + {prov} ({model}) gerçek model çağrısı, fallback kapalı"
            n += 1
            if prov not in configured:
                rep.pending(sid, title, f"{prov} API anahtarı tanımlı değil")
                continue
            token = relogin()
            run_case(rep, api, token, proj["id"], sid, title, method, prov, model,
                     expect=expect_generation(prov, model, method, True), store=runs, samples_dir=samples,
                     label=f"{method}-{prov}")

    # ---------------------------------------------------------------- FLT (gerçek tetiklenen hatalar)
    faults: list[dict] = []
    canary = f"h803-kanarya-{secrets.token_hex(12)}"
    if not args.skip_faults:
        ollama_model = oll["model"]
        try:
            # 1) Geçersiz anahtar: worker'a sahte anahtar verilir (backend gerçek anahtarla isteği kabul eder).
            cloud = next((p for p in ("GROQ", "GEMINI") if p in configured), None)
            if cloud:
                key_var = f"{cloud}_API_KEY"
                recreate(["worker"], {key_var: canary})
                cm = env0["providers"][cloud.lower()]["model"]
                for fb, sid in ((True, "FLT-01"), (False, "FLT-02")):
                    token = relogin()
                    run_case(rep, api, token, proj["id"], sid,
                             f"Geçersiz {cloud} anahtarı (gerçek 401) → LLM_AUTH, fallback {'açık' if fb else 'kapalı'}",
                             "DIRECT_LLM", cloud, cm, fallback=fb, expect=expect_fallback("LLM_AUTH", fb), store=faults)
                recreate(["worker"])
            else:
                rep.pending("FLT-01", "Geçersiz bulut anahtarı → LLM_AUTH", "bulut sağlayıcı anahtarı yok")

            # 2) Olmayan model: izin listesine (backend+worker) var olmayan bir Ollama modeli eklenir.
            recreate(["backend", "worker"], {"OLLAMA_ALLOWED_MODELS": f"{ollama_model},{MISSING_MODEL}"})
            for fb, sid in ((True, "FLT-03"), (False, "FLT-04")):
                token = relogin()
                run_case(rep, api, token, proj["id"], sid,
                         f"Sağlayıcıda olmayan model (gerçek 404) → LLM_MODEL_NOT_FOUND, fallback {'açık' if fb else 'kapalı'}",
                         "HYBRID", "OLLAMA", MISSING_MODEL, fallback=fb,
                         expect=expect_fallback("LLM_MODEL_NOT_FOUND", fb), store=faults)
            recreate(["backend", "worker"])

            # 3) Bağlantı kesintisi: Ollama container'ı durdurulur.
            vc.compose("stop", "ollama")
            for fb, sid in ((True, "FLT-05"), (False, "FLT-06")):
                token = relogin()
                run_case(rep, api, token, proj["id"], sid,
                         f"Ollama servisi durdu (gerçek bağlantı hatası) → LLM_CONNECTION, fallback {'açık' if fb else 'kapalı'}",
                         "DIRECT_LLM", "OLLAMA", ollama_model, fallback=fb,
                         expect=expect_fallback("LLM_CONNECTION", fb), store=faults)
            vc.compose("start", "ollama")
            wait_service_healthy("ollama")

            # 4) Zaman aşımı: worker'ın LLM istek süresi 1 sn'ye indirilir.
            recreate(["worker"], {"LLM_REQUEST_TIMEOUT": "1"})
            for fb, sid in ((True, "FLT-07"), (False, "FLT-08")):
                token = relogin()
                run_case(rep, api, token, proj["id"], sid,
                         f"LLM isteği 1 sn sınırını aştı (gerçek zaman aşımı) → LLM_TIMEOUT, fallback {'açık' if fb else 'kapalı'}",
                         "DIRECT_LLM", "OLLAMA", ollama_model, fallback=fb,
                         expect=expect_fallback("LLM_TIMEOUT", fb), store=faults)
        finally:
            recreate(["backend", "worker"])
            if not wait_service_healthy("ollama", 5):
                vc.compose("start", "ollama")
                wait_service_healthy("ollama")
        env1 = probe("env")
        same = {p: (env1["providers"][p]["configured"], env1["providers"][p]["allowed_models"])
                for p in env1["providers"]} == {p: (env0["providers"][p]["configured"], env0["providers"][p]["allowed_models"])
                                                for p in env0["providers"]}
        rep.step("FLT-09", "Hata senaryolarından sonra yapılandırma özgün hâline döndü",
                 same and env1["llm_request_timeout_s"] == env0["llm_request_timeout_s"],
                 {"providers_same": same, "timeout_s": env1["llm_request_timeout_s"]})

    # ---------------------------------------------------------------- Celery kanıtı
    task_ids = {c["db"]["run"]["celery_task_id"] for c in runs + faults if c["db"]["run"]["celery_task_id"]}
    log_lines = worker_log_lines(task_ids)
    seen = {t: {"received": any(t in ln and "received" in ln for ln in log_lines),
                "succeeded": any(t in ln and "succeeded" in ln for ln in log_lines)} for t in task_ids}
    write_text(out / "celery-gorev-kayitlari.txt", "\n".join(log_lines) + "\n")
    rep.step("CEL-01", "Her analiz bir Celery görevi olarak worker'da alındı ve tamamlandı (görev kimliği kayıtla aynı)",
             bool(task_ids) and all(v["received"] and v["succeeded"] for v in seen.values()),
             {"tasks": len(task_ids), "received": sum(v["received"] for v in seen.values()),
              "succeeded": sum(v["succeeded"] for v in seen.values())})

    # ---------------------------------------------------------------- SEC
    secret_values = {k: v for k, v in _dotenv().items()
                     if v and len(v) >= 8 and re.search(r"KEY|SECRET|PASSWORD|TOKEN", k)}
    secret_values["H803_CANARY"] = canary
    secret_values["H803_USER_PASSWORD"] = user["password"]
    report["runs"], report["faults"] = runs, faults
    blob = json.dumps(report, ensure_ascii=False)
    logs = vc.compose("logs", "--no-color", "--since", since, "backend", "worker", "frontend", "ollama").stdout
    db_hits = probe("secret_scan", extra_env={"H803_CANARY": canary})
    hits = {"api_and_report": [k for k, v in secret_values.items() if v in blob],
            "container_logs": [k for k, v in secret_values.items() if v in logs],
            "database": db_hits}
    tracked = subprocess.run(["git", "grep", "-l", "-F", *sum((["-e", v] for v in secret_values.values()), [])],
                             cwd=ROOT, capture_output=True, text=True).stdout.split()
    hits["repository_tracked_files"] = tracked
    rep.step("SEC-01", "API anahtarları, kanarya anahtar ve parolalar API yanıtlarında, loglarda, veritabanında ve "
                       "depoda yok", not hits["api_and_report"] and not hits["container_logs"]
             and not any(db_hits.values()) and not tracked,
             {"checked_values": sorted(secret_values), **hits})

    # ---------------------------------------------------------------- yaz
    report["steps"] = rep.steps
    report["finished_utc"] = now()
    verified = [s for s in rep.steps if s["result"] != "NOT_VERIFIED"]
    report["summary"] = {"passed": sum(s["result"] == "PASS" for s in verified), "total": len(verified),
                         "not_verified": [s["id"] for s in rep.steps if s["result"] == "NOT_VERIFIED"]}
    write_text(out / "h8-03-dogrulama.json", json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    write_text(out / "metrikler.json", json.dumps(
        {c["id"]: {"request": c["request"], "status": c["api_run"]["status"], "metrics": c["metrics"],
                   "errors": c["errors"]} for c in runs + faults}, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report["summary"], ensure_ascii=False))
    return 0 if report["summary"]["passed"] == report["summary"]["total"] else 1


def _dotenv() -> dict:
    values = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip("'\"")
    return values


if __name__ == "__main__":
    sys.exit(main())
