"""H7-03 / Issue #54 — dondurulmuş manifest ile ham gözlemleri karşılaştırır (değerlendirme kararı burada verilir).

Girdi: ``evaluation/raw/observations-deterministic.json``, ``observations-llm.json``, ``controlled.json`` (CI
artifact'larından değiştirilmeden kopyalanır). Çıktı: ``evaluation/results.{json,csv}``, ``metrics.json``,
``method_comparison.csv``, ``figures/*.svg``. Beklenen davranış manifestten okunur ve DEĞİŞTİRİLMEZ.

Değerlendirme durumları (Pytest durumlarından ayrıdır): SUCCESS, FAILURE, BLOCKED, NOT_APPLICABLE.

    python experiments/h7_03_surprise_inputs/scripts/score.py
"""
from __future__ import annotations

import csv
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("H703_RAW") or ROOT / "evaluation" / "raw")
OUTD = Path(os.environ.get("H703_OUTD") or ROOT / "evaluation")
ROLE_SUFFIX = {"anonymous": "ANONYMOUS", "user": "USER", "owner": "OWNER", "admin": "ADMIN"}
EXECUTED = ("PASS", "FAIL", "ERROR", "TIMEOUT", "SKIPPED")


def _load(name):
    p = RAW / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


MANIFEST = json.loads((ROOT / "scenario_manifest.json").read_text(encoding="utf-8"))
LABELS = json.loads((ROOT / "evaluation" / "hidden_labels.json").read_text(encoding="utf-8"))
DET, LLM, CTRL = _load("observations-deterministic.json"), _load("observations-llm.json"), _load("controlled.json")
RUNS = {**DET.get("runs", {}), **LLM.get("runs", {})}
API = {**DET.get("api", {}), **LLM.get("api", {})}
PROVIDER = {**DET.get("provider", {}), **LLM.get("provider", {})}


def _sid(code, role):
    return f"{code}-{ROLE_SUFFIX[role]}"


def _run(key):
    r = RUNS.get(key)
    if r is None:
        return None, f"gözlem yok: {key}"
    return r, None


def _execs(run):
    return {e["requirement_code"]: e for e in run.get("executions") or []}


def _skips(run):
    return {s["scenario_id"]: s.get("code") for s in ((run.get("generation") or {}).get("skipped_scenarios") or [])}


def _generated(run):
    return {t["requirement_code"] for t in run.get("generated_tests") or []}


def res(status, observed, detail=""):
    return {"status": status, "observed": observed, "detail": detail}


# ----------------------------------------------------------------------------------------------- yargıçlar

def j_reference_rule(s):
    run, err = _run(s["judge"]["run"])
    if err:
        return res("BLOCKED", "", err)
    if run.get("create_status") not in (None, 201):
        return res("FAILURE", f"analiz oluşturulamadı: {run.get('create_status')} {run.get('create_error')}")
    code = s["judge"]["requirement"]
    ex, sk, gen = _execs(run), _skips(run), _generated(run)
    parts, bad = [], []
    for r in s["expected_mvp"]["roles"]:
        sid = _sid(code, r["role"])
        exp = r["expected_mvp"]
        e = ex.get(sid)
        got = e["status"] if e else (f"ATLANDI:{sk[sid]}" if sid in sk else ("ÜRETİLDİ/YÜRÜTÜLMEDİ" if sid in gen else "YOK"))
        parts.append(f"{r['role']}={got}")
        if not exp["generated"]:
            if sid in gen or sk.get(sid) != exp["skip_code"]:
                bad.append(f"{r['role']}: beklenen atlama {exp['skip_code']}, gözlenen {got}")
            continue
        if not e or e["status"] not in exp["pytest"]:
            bad.append(f"{r['role']}: beklenen {exp['pytest']}, gözlenen {got}")
            continue
        if exp.get("error_type") and e.get("error_type") != exp["error_type"]:
            bad.append(f"{r['role']}: hata türü {e.get('error_type')} ≠ {exp['error_type']}")
        if "error_type_any" in exp and e.get("error_type") not in exp["error_type_any"]:
            bad.append(f"{r['role']}: hata türü {e.get('error_type')} ∉ {exp['error_type_any']}")
    want_status = s["expected_mvp"]["run_status"]
    if run.get("final_status") != want_status:
        bad.append(f"çalışma durumu {run.get('final_status')} ≠ {want_status}")
    fx = s["expected_mvp"].get("finding")
    if fx:
        hit = [f for f in run.get("findings") or [] if f["source"] == fx["source"] and f["rule_id"] == fx["rule_id"]
               and code in (f.get("title") or "")]
        if not hit:
            bad.append(f"beklenen bulgu yok: {fx['rule_id']}")
        elif hit[0]["classification"] != fx["classification"] or hit[0]["owasp_category"] != fx["owasp"]:
            bad.append(f"bulgu {hit[0]['classification']}/{hit[0]['owasp_category']} ≠ {fx['classification']}/{fx['owasp']}")
        parts.append(f"bulgu={hit[0]['rule_id']}/{hit[0]['classification']}/{hit[0]['owasp_category']}" if hit else "bulgu=yok")
    return res("FAILURE" if bad else "SUCCESS", "; ".join(parts), "; ".join(bad))


def _ast_pairs(project, add=()):
    exp = LABELS["expected_ast"][project]
    return {(p, m) for p, ms in list(exp["supported"]) + list(add) for m in ms}, exp["uncertain_expected"]


