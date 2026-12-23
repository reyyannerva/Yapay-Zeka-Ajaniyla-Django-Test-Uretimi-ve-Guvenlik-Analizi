#!/usr/bin/env python3
"""H8-06 / #63 — Docker dağıtımında H8-01…H8-05 betiklerinin kapsamadığı uçtan uca kontroller.

Çalışan bir Compose yığınına (frontend vekili üzerinden API) karşı koşar:

* FLOW — kontrollü ``destek_api`` projesi arşivle yüklenir, bağımsız referans JSON kaydedilir, RULE_BASED analiz
         başlatılır. Durum geçişleri, Celery görev kimliği, gerçek AST (beş HTTP metodu), üretim → doğrulama →
         sandbox yürütmesi → güvenlik analizi zinciri ve test bazında canlı ilerleme/ETA örnekleri kaydedilir.
* SECF — güvenlik bulguları: kaynak araçlar (Bandit, Django denetimleri, davranışsal testler), VERIFIED/POSSIBLE/
         UNCERTAIN sınıfları, OWASP API 2023 eşleşmesi ve bulguya özel düzeltme önerisi.
* OUT  — sonuç kategorileri: PASS, FAIL, ERROR, TIMEOUT ve SKIPPED'ı kesin üreten **elle yazılmış kontrollü bir test
         modülü** (AI üretimi değildir) aynı projenin AST verisiyle yeni bir analiz kaydına eklenir ve normal yürütme
         yolundan (Celery → sandbox-gate → Docker sandbox) geçirilir. Sonuçlar API'den ve arayüzden doğrulanır.
* UI   — gerçek tarayıcı (``ui.cjs``): canlı ilerleme ve ETA, sonuç kategorileri, güvenlik bulguları ve üretilen
         testler arayüzde gerçek verilerle; ekran görüntüleri.

Kullanım (klonun kökünde, yığın ayaktayken; Playwright NODE_PATH'te):
    python e2e/h8-06/run.py --base http://127.0.0.1:8080 --out <dizin>
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("verify_compose", ROOT / "e2e/h8-01/verify_compose.py")
vc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc)

METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
OUTCOMES = {"PASS", "FAIL", "ERROR", "TIMEOUT", "SKIPPED"}
TERMINAL = {"COMPLETED", "FAILED", "CANCELLED"}

#: backend/core/sandbox/eta.py ``MIN_SAMPLES`` ile aynı olmalıdır (eşitliği H9-01 regresyon testi denetler).
ETA_MIN_SAMPLES = 3
#: Süresi ölçülen sonuçlar (backend/core/api/presenters.py ``execution_summary`` ile aynı küme).
_MEASURED = ("PASS", "FAIL", "ERROR", "SKIPPED", "TIMEOUT")


def eta_contract(samples: list[dict]) -> dict:
    """Canlı ilerleme örneklerinin ETA sözleşmesine uygunluğu — H9-01 / #64 (H9-02 / #65 ile ilişkili).

    Ürünün sözleşmesi (backend/core/sandbox/eta.py, api/presenters.py): kalan test yoksa ETA ``0`` (veya yürütme
    durumu kapanmışsa ``None``); kalan test varken ölçülmüş süre ``ETA_MIN_SAMPLES``'tan azsa ``None`` (uydurma
    tahmin yok); aksi halde ``>= 1`` saniye ya da çalışan test gözlenen süreyi belirgin aştıysa ``None``.

    Hızlı bir yürütmede (ör. 17 testin ~1,3 sn'de bittiği ``destek_api``) ETA'nın hesaplanabildiği pencere ~0,5
    sn'lik örnekleme aralığından kısa olabilir; o pencereden örnek gelmemesi kusur değildir. Karar bu nedenle
    örneklemenin şansına değil, gözlenen her örneğin sözleşmeye uyup uymadığına dayanır:

    * ``fabricated``: kalan test varken ölçülmüş süre ``ETA_MIN_SAMPLES``'tan azken ya da yürütme henüz
      ``RUNNING`` değilken gösterilen ETA;
    * ``invalid``: tam sayı olmayan ETA, kalan test varken ``< 1`` ya da kalan test yokken ``0`` dışı ETA;
    * ``window``: ETA'nın hesaplanabildiği pencereden (ölçülmüş ≥ ``ETA_MIN_SAMPLES``, kalan > 0) örnekler;
    * ``eta_observed``: kalan test varken en az bir gerçek (``>= 1``) ETA gözlendi mi. Kalan test yokken
      gösterilen ``0`` ileriye dönük tahmin değildir ve burada sayılmaz.
    """
    fabricated, invalid, window, observed = [], [], [], False
    for sample in samples:
        if sample.get("state") != "RUNNING":
            if sample.get("eta_seconds") is not None:  # ürün ETA'yı yalnızca RUNNING'de hesaplar
                fabricated.append(sample)
            continue
        counts = sample.get("counts") or {}
        measured = sum(counts.get(k, 0) for k in _MEASURED)
        remaining = counts.get("PENDING", 0) + counts.get("RUNNING", 0)
        eta = sample.get("eta_seconds")
        if eta is not None and (isinstance(eta, bool) or not isinstance(eta, int)):
            invalid.append(sample)
            continue
        if remaining == 0:
            if eta not in (None, 0):
                invalid.append(sample)
        elif measured < ETA_MIN_SAMPLES:
            if eta is not None:
                fabricated.append(sample)
        else:
            window.append(sample)
            if eta is not None and eta < 1:
                invalid.append(sample)
            elif eta is not None:
                observed = True
    return {"fabricated": fabricated, "invalid": invalid, "window": window, "eta_observed": observed}


def flow_eta_ok(samples: list[dict]) -> bool:
    """FLOW-04 kararı: uydurma veya geçersiz ETA yok; hesaplanabilir pencereden gözlenen her örnekte ETA var.

    ``destek_api`` testleri milisaniyeler sürdüğünden bu fikstürde çalışan bir testin gözlenen süreyi
    ``OVERRUN_GRACE_MS`` (5 sn) kadar aşıp ETA'yı belirsizleştirmesi beklenmez; pencerede ETA'sız örnek kusurdur.
    Gerçek ETA'nın gözlendiğinin pozitif kanıtı OUT-01'dedir: oradaki kontrollü modülde zaman aşımına giden test
    ETA penceresini en az 5 sn açık tutar ve örnekleme bu pencereyi kaçıramaz."""
    c = eta_contract(samples)
    return not c["fabricated"] and not c["invalid"] and all(s.get("eta_seconds") is not None for s in c["window"])


# PASS, FAIL, ERROR (çağrı ve kurulum), TIMEOUT ve SKIPPED'ı kesin üreten kontrollü modül. H7-02 gerçek Docker
# testlerindeki kategori modülünden (backend/core/tests/test_h7_02_real_docker.py) uyarlanmıştır.
OUTCOME_MODULE = '''\
import time

import pytest


@pytest.fixture
def broken_setup():
    raise RuntimeError("kontrollü kurulum hatası")


def test_pass():
    assert 1 + 1 == 2


def test_fail():
    assert 200 == 403, "check=status expected=403 observed=200"


def test_error_in_call():
    raise KeyError("kontrollü beklenmeyen hata")


def test_error_in_setup(broken_setup):
    pass


def test_timeout():
    time.sleep(120)


def test_skipped():
    pytest.skip("kontrollü atlama")
'''
EXPECTED = {"test_pass": "PASS", "test_fail": "FAIL", "test_error_in_call": "ERROR",
            "test_error_in_setup": "ERROR", "test_timeout": "TIMEOUT", "test_skipped": "SKIPPED"}

# Backend container'ında Django kabuğuna stdin'den verilir. Kaynak analizin AST/referans verisi kopyalanır; yalnızca
# test kümesi kontrollü modüldür. Yürütme, üretim sonrası kullanılan fonksiyonla (maybe_start_execution) başlatılır.
INJECT = '''\
import hashlib, json, os
from core.models import AnalysisRun, GeneratedTest
from django.utils import timezone
from core.tasks import maybe_start_execution
src = AnalysisRun.objects.get(pk=int(os.environ["TK_SRC"]))
# Yürütme ve güvenlik özeti kaynak analize aittir; yeni kayıt bunları kendi yürütmesinde üretir.
meta = {k: v for k, v in (src.processing_metadata or {}).items() if k not in ("execution", "security")}
meta["h8_06_controlled_outcome_module"] = True
run = AnalysisRun.objects.create(project=src.project, status=AnalysisRun.Status.GENERATED, method=src.method,
                                 llm_provider=src.llm_provider, llm_model=src.llm_model,
                                 fallback_enabled=src.fallback_enabled, requirements_snapshot=src.requirements_snapshot,
                                 ast_results=src.ast_results, processing_metadata=meta,
                                 started_at=timezone.now(), finished_at=timezone.now())  # GENERATED terminaldir
code = os.environ["TK_MODULE"]
sha = hashlib.sha256(code.encode("utf-8")).hexdigest()
for name in json.loads(os.environ["TK_NAMES"]):
    GeneratedTest.objects.create(analysis_run=run, test_module="test_h8_06_outcomes.py", test_name=name,
                                 generation_method=GeneratedTest.GenerationMethod.RULE_BASED, source_code=code,
                                 code_sha256=sha,
                                 validation_status=GeneratedTest.ValidationStatus.VALID,
                                 generation_metadata={"validation": {"execution_ready": True},
                                                      "h8_06": "controlled_outcome_module"})
print("TK_RESULT", json.dumps({"run_id": run.pk, "start": maybe_start_execution(run.pk)}))
'''


FIXTURES = ROOT / "experiments/h7_03_surprise_inputs"


def zip_fixture(name: str) -> bytes:
    root = FIXTURES / "fixtures" / name
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(root.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                z.write(p, f"{name}/" + p.relative_to(root).as_posix())
    return buf.getvalue()


def upload_with_references(api, token: str, name: str, stamp: str) -> tuple[int, dict, list[int], list]:
    body, ctype = vc.multipart({"name": f"H8-06 {name} {stamp}", "description": "H8-06 uçtan uca doğrulama"},
                               "archive", f"{name}.zip", zip_fixture(name))
    s, proj = api.call("POST", "/api/projects/", token, raw=body, content_type=ctype, timeout=120)
    refs = json.loads((FIXTURES / "references" / f"{name}.json").read_text(encoding="utf-8"))
    pid = (proj or {}).get("id")
    posted = [api.call("POST", "/api/reference-requirements/", token, body={**r, "project": pid})[0]
              for r in refs] if s == 201 else []
    return s, proj or {}, posted, refs


def compose(*args: str, stdin: str | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", *args], input=stdin, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=ROOT, env={**os.environ, **(env or {})}, timeout=600)


def rows(body) -> list:
    return body.get("results", body) if isinstance(body, dict) else (body or [])


def all_pages(api, token: str, path: str) -> list:
    out, url = [], path
    while url:
        status, body = api.call("GET", url, token)
        if status != 200:
            break
        out += rows(body)
        nxt = body.get("next") if isinstance(body, dict) else None
        url = nxt[nxt.index("/api/"):] if nxt else None
    return out


def watch(api, token: str, run_id: int, timeout: float) -> tuple[dict, list, list]:
    """Analizi bitene kadar ~0,5 sn aralıkla izler: durum geçişleri ve yürütme ilerleme örnekleri."""
    transitions, samples, last, detail = [], [], None, {}
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status, detail = api.call("GET", f"/api/analysis-runs/{run_id}/", token)
        st = (detail or {}).get("status")
        if st != last:
            transitions.append({"status": st, "utc": vc.now()})
            last = st
        ex = (detail or {}).get("execution") or {}
        if ex.get("state") in ("QUEUED", "RUNNING"):
            sample = {k: ex.get(k) for k in ("state", "phase", "percent", "eta_seconds", "counts")}
            if not samples or {k: v for k, v in samples[-1].items() if k != "utc"} != sample:
                samples.append({**sample, "utc": vc.now()})
        if st in TERMINAL:
            break
        time.sleep(0.5)
    return detail or {}, transitions, samples


def task_ids_in_logs(run_id: int, since: str) -> dict:
    """H8-04 JSON loglarında bu analizin Celery görev kimlikleri (üretim ve yürütme)."""
    res = compose("logs", "--no-color", "--no-log-prefix", "--since", since, "worker")
    ids: dict[str, set] = {}
    for line in res.stdout.splitlines():
        if not line.startswith("{"):
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("analysis_run_id") == run_id and rec.get("task_id"):
            ids.setdefault(rec.get("event", "?"), set()).add(rec["task_id"])
    return {k: sorted(v) for k, v in ids.items()}


def start_ui(args, out: Path, user: tuple[str, str], flow_run: int, sec_run: int | None, outcome_file: Path):
    """ui.cjs'i arka planda başlatır ve tarayıcıda oturum açılana kadar bekler; kontrollü analiz kimliği sonra
    ``outcome_file``'a yazılır, böylece arayüz yürütmeyi ilk testten itibaren izler.

    Parola yalnızca 0600 izinli geçici dosyada tutulur; finish_ui dosyayı siler."""
    fd, cred = tempfile.mkstemp(prefix="h806-", suffix=".json")
    os.close(fd)
    os.chmod(cred, 0o600)
    Path(cred).write_text(json.dumps({"username": user[0], "password": user[1]}), encoding="utf-8")
    env = {**os.environ, "H806_FRONT": args.base, "H806_CRED": cred, "H806_OUT": str(out),
           "H806_FLOW_RUN": str(flow_run), "H806_OUTCOME_FILE": str(outcome_file), "H806_SEC_RUN": str(sec_run or "")}
    proc = subprocess.Popen(["node", str(ROOT / "e2e/h8-06/ui.cjs")], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace", env=env)
    ready = Path(f"{outcome_file}.ready")
    deadline = time.monotonic() + 120
    while not ready.exists() and proc.poll() is None and time.monotonic() < deadline:
        time.sleep(0.2)
    return proc, cred


def finish_ui(proc, cred: str, out: Path) -> dict:
    try:
        _, err = proc.communicate(timeout=900)
    except subprocess.TimeoutExpired:
        proc.kill()
        _, err = proc.communicate()
    finally:
        os.unlink(cred)
    try:
        return {**json.loads((out / "ui.json").read_text(encoding="utf-8")), "exit": proc.returncode}
    except (OSError, ValueError):
        return {"error": (err or "")[-1500:], "exit": proc.returncode}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8080")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--timeout", type=float, default=900)
    ap.add_argument("--skip-ui", action="store_true",
                    help="Tarayıcı adımını (UI-01) koşma; CI'da Playwright olmadan API/sandbox adımları için")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rep, api = vc.Report("h8-06"), vc.Api(args.base)
    rep.data.update(report="H8-06 Docker dağıtımında uçtan uca doğrulama", issue="#63")
    since = vc.now()

    stamp = secrets.token_hex(3)
    user = (f"h806_{stamp}", secrets.token_urlsafe(18))
    vc.create_user(*user)
    token = api.login(*user)

    # ------------------------------------------------------------------ FLOW
    s, proj, posted, refs = upload_with_references(api, token, "destek_api", stamp)
    pid = proj.get("id")
    rep.step("FLOW-01", "Kontrollü destek_api arşivi ve bağımsız referans JSON kaydedildi",
             s == 201 and proj.get("validation_status") == "VALID" and set(posted) == {201},
             {"project_http": s, "project_id": pid, "references": len(posted),
              "reference_methods": sorted({(r.get("specification") or {}).get("method") for r in refs} - {None})})
    if s != 201:
        return rep.finish(args.out / "h8-06-dogrulama.json")

    s, run = api.call("POST", "/api/analysis-runs/", token,
                      body={"project": pid, "method": "RULE_BASED", "fallback_enabled": True})
    rid = (run or {}).get("id")
    detail, transitions, samples = watch(api, token, rid, args.timeout)
    states = [t["status"] for t in transitions]
    _, ast = api.call("GET", f"/api/analysis-runs/{rid}/ast/", token)
    ops = (ast or {}).get("operations") or []
    methods = sorted({o.get("http_method") for o in ops if o.get("http_method")})
    tests = all_pages(api, token, f"/api/generated-tests/?analysis_run={rid}")
    test_methods = sorted({t.get("http_method") for t in tests if t.get("http_method")})
    ids = task_ids_in_logs(rid, since)
    rep.step("FLOW-02", "Analiz durumları sırayla ilerledi (QUEUED → … → EXECUTING → SCANNING → COMPLETED); Celery görev "
             "kimliği kayıtta ve loglarda eşleşiyor",
             # SCANNING birkaç yüz ms sürebilir; örneklemede görülmezse taramanın gerçekleştiği kayıttaki güvenlik araç
             # durumlarından doğrulanır, görülürse EXECUTING'den sonra gelmelidir.
             detail.get("status") == "COMPLETED" and "EXECUTING" in states and bool(ids)
             and (states.index("EXECUTING") < states.index("SCANNING") if "SCANNING" in states
                  else bool((detail.get("security") or {}).get("tools"))),
             {"transitions": transitions, "celery_task_id_on_record": bool(detail.get("celery_task_id")),
              "security_tools": {k: (v or {}).get("status")
                                 for k, v in ((detail.get("security") or {}).get("tools") or {}).items()},
              "task_ids_by_log_event": ids})
    rep.step("FLOW-03", "Gerçek AST beş HTTP metodunu çıkardı; üretilen testler beş metodu kapsıyor",
             METHODS <= set(methods) and METHODS <= set(test_methods),
             {"ast_status": (ast or {}).get("status"), "ast_operations": len(ops), "ast_methods": methods, "generated_tests": len(tests),
              "generated_test_methods": test_methods,
              "validation": sorted({t.get("validation_status") for t in tests})})
    ex = detail.get("execution") or {}
    contract = eta_contract(samples)
    rep.step("FLOW-04", "Üretilen geçerli testler Docker sandbox'ta yürütüldü; sonuçlar ana uygulamaya aktarıldı; "
             "test bazında canlı ilerleme örneklendi ve her örnek ETA sözleşmesine uydu (uydurma ETA yok; "
             "hesaplanabilir pencerede ETA var)",
             ex.get("outcome") == "COMPLETED" and bool(ex.get("counts")) and bool(samples) and flow_eta_ok(samples),
             {"execution": {k: ex.get(k) for k in ("state", "outcome", "counts", "percent", "eta_seconds")},
              "isolation": {k: (ex.get("isolation") or {}).get(k) for k in ("network_mode", "user", "readonly_rootfs",
                                                                          "docker_socket_mounted")},
              "eta_contract": {"fabricated": len(contract["fabricated"]), "invalid": len(contract["invalid"]),
                               "window_samples": len(contract["window"]), "eta_observed": contract["eta_observed"]},
              "live_samples": samples[:40], "live_sample_count": len(samples)})

    # ------------------------------------------------------------------ SECF
    # destek_api'de Bandit'in raporlayacağı kod ve sabit ayar yok; statik bulgular (Bandit, sabit SECRET_KEY/DEBUG →
    # POSSIBLE) için kasıtlı açıklar içeren randevu_api fixture'ı da aynı akışla analiz edilir.
    s2, proj2, posted2, _ = upload_with_references(api, token, "randevu_api", stamp)
    _, run2 = api.call("POST", "/api/analysis-runs/", token,
                       body={"project": proj2.get("id"), "method": "RULE_BASED", "fallback_enabled": True})
    srid = (run2 or {}).get("id")
    sdetail, _, _ = watch(api, token, srid, args.timeout) if srid else ({}, [], [])
    per_run = {}
    union_class, union_src, all_findings = set(), set(), []
    for label, run_id, det in (("destek_api", rid, detail), ("randevu_api", srid, sdetail)):
        fs = all_pages(api, token, f"/api/analysis-runs/{run_id}/findings/") if run_id else []
        all_findings += fs
        classes, srcs = {}, sorted({x for f in fs for x in (f.get("sources") or [f.get("source")])})
        for f in fs:
            classes[f.get("classification")] = classes.get(f.get("classification"), 0) + 1
        union_class |= set(classes)
        union_src |= set(srcs)
        tools = ((det.get("security") or {}).get("tools") or {})
        per_run[label] = {"run_id": run_id, "status": det.get("status"), "total": len(fs),
                          "by_classification": classes, "sources": srcs,
                          "tools": {k: (v or {}).get("status") for k, v in tools.items()},
                          "owasp_categories": sorted({f["owasp_category"] for f in fs if f.get("owasp_category")})}
    with_reco = [f for f in all_findings if f.get("recommendation")]
    examples = {}
    for f in all_findings:
        examples.setdefault((f.get("classification"), f.get("source")), {
            k: f.get(k) for k in ("classification", "source", "rule_id", "severity", "owasp_category", "title",
                                  "recommendation")})
    rep.step("SECF-01", "Güvenlik bulguları: Bandit, Django denetimleri ve davranışsal testler; VERIFIED/POSSIBLE/"
             "UNCERTAIN sınıfları ayrı; OWASP eşleşmesi ve bulguya özel düzeltme önerisi var",
             s2 == 201 and set(posted2) == {201} and sdetail.get("status") == "COMPLETED"
             and {"VERIFIED", "POSSIBLE", "UNCERTAIN"} <= union_class and "BANDIT" in union_src
             and "AUTH_TEST" in union_src and bool({"CHECK_DEPLOY", "DJANGO_CHECKLIST"} & union_src)
             and any(f.get("owasp_category") for f in all_findings) and len(with_reco) == len(all_findings),
             {"per_run": per_run, "with_recommendation": len(with_reco), "total": len(all_findings),
              "examples_by_class_and_source": sorted(examples.values(), key=lambda x: (x["classification"],
                                                                                      x["source"]))})

    # ------------------------------------------------------------------ OUT
    outcome_file = Path(tempfile.mkdtemp(prefix="h806-ui-")) / "outcome-run"
    ui_proc = None if args.skip_ui else start_ui(args, args.out, user, rid, srid, outcome_file)
    inj = compose("exec", "-T", "-e", "TK_SRC", "-e", "TK_MODULE", "-e", "TK_NAMES", "backend", "python", "manage.py",
                  "shell", stdin=INJECT, env={"TK_SRC": str(rid), "TK_MODULE": OUTCOME_MODULE,
                                              "TK_NAMES": json.dumps(list(EXPECTED))})
    marker = [ln for ln in inj.stdout.splitlines() if ln.startswith("TK_RESULT ")]
    created = json.loads(marker[-1][10:]) if marker else {"error": (inj.stderr or inj.stdout)[-800:]}
    orid = created.get("run_id")
    outcome_file.write_text(str(orid) if orid else "error", encoding="utf-8")
    o_detail, o_trans, o_samples = watch(api, token, orid, args.timeout) if orid else ({}, [], [])
    o_tests = all_pages(api, token, f"/api/generated-tests/?analysis_run={orid}") if orid else []
    observed = {t["test_name"]: t.get("latest_execution_status") for t in o_tests}
    o_ex = o_detail.get("execution") or {}
    o_contract = eta_contract(o_samples)
    rep.step("OUT-01", "Kontrollü modül normal yürütme yolundan geçti: PASS, FAIL, ERROR, TIMEOUT ve SKIPPED gerçek "
             "sandbox sonuçları olarak kaydedildi; yürütme sırasında canlı ilerleme ve ETA örnekleri gözlendi",
             created.get("start") == "queued" and observed == EXPECTED and bool(o_samples)
             and o_contract["eta_observed"] and not o_contract["fabricated"] and not o_contract["invalid"],
             {"created": created, "expected": EXPECTED, "observed": observed, "transitions": o_trans,
              "execution": {k: o_ex.get(k) for k in ("state", "outcome", "counts", "wall_ms")},
              "live_samples": o_samples[:40]})

    # ------------------------------------------------------------------ UI
    if ui_proc is None:
        rep.data["ui"] = "UI-01 koşulmadı (--skip-ui); başarılı sayılmaz"
        rep.data["note"] = ("OUT-01'deki test modülü elle yazılmış kontrollü bir fixture'dır (AI üretimi değildir); "
                            "yürütme ve sonuç aktarımı gerçektir.")
        return rep.finish(args.out / "h8-06-dogrulama.json")
    ui = finish_ui(*ui_proc, args.out)
    checks = ui.get("checks") or {}
    rep.step("UI-01", "Arayüz gerçek verilerle: sonuç kategorileri (Geçti/Kaldı/Hata/Zaman aşımı/Atlandı) ve test "
             "bazında yürütme satırları API ile aynı; canlı ilerleme ve ETA sözleşmesi (uydurma ETA yok, gerçek ETA "
             "görüldü); güvenlik bulguları (sınıf, OWASP, öneri); üretilen testler; ekran görüntüleri",
             bool(checks) and all(v.get("ok") for v in checks.values()), ui)

    rep.data["note"] = ("OUT-01'deki test modülü elle yazılmış kontrollü bir fixture'dır (AI üretimi değildir); "
                        "yürütme, sonuç aktarımı ve arayüz gösterimi gerçektir.")
    return rep.finish(args.out / "h8-06-dogrulama.json")


if __name__ == "__main__":
    sys.exit(main())