def ast_metrics(project, add=()):
    run, err = _run(f"{project}:RULE_BASED")
    if err or not run.get("ast"):
        return None
    E, unc = _ast_pairs(project, add)
    O = {(o["path"], o["http_method"]) for o in run["ast"].get("operations") or []}
    tp = len(E & O)
    prec = tp / len(O) if O else 0.0
    rec = tp / len(E) if E else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    reported = bool(run["ast"].get("unresolved")) or any(o.get("uncertainties") for o in run["ast"]["operations"] or [])
    return {"expected": len(E), "observed": len(O), "tp": tp, "missed": sorted(map(list, E - O)),
            "spurious": sorted(map(list, O - E)), "precision": round(prec, 3), "recall": round(rec, 3),
            "f1": round(f1, 3), "uncertainty_expected": bool(unc), "uncertainty_reported": reported}


def j_ast(s):
    m = ast_metrics(s["judge"]["project"])
    if m is None:
        return res("BLOCKED", "", "AST gözlemi yok")
    ok = m["precision"] == 1.0 and m["recall"] == 1.0 and (m["uncertainty_reported"] or not m["uncertainty_expected"])
    obs = f"P={m['precision']} R={m['recall']} F1={m['f1']}; eksik={m['missed']}; fazla={m['spurious']}; belirsizlik raporu={m['uncertainty_reported']}"
    return res("SUCCESS" if ok else "FAILURE", obs)


def j_api(s):
    o = API.get(s["judge"]["key"])
    if o is None:
        return res("BLOCKED", "", "gözlem yok")
    e = s["expected_mvp"]
    code = (o.get("error") or {}).get("code") if isinstance(o.get("error"), dict) else None
    bad = []
    if "http_status" in e and o.get("status") != e["http_status"]:
        bad.append(f"HTTP {o.get('status')} ≠ {e['http_status']}")
    if "code" in e and code != e["code"]:
        bad.append(f"kod {code} ≠ {e['code']}")
    if e.get("project_created") is False and o.get("project_id"):
        bad.append("proje oluşturuldu")
    if e.get("run_created") is False and o.get("runs_after"):
        bad.append(f"analiz kaydı oluştu ({o.get('runs_after')})")
    rid = (o.get("error") or {}).get("request_id_present") if isinstance(o.get("error"), dict) else None
    return res("FAILURE" if bad else "SUCCESS", f"HTTP {o.get('status')} kod={code} request_id={rid}", "; ".join(bad))


def j_archive_traversal(s):
    o = API.get("upload_traversal")
    if o is None:
        return res("BLOCKED", "", "gözlem yok")
    if o["status"] == 400:
        return res("SUCCESS", "HTTP 400 (arşiv reddedildi)")
    text = (o.get("body_excerpt") or "").lower()
    reported = "kacak" in text and "rejected" in text
    run = RUNS.get("traversal:RULE_BASED") or {}
    return res("SUCCESS" if o["status"] == 201 and reported else "FAILURE",
               f"HTTP {o['status']}; güvensiz girdi raporda={reported}; çalışma={run.get('final_status')}")


def j_reference_variant(s):
    key = s["judge"]["key"]
    o = API.get(key)
    if o is None:
        return res("BLOCKED", "", "gözlem yok")
    e = s["expected_mvp"]
    prefix = {"reference_unknown_role": "VRY-ROL", "reference_endpoint_mismatch": "VRY-YOL",
              "reference_template_path": "VRY-SAB"}[key]
    if o["status"] == 400:
        ok = "reference_rejected_400" in e.get("outcome_any", [])
        return res("SUCCESS" if ok else "FAILURE", f"referans API'de 400 ({(o.get('error') or {}).get('code')})",
                   "" if ok else "beklenen: atlama tanısı")
    run = RUNS.get("referans_varyant:RULE_BASED")
    if not run:
        return res("BLOCKED", f"referans {o['status']}", "çalışma gözlemi yok")
    sk = {k: v for k, v in _skips(run).items() if k.startswith(prefix)}
    gen = [g for g in _generated(run) if g.startswith(prefix)]
    want = e.get("skip_code") or next((x.split("skip_")[1] for x in e.get("outcome_any", []) if x.startswith("skip_")), None)
    ok = not gen and sk and all(v == want for v in sk.values())
    return res("SUCCESS" if ok else "FAILURE", f"referans {o['status']}; atlama={sk}; üretilen={gen}")


def j_variant(s):
    key = s["judge"]["key"]
    up = API.get(f"upload_{key}") or {}
    run = RUNS.get(f"{key}:RULE_BASED")
    e = s["expected_mvp"]
    if up.get("status") and up["status"] != 201:
        ok = e.get("technical_error_reported") is True and "run_status" not in e and "authenticated_roles_skipped" not in e
        return res("SUCCESS" if ok else "FAILURE", f"yükleme HTTP {up['status']} {(up.get('error') or {}).get('code')}",
                   "" if ok else "beklenen: yüklemenin kabulü ve sonraki aşamada sonuç")
    if not run:
        return res("BLOCKED", "", "çalışma gözlemi yok")
    execs = run.get("executions") or []
    st = Counter(x["status"] for x in execs)
    bad = []
    if e.get("no_fake_pass_fail") and (st.get("PASS") or st.get("FAIL")):
        bad.append(f"PASS/FAIL üretildi: {dict(st)}")
    if e.get("technical_error_reported"):
        tech = run.get("error_code") or any(x.get("error_type") for x in execs) or (run.get("generation") or {}).get("llm_error_code") \
            or ((run.get("ast") or {}).get("status") not in (None, "complete"))
        if not tech:
            bad.append("teknik hata raporlanmadı")
    if "pytest_error_type" in e:
        if not execs or any(x["status"] != "ERROR" or x.get("error_type") != e["pytest_error_type"] for x in execs):
            bad.append(f"yürütmeler ERROR/{e['pytest_error_type']} değil: {[(x['status'], x.get('error_type')) for x in execs][:5]}")
        if any(x.get("error_origin") != e["error_origin"] for x in execs):
            bad.append(f"köken {sorted({x.get('error_origin') for x in execs}, key=str)} ≠ {e['error_origin']}")
    if "run_status" in e and run.get("final_status") != e["run_status"]:
        bad.append(f"çalışma {run.get('final_status')} ≠ {e['run_status']}")
    if "error_code" in e and run.get("error_code") != e["error_code"]:
        bad.append(f"hata kodu {run.get('error_code')} ≠ {e['error_code']}")
    if "authenticated_roles_skipped" in e:
        sk = _skips(run)
        auth = {k: v for k, v in sk.items() if not k.endswith("-ANONYMOUS")}
        if not auth or any(v != e["authenticated_roles_skipped"] for v in auth.values()):
            bad.append(f"kimlikli roller atlanmadı/yanlış kod: {auth}")
        if e.get("anonymous_tests_generated") and not any(g.endswith("-ANONYMOUS") for g in _generated(run)):
            bad.append("anonim testler üretilmedi")
    if e.get("no_verified_behavioural_from_redirect"):
        if any(f["source"] == "AUTH_TEST" and f["classification"] == "VERIFIED" for f in run.get("findings") or []):
            bad.append("yönlendirmeden VERIFIED davranışsal bulgu üretildi")
    if e.get("at_least_one_pass") and not st.get("PASS"):
        bad.append(f"hiç PASS yok: {dict(st)}")
    obs = f"çalışma={run.get('final_status')} kod={run.get('error_code')} yürütme={dict(st)} atlama={Counter(_skips(run).values()) or {}}"
    return res("FAILURE" if bad else "SUCCESS", obs, "; ".join(bad))


def j_llm_run(s):
    e, parts, bad = s["expected_mvp"], [], []
    for key in s["judge"]["runs"]:
        run = RUNS.get(key)
        if not run:
            return res("BLOCKED", "", f"gözlem yok: {key}")
        g = run.get("generation") or {}
        llm = run.get("llm") or {}
        parts.append(f"{key}: {g.get('method_used')}/{g.get('provider_used')}/{g.get('model_used')} fallback={g.get('fallback_applied')} "
                     f"çağrı={llm.get('llm_calls_success')}/{llm.get('llm_calls')}")
        for k in ("method_used", "fallback_applied", "provider_used"):
            if g.get(k) != e[k]:
                bad.append(f"{key}: {k}={g.get(k)} ≠ {e[k]}")
        if e.get("llm_calls_all_success") and not (llm.get("llm_calls") and llm.get("llm_calls_success") == llm.get("llm_calls")):
            bad.append(f"{key}: LLM çağrıları {llm.get('llm_calls_success')}/{llm.get('llm_calls')}")
    return res("FAILURE" if bad else "SUCCESS", " | ".join(parts), "; ".join(bad))


def j_provider(s):
    key = s["judge"]["key"]
    o = PROVIDER.get(key)
    if o is None:
        return res("BLOCKED", "", "gözlem yok")
    e, bad = s["expected_mvp"], []
    g = o.get("generation", o) if isinstance(o, dict) else {}
    if key == "ollama_unreachable_no_fallback":
        if o.get("status") != e["run_status"]:
            bad.append(f"durum {o.get('status')} ≠ {e['run_status']}")
        if o.get("error_code") != e["error_code"]:
            bad.append(f"kod {o.get('error_code')} ≠ {e['error_code']}")
        if o.get("generated") != e["generated"]:
            bad.append(f"üretilen {o.get('generated')}")
        return res("FAILURE" if bad else "SUCCESS", f"durum={o.get('status')} kod={o.get('error_code')} üretilen={o.get('generated')}", "; ".join(bad))
    for k in ("method_used", "fallback_applied", "provider_used", "llm_error_code"):
        if k in e and g.get(k) != e[k]:
            bad.append(f"{k}={g.get(k)} ≠ {e[k]}")
    if "llm_error_code_any" in e and g.get("llm_error_code") not in e["llm_error_code_any"]:
        bad.append(f"llm_error_code={g.get('llm_error_code')} ∉ {e['llm_error_code_any']}")
    return res("FAILURE" if bad else "SUCCESS",
               f"yöntem={g.get('method_used')} fallback={g.get('fallback_applied')} sağlayıcı={g.get('provider_used')} kod={g.get('llm_error_code')}",
               "; ".join(bad))


def j_controlled(s):
    path = s["judge"]["key"].split(".")
    o = CTRL
    for p in path:
        o = (o or {}).get(p)
    if o is None:
        return res("BLOCKED", "", "kontrollü gözlem yok")
    bad = []
    for k, v in s["expected_mvp"].items():
        if k == "repair_count_max":
            if (o.get("repair_count_max") or 0) > v:
                bad.append(f"onarım sayısı {o.get('repair_count_max')} > {v}")
        elif o.get(k) != v:
            bad.append(f"{k}={o.get(k)} ≠ {v}")
    return res("FAILURE" if bad else "SUCCESS", json.dumps({k: o.get(k) for k in s["expected_mvp"]}, ensure_ascii=False)[:300],
               "; ".join(bad))


def j_cleanup(s):
    c = [x.get("cleanup") for x in (DET, LLM) if x.get("cleanup")]
    if not c:
        return res("BLOCKED", "", "gözlem yok")
    left = sum(x["leftover_containers"] for x in c), sum(x["leftover_workspaces"] for x in c)
    return res("SUCCESS" if left == (0, 0) else "FAILURE", f"artık container={left[0]} çalışma alanı={left[1]} ({len(c)} iş)")


def j_run_state(s):
    run, err = _run(s["judge"]["run"])
    if err:
        return res("BLOCKED", "", err)
    e, bad = s["expected_mvp"], []
    st = Counter(x["status"] for x in run.get("executions") or [])
    if run.get("final_status") != e["run_status"]:
        bad.append(f"durum {run.get('final_status')} ≠ {e['run_status']}")
    if e.get("has_fail") and not st.get("FAIL"):
        bad.append("FAIL yok")
    if e.get("no_pass") and st.get("PASS"):
        bad.append("PASS uyduruldu")
    msg = (run.get("execution") or {}).get("message") or run.get("error_message")
    if e.get("message_present") and not msg:
        bad.append("açıklayıcı mesaj yok")
    return res("FAILURE" if bad else "SUCCESS", f"durum={run.get('final_status')} kod={run.get('error_code')} yürütme={dict(st)} mesaj={'var' if msg else 'yok'}",
               "; ".join(bad))


def j_db_execution(s):
    run, err = _run(s["judge"]["run"])
    if err:
        return res("BLOCKED", "", err)
    sid = _sid(s["judge"]["requirement"], s["judge"]["role"])
    e = _execs(run).get(sid)
    db = (run.get("db") or {}).get("attempts") or {}
    persisted = any("TIMEOUT" in v for v in db.values())
    ok = e and e["status"] == "TIMEOUT" and e.get("error_type") == "TIMEOUT" and persisted
    return res("SUCCESS" if ok else "FAILURE", f"API={e and e['status']}/{e and e.get('error_type')} süre={e and e.get('duration_ms')}ms; PostgreSQL={db}")


def progress_eval(run):
    snaps = [x for x in run.get("snapshots") or [] if x.get("status") == "EXECUTING" and x.get("total")]
    partial = [x for x in snaps if 0 < (x.get("done") or 0) < x["total"]]
    early = [x for x in snaps if (x.get("done") or 0) < 3]
    late = [x for x in partial if (x.get("done") or 0) >= 3]
    last = (run.get("snapshots") or [{}])[-1]
    return {"executing_snapshots": len(snaps), "partial": len(partial),
            "eta_null_before_3": all(x.get("eta_seconds") is None for x in early),
            "eta_values_after_3": [x.get("eta_seconds") for x in late],
            "eta_positive_after": bool(late) and all(isinstance(x.get("eta_seconds"), int) and x["eta_seconds"] > 0 for x in late),
            "terminal_status": last.get("status"), "terminal_eta": last.get("eta_seconds"), "terminal_percent": last.get("percent")}


def j_progress(s):
    run, err = _run(s["judge"]["run"])
    if err:
        return res("BLOCKED", "", err)
    p = progress_eval(run)
    e, bad = s["expected_mvp"], []
    if p["partial"] < e["partial_snapshots_min"]:
        bad.append("ara ilerleme gözlenmedi")
    if not p["eta_null_before_3"]:
        bad.append("yetersiz veriyle ETA")
    if not p["eta_positive_after"]:
        bad.append(f"3+ sonuçtan sonra ETA geçersiz: {p['eta_values_after_3']}")
    if p["terminal_eta"] is not None:
        bad.append(f"uçta ETA {p['terminal_eta']}")
    return res("FAILURE" if bad else "SUCCESS", json.dumps(p, ensure_ascii=False)[:300], "; ".join(bad))


def j_integrity(s):
    vals = {}
    for key in s["judge"]["runs"]:
        run = RUNS.get(key)
        if not run:
            return res("BLOCKED", "", f"gözlem yok: {key}")
        vals[key] = ((run.get("execution") or {}).get("integrity") or {}).get("tamper_suspected")
    return res("SUCCESS" if all(v is False for v in vals.values()) else "FAILURE", json.dumps(vals))


def j_finding(s):
    run, err = _run(s["judge"]["run"])
    if err:
        return res("BLOCKED", "", err)
    fx, bad = s["expected_mvp"]["finding"], []
    hit = [f for f in run.get("findings") or [] if f["rule_id"] in fx["rule_any"]]
    if not hit:
        return res("FAILURE", f"bulgu yok; kurallar={sorted({f['rule_id'] for f in run.get('findings') or []})}")
    f = hit[0]
    if f["classification"] != fx["classification"]:
        bad.append(f"sınıf {f['classification']} ≠ {fx['classification']}")
    if "owasp" in fx and f["owasp_category"] != fx["owasp"]:
        bad.append(f"OWASP {f['owasp_category']} ≠ {fx['owasp']}")
    if not set(fx.get("sources_include", [])) <= set(f.get("sources") or []):
        bad.append(f"kaynaklar {f.get('sources')} ⊉ {fx['sources_include']}")
    if s["expected_mvp"].get("no_verified_auth_test") and any(
            x["source"] == "AUTH_TEST" and x["classification"] == "VERIFIED" for x in run.get("findings") or []):
        bad.append("beklenmeyen VERIFIED davranışsal bulgu")
    return res("FAILURE" if bad else "SUCCESS",
               f"{f['rule_id']}/{f['classification']}/{f['owasp_category']} kaynak={f.get('sources')} öneri={'var' if f.get('recommendation') else 'yok'}",
               "; ".join(bad))


def j_no_finding(s):
    run, err = _run(s["judge"]["run"])
    if err:
        return res("BLOCKED", "", err)
    present = sorted({f["rule_id"] for f in run.get("findings") or []} & set(s["expected_mvp"]["absent_rules"]))
    return res("FAILURE" if present else "SUCCESS", f"etiketli negatiflerde bulunan={present}; tüm kurallar={sorted({f['rule_id'] for f in run.get('findings') or []})}")


def behavioural_set():
    flaws = {f["requirement"]: f for f in LABELS["controlled_flaws"]}
    found = []
    for key in ("randevu_api:RULE_BASED", "ekipman_api:RULE_BASED", "destek_api:RULE_BASED", "etkinlik_api:RULE_BASED"):
        for f in (RUNS.get(key) or {}).get("findings") or []:
            if f["source"] == "AUTH_TEST" and f["classification"] == "VERIFIED":
                req = next((c for c in flaws if c in (f.get("title") or "")), None)
                found.append({"run": key, "requirement": req, "rule_id": f["rule_id"], "owasp": f["owasp_category"],
                              "recommendation": bool(f.get("recommendation")), "title": f.get("title")})
    tp = [x for x in found if x["requirement"] and x["rule_id"] == flaws[x["requirement"]]["label"]
          and x["owasp"] == flaws[x["requirement"]]["owasp"]]
    fp = [x for x in found if x not in tp]
    fn = sorted(set(flaws) - {x["requirement"] for x in tp})
    return {"found": found, "tp": len(tp), "fp": len(fp), "fn": len(fn), "fn_requirements": fn,
            "recommendations_ok": all(x["recommendation"] for x in found)}


def j_behavioural_set(s):
    b = behavioural_set()
    ok = b["fp"] == 0 and b["fn"] == 0 and b["recommendations_ok"]
    return res("SUCCESS" if ok else "FAILURE", f"TP={b['tp']} FP={b['fp']} FN={b['fn']} eksik={b['fn_requirements']} öneri={b['recommendations_ok']}")


def j_ownership(s):
    o = DET.get("ownership", {}).get(s["judge"]["key"])
    if not o:
        return res("BLOCKED", "", "gözlem yok")
    want = s["expected_mvp"]["all_status"]
    bad = [f"{x['url']}={x['status']}" for x in o if x["status"] != want]
    return res("FAILURE" if bad else "SUCCESS", ", ".join(f"{x['url']}={x['status']}" for x in o), "; ".join(bad))


JUDGES = {"reference_rule": j_reference_rule, "ast": j_ast, "api": j_api, "archive_traversal": j_archive_traversal,
          "reference_variant": j_reference_variant, "variant": j_variant, "llm_run": j_llm_run, "provider": j_provider,
          "controlled": j_controlled, "not_applicable": lambda s: res("NOT_APPLICABLE", "", s["expected_mvp"].get("not_applicable", "")),
          "cleanup": j_cleanup, "run_state": j_run_state, "db_execution": j_db_execution, "progress": j_progress,
          "integrity": j_integrity, "finding": j_finding, "no_finding": j_no_finding,
          "behavioural_set": j_behavioural_set, "ownership": j_ownership}


# ----------------------------------------------------------------------------------------------- yöntem karşılaştırması

def method_comparison():
    rows = []
    sub = MANIFEST["llm_subset"]
    expected = {}
    for s in MANIFEST["scenarios"]:
        if s["judge"]["type"] == "reference_rule" and s["project"] in sub["projects"]:
            for r in s["expected_mvp"]["roles"]:
                expected[(s["project"], _sid(s["judge"]["requirement"], r["role"]))] = r["expected_mvp"]
    for (project, sid), exp in sorted(expected.items()):
        row = {"project": project, "scenario": sid, "expected": ",".join(exp.get("pytest", [])) or f"ATLA:{exp.get('skip_code')}"}
        for m in sub["methods"]:
            run = RUNS.get(f"{project}:{m}") or {}
            t = next((x for x in run.get("generated_tests") or [] if x["requirement_code"] == sid), None)
            e = _execs(run).get(sid)
            row[f"{m}_validation"] = t["validation_status"] if t else (f"ATLANDI:{_skips(run).get(sid)}" if sid in _skips(run) else "-")
            row[f"{m}_engine_method"] = t["generation_method"] if t else "-"
            row[f"{m}_execution"] = e["status"] if e else "-"
            row[f"{m}_correct"] = (bool(e) and e["status"] in exp.get("pytest", [])) if exp.get("generated") else (
                not t and _skips(run).get(sid) == exp.get("skip_code"))
        rows.append(row)
    summary = {}
    for m in sub["methods"]:
        runs = [RUNS.get(f"{p}:{m}") or {} for p in sub["projects"]]
        llm = [r.get("llm") or {} for r in runs]
        summary[m] = {
            "paired_scenarios": len(rows),
            "generated": sum(1 for r in rows if r[f"{m}_validation"] not in ("-",) and not str(r[f"{m}_validation"]).startswith("ATLANDI")),
            "valid_or_repaired": sum(1 for r in rows if r[f"{m}_validation"] in ("VALID", "REPAIRED")),
            "unverifiable": sum(1 for r in rows if r[f"{m}_validation"] == "UNVERIFIABLE"),
            "invalid": sum(1 for r in rows if r[f"{m}_validation"] == "INVALID"),
            "executed": sum(1 for r in rows if r[f"{m}_execution"] in EXECUTED),
            "correct_outcome": sum(1 for r in rows if r[f"{m}_correct"]),
            "execution_distribution": dict(Counter(r[f"{m}_execution"] for r in rows)),
            "method_used": sorted({(r.get("generation") or {}).get("method_used") or "-" for r in runs}),
            "fallback_applied": sorted({str((r.get("generation") or {}).get("fallback_applied")) for r in runs}),
            "model_used": sorted({(r.get("generation") or {}).get("model_used") or "-" for r in runs}),
            "llm_calls": sum(x.get("llm_calls") or 0 for x in llm),
            "llm_calls_success": sum(x.get("llm_calls_success") or 0 for x in llm),
            "completion_tokens": sum(x.get("completion_tokens") or 0 for x in llm),
            "wall_ms": [r.get("wall_ms") for r in runs],
        }
    return rows, summary


# ----------------------------------------------------------------------------------------------- figürler

def bar_svg(title, data: dict, path: Path, colors=None):
    w, bh, gap, left = 640, 26, 10, 230
    h = 50 + len(data) * (bh + gap)
    mx = max(data.values() or [1]) or 1
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" font-family="sans-serif" font-size="13">',
           f'<text x="10" y="24" font-size="15" font-weight="bold">{title}</text>']
    for i, (k, v) in enumerate(data.items()):
        y = 40 + i * (bh + gap)
        bw = int((w - left - 60) * v / mx)
        c = (colors or {}).get(k, "#3b6e8f")
        out += [f'<text x="10" y="{y + 18}">{k}</text>', f'<rect x="{left}" y="{y}" width="{bw}" height="{bh}" fill="{c}"/>',
                f'<text x="{left + bw + 6}" y="{y + 18}">{v}</text>']
    out.append("</svg>")
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


# ----------------------------------------------------------------------------------------------- v1.1 eki

ADDENDUM_PATH = ROOT / "v1_1" / "scenario_addendum_v1_1.json"


def j_ownership_v11(s):
    o = DET.get("ownership", {}).get("other_user")
    if not o:
        return res("BLOCKED", "", "gözlem yok")
    e, bad = s["expected_mvp"], []
    for x in o:
        is_list = "?" in x["url"]
        if is_list and (x["status"] != e["list_status"] or (x.get("items") or 0) != e["list_items"]):
            bad.append(f"{x['url']}={x['status']}/{x.get('items')}")
        if not is_list and x["status"] != e["detail_status"]:
            bad.append(f"{x['url']}={x['status']}")
    own = DET.get("ownership", {}).get("owner_view") or {}
    return res("FAILURE" if bad else "SUCCESS",
               ", ".join(f"{x['url']}={x['status']}/{x.get('items')}" for x in o) + f"; sahibin görünümü={own}", "; ".join(bad))


def addendum_results():
    if not ADDENDUM_PATH.exists():
        return None
    add = json.loads(ADDENDUM_PATH.read_text(encoding="utf-8"))
    corr = []
    for s in add["corrections"]:
        if s["id"] == "H703-AST-C":
            m = ast_metrics("destek_api", add=[tuple(x) for x in s["expected_ast_override"]["supported_add"]])
            if m is None:
                r = res("BLOCKED", "", "AST gözlemi yok")
            else:
                ok = m["precision"] == 1.0 and m["recall"] == 1.0
                r = res("SUCCESS" if ok else "FAILURE", f"P={m['precision']} R={m['recall']} F1={m['f1']}; eksik={m['missed']}; fazla={m['spurious']}")
        else:
            r = j_ownership_v11(s)
        corr.append({"scenario_id": s["id"], "version": s["version"], "correction": s["correction"],
                     "evaluation_status": r["status"], "observed_behavior": r["observed"], "detail": r["detail"]})
    sup = []
    for s in add["supplementary"]:
        r = JUDGES[s["judge"]["type"]](s)
        sup.append({"scenario_id": s["id"], "version": s["version"], "category": s["category"], "description": s["description"],
                    "evaluation_status": r["status"], "observed_behavior": r["observed"], "detail": r["detail"]})
    return {"corrections": corr, "supplementary": sup, "v1_2": v12_results()}


V12_PATH = ROOT / "v1_2" / "scenario_addendum_v1_2.json"
V12_TESTS = {"/api/prob/ag/": "test_v12_ag", "/api/prob/dosya/": "test_v12_dosya", "/api/prob/ortam/": "test_v12_ortam",
             "/api/prob/soket/": "test_v12_soket", "/api/prob/kullanici/": "test_v12_kullanici",
             "/api/prob/yavas/": "test_v12_yavas", "/api/prob/olay/": "test_v12_olay"}


def v12_results():
    if not V12_PATH.exists():
        return None
    add = json.loads(V12_PATH.read_text(encoding="utf-8"))
    g, b = CTRL.get("v12_gozcu"), CTRL.get("v12_bellek")
    out = []
    for sc in add["scenarios"]:
        sid = sc["id"]
        if "BLK" in sid:
            if not b:
                r = res("BLOCKED", "", "kontrollü gözlem yok")
            else:
                bad = []
                if b["run_status"] != sc["expected_run_status"]:
                    bad.append(f"durum {b['run_status']}")
                if b["error_code"] != sc["expected_error_code"]:
                    bad.append(f"kod {b['error_code']}")
                if b["row"]["status"] == "PASS":
                    bad.append("PASS uyduruldu")
                r = res("FAILURE" if bad else "SUCCESS", f"durum={b['run_status']} kod={b['error_code']} satır={b['row']} oom={b.get('oom_killed')} mesaj={b.get('message_present')}", "; ".join(bad))
        elif "RES-04" in sid:
            if not g:
                r = res("BLOCKED", "", "kontrollü gözlem yok")
            else:
                snaps = [x for x in g["snapshots"] if x["status"] == "EXECUTING" and x.get("total")]
                partial = [x for x in snaps if 0 < (x.get("done") or 0) < x["total"]]
                early = [x for x in snaps if (x.get("done") or 0) < 3]
                late = [x for x in partial if (x.get("done") or 0) >= 3]
                ok_pos = bool(late) and all(isinstance(x.get("eta_seconds"), int) and x["eta_seconds"] > 0 for x in late)
                bad = []
                if not partial:
                    bad.append("ara ilerleme yok")
                if not all(x.get("eta_seconds") is None for x in early):
                    bad.append("yetersiz veriyle ETA")
                if not ok_pos:
                    bad.append("3+ sonuçtan sonra ETA yok/geçersiz")
                if g.get("final_eta") is not None:
                    bad.append("uçta ETA")
                r = res("FAILURE" if bad else "SUCCESS",
                        f"EXECUTING görüntü={len(snaps)} ara={len(partial)} ETA(3+)={sorted({x.get('eta_seconds') for x in late}, key=str)} uç yüzde={g.get('final_percent')} uç ETA={g.get('final_eta')}",
                        "; ".join(bad))
        else:
            if not g:
                r = res("BLOCKED", "", "kontrollü gözlem yok")
            else:
                row = g["results"].get(V12_TESTS[sc["probe"]]) or {}
                bad = []
                if row.get("status") != sc["expected_pytest"]:
                    bad.append(f"{row.get('status')} ≠ {sc['expected_pytest']}")
                if sc.get("expected_error_type") and row.get("error_type") != sc["expected_error_type"]:
                    bad.append(f"hata türü {row.get('error_type')}")
                if sc.get("expected_integrity") and (g.get("integrity") or {}).get("tamper_suspected") is not True:
                    bad.append(f"bütünlük {g.get('integrity')}")
                r = res("FAILURE" if bad else "SUCCESS", f"{row.get('status')}/{row.get('error_type')} süre={row.get('duration_ms')}ms {row.get('summary', '')[:80]}", "; ".join(bad))
        out.append({"scenario_id": sid, "version": "1.2-kontrollu", "meaning": sc["meaning"],
                    "evaluation_status": r["status"], "observed_behavior": r["observed"], "detail": r["detail"]})
    return out


# ----------------------------------------------------------------------------------------------- ana akış

def main() -> int:
    results = []
    for s in MANIFEST["scenarios"]:
        r = JUDGES[s["judge"]["type"]](s)
        run_key = s["judge"].get("run") or (s["judge"].get("runs") or [None])[0]
        run = RUNS.get(run_key) or {}
        gen = run.get("generation") or {}
        src = LLM if run_key and run_key in LLM.get("runs", {}) else DET
        results.append({
            "scenario_id": s["id"], "family": s["family"], "project": s.get("project"), "input_type": s["input_type"],
            "category": s["category"], "polarity": s["polarity"], "http_method": s.get("http_method"),
            "endpoint": s.get("endpoint"), "description": s["description"],
            "expected_behavior": json.dumps(s["expected_mvp"], ensure_ascii=False),
            "observed_behavior": r["observed"], "evaluation_status": r["status"], "detail": r["detail"],
            "method_requested": gen.get("method_requested") or ((run.get("request") or {}).get("method")),
            "method_used": gen.get("method_used"), "provider": gen.get("provider_used") or gen.get("provider_requested"),
            "model": gen.get("model_used") or gen.get("model_requested"),
            "execution_mode": "CONTROLLED" if s["judge"]["type"] == "controlled" else ("NOT_APPLICABLE" if s["judge"]["type"] == "not_applicable" else "REAL_MVP"),
            "error_category": run.get("error_code") or gen.get("llm_error_code") or None,
            "security_finding_category": (s["expected_mvp"].get("finding") or {}).get("rule_id") if isinstance(s["expected_mvp"].get("finding"), dict) else None,
            "duration_ms": (run.get("snapshots") or [{}])[-1].get("t_ms") if run.get("snapshots") else None,
            "evidence": s["evidence"], "workflow_run": src.get("workflow_run"), "tested_commit": src.get("head_sha") or src.get("commit"),
            "related_issue": "#54",
        })
    st = Counter(r["evaluation_status"] for r in results)
    total = len(results)
    na = st.get("NOT_APPLICABLE", 0)
    evaluated = st.get("SUCCESS", 0) + st.get("FAILURE", 0)
    applicable = total - na

    def ratio(a, b):
        return None if b == 0 else round(a / b, 4)
    by_cat = defaultdict(Counter)
    by_fam = defaultdict(Counter)
    for r in results:
        by_cat[r["category"]][r["evaluation_status"]] += 1
        by_fam[r["family"]][r["evaluation_status"]] += 1
    rows, msum = method_comparison()
    all_runs = list(RUNS.values())
    exec_dist = Counter(e["status"] for r in all_runs for e in r.get("executions") or [])
    gen_count = sum(len(r.get("generated_tests") or []) for r in all_runs)
    val_dist = Counter(t["validation_status"] for r in all_runs for t in r.get("generated_tests") or [])
    llm_attempts = sum((r.get("llm") or {}).get("llm_calls") or 0 for r in all_runs)
    beh = behavioural_set()
    metrics = {
        "total_planned": total, "evaluated": evaluated, "success": st.get("SUCCESS", 0), "failure": st.get("FAILURE", 0),
        "blocked": st.get("BLOCKED", 0), "not_applicable": na,
        "evaluated_success_rate": ratio(st.get("SUCCESS", 0), evaluated),
        "applicable_coverage": ratio(evaluated, applicable),
        "overall_success_among_applicable": ratio(st.get("SUCCESS", 0), applicable),
        "by_category": {k: dict(v) for k, v in sorted(by_cat.items())},
        "by_family": {k: dict(v) for k, v in sorted(by_fam.items())},
        "polarity": dict(Counter(s["polarity"] for s in MANIFEST["scenarios"])),
        "http_methods": dict(Counter(s["http_method"] for s in MANIFEST["scenarios"] if s["http_method"])),
        "unique_project_families": 4, "observation_fixtures": 2,
        "scenario_method_combinations": total + 2 * len(rows),
        "generated_tests_total": gen_count, "validation_distribution": dict(val_dist),
        "executed_tests_total": sum(v for k, v in exec_dist.items() if k in EXECUTED),
        "execution_distribution": dict(exec_dist), "llm_provider_attempts": llm_attempts,
        "evaluation_runs": len(all_runs),
        "ast": {p: ast_metrics(p) for p in ("randevu_api", "ekipman_api", "destek_api", "etkinlik_api")},
        "method_comparison": msum,
        "behavioural_security": {k: v for k, v in beh.items() if k != "found"},
        "workflow_runs": sorted({x for x in (DET.get("workflow_run"), LLM.get("workflow_run")) if x}),
        "tested_commits": sorted({x for x in (DET.get("head_sha"), LLM.get("head_sha")) if x}),
        "harness_errors": DET.get("errors", []) + LLM.get("errors", []),
        "progress_gozcu": progress_eval(RUNS.get("gozcu_api:RULE_BASED") or {}),
        "ui_sync_samples": DET.get("ui", {}).get("sync_samples", []),
    }
    # Güvenlik etiketli alt küme (yalnızca açıkça etiketlenmiş beklentiler): davranışsal kusurlar + SEC-01..06
    sec = {r["scenario_id"]: r["evaluation_status"] for r in results if r["category"] == "guvenlik-bulgusu"}
    tp_cfg = sum(1 for k in ("H703-SEC-01", "H703-SEC-02", "H703-SEC-03", "H703-SEC-05", "H703-SEC-06") if sec.get(k) == "SUCCESS")
    fn_cfg = 5 - tp_cfg
    b_run = RUNS.get("ekipman_api:RULE_BASED") or {}
    neg = next(s for s in MANIFEST["scenarios"] if s["id"] == "H703-SEC-04")["expected_mvp"]["absent_rules"]
    fp_cfg = len({f["rule_id"] for f in b_run.get("findings") or []} & set(neg))
    tp, fp, fn = beh["tp"] + tp_cfg, beh["fp"] + fp_cfg, beh["fn"] + fn_cfg
    prec = ratio(tp, tp + fp)
    rec = ratio(tp, tp + fn)
    metrics["security_labeled_subset"] = {"definition": "3 kontrollü davranışsal kusur + 5 etiketli yapılandırma/statik bulgu (SEC-01,02,03,05,06); FP: davranışsal fazlalık + B'nin etiketli güvenli ayarlarında bulgu (SEC-04). Etiketlenmemiş bulgular TN/FP sayılmaz.",
                                          "tp": tp, "fp": fp, "fn": fn, "precision": prec, "recall": rec,
                                          "f1": None if not prec or not rec else round(2 * prec * rec / (prec + rec), 4)}
    v11 = addendum_results()
    if v11:
        corrected = {c["scenario_id"]: c["evaluation_status"] for c in v11["corrections"]}
        st11 = Counter(corrected.get(r["scenario_id"], r["evaluation_status"]) for r in results)
        ev11 = st11.get("SUCCESS", 0) + st11.get("FAILURE", 0)
        sup = Counter(x["evaluation_status"] for x in v11["supplementary"])
        metrics["v1_1"] = {
            "note": "v1.0 birincil sonuçtur. Aşağıdakiler belgelenmiş kurgu düzeltmeleri ve ayrı ek ölçümlerdir.",
            "corrected_v1_0_view": {"success": st11.get("SUCCESS", 0), "failure": st11.get("FAILURE", 0),
                                     "blocked": st11.get("BLOCKED", 0), "not_applicable": st11.get("NOT_APPLICABLE", 0),
                                     "evaluated_success_rate": ratio(st11.get("SUCCESS", 0), ev11),
                                     "overall_success_among_applicable": ratio(st11.get("SUCCESS", 0), total - st11.get("NOT_APPLICABLE", 0))},
            "supplementary": {"total": len(v11["supplementary"]), **dict(sup)},
            "v1_2_controlled_sandbox": dict(Counter(x["evaluation_status"] for x in (v11.get("v1_2") or []))),
            "progress_gozcu_v11": progress_eval(RUNS.get("gozcu_api_v11:RULE_BASED") or {}),
        }
        OUTD.mkdir(parents=True, exist_ok=True)
        (OUTD / "results_v1_1.json").write_text(json.dumps(v11, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8", newline="\n")
    OUTD.mkdir(parents=True, exist_ok=True)
    (OUTD / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    with (OUTD / "results.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
    with (OUTD / "method_comparison.csv").open("w", encoding="utf-8", newline="") as fh:
        if rows:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    (OUTD / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    fig = OUTD / "figures"
    fig.mkdir(exist_ok=True)
    bar_svg("Değerlendirme durumu (90 senaryo)", {k: st.get(k, 0) for k in ("SUCCESS", "FAILURE", "BLOCKED", "NOT_APPLICABLE")},
            fig / "durum-dagilimi.svg", {"SUCCESS": "#2e7d32", "FAILURE": "#c62828", "BLOCKED": "#f9a825", "NOT_APPLICABLE": "#757575"})
    bar_svg("Kategoriye göre senaryo sayısı", {k: sum(v.values()) for k, v in sorted(by_cat.items())}, fig / "kategori-dagilimi.svg")
    bar_svg("Kategoriye göre SUCCESS", {k: v.get("SUCCESS", 0) for k, v in sorted(by_cat.items())}, fig / "kategori-basari.svg", None)
    bar_svg("Ortak alt kümede doğru sonuç (yöntem)", {m: v["correct_outcome"] for m, v in msum.items()}, fig / "yontem-karsilastirma.svg")
    bar_svg("Gerçek yürütme sonuç dağılımı (tüm koşular)", dict(sorted(exec_dist.items())), fig / "yurutme-dagilimi.svg")
    print(json.dumps({k: metrics[k] for k in ("total_planned", "evaluated", "success", "failure", "blocked", "not_applicable",
                                              "evaluated_success_rate", "applicable_coverage", "overall_success_among_applicable")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
