"""Nihai koşunun ortak senaryo tablosu ve kapsam duyarlılık analizi (keşifsel).

**Keşifsel analizdir; ön kayıtlı metrikleri değiştirmez.** Birincil sonuçlar ``experiments/final_eval/final_stats.py``
ile üretilen tablolardır (docs/evaluation/h10-02/metrik-tanimlari.md). Bu betik aynı kanıtı (``diagnostic.json``)
ve aynı puanlayıcıyı (``score_final.evaluate_final``) kullanır; yeni bir puanlama kuralı tanımlamaz.

Üretilenler:

* **Ortak senaryo tablosu**: her (model, yöntem, tekrar, uygulama, senaryo) için bir satır. Planlı senaryo kümesi
  ürünün referansından türetilir (``dev_stats.planned_from_reference``), böylece hiç izi olmayan senaryolar da
  satır olarak görünür. Senaryonun kaldığı aşama:

  - ``atlandi``: ürün senaryoyu gerekçeyle atladı (``skipped``);
  - ``izsiz``: ne test ne gerekçeli atlama var (neden varsa ``diagnostics`` satırından okunur);
  - ``yurutulmedi``: test üretildi ama yürütülmedi (ör. doğrulamada elendi);
  - ``yurutme_hatasi``: yürütüldü ama yürütme kanıtı yok (ERROR, TIMEOUT, gözlenen durumu olmayan FAIL);
  - ``yurutuldu``: PASS ya da gözlenen durumu kayıtlı FAIL. Puanlayıcının "denenmiş" tanımıyla aynıdır
    (``score_security.attempted``).

  Etiketli kümeyle (``--set``) çalıştırılırsa etiket sütunları, tespit sonucu (TP/FP/FN/TN/MISMATCH/DENENMEDI) ve
  doğru sonuç eklenir.
* **Kapsam duyarlılık analizi**: ön kayıtlı F1, denenmeyen senaryoları dışarıda bırakır. Duyarlılık F1'inde
  **denenmeyen açıklı senaryolar FN sayılır**; denenmeyen güvenli senaryolar FP üretemeyeceği için dışarıda kalır.
  Kapsam = tespit kümesinde denenen / tespit kümesindeki uygulanabilir senaryo.
* **Kayıt düzeltmeli analiz**: ürün gözlenen durumu yalnızca davranışsal güvenlik bulgusu üretirken kaydeder. Gözlenen
  durumu boş FAIL'lerde durum, ürünün kendi ayrıştırma kuralıyla hata mesajından kurtarılır (``kayit_tamamla``) ve
  aynı puanlayıcı yeniden çalıştırılır; bulgular değiştirilmez.
* **Betimsel maliyet**: LLM süresi, token, çağrı sayısı, yedek (kural tabanlı) test sayısı, teşhis adımı süresi.
  Önceden kaydedildiği gibi yalnızca betimseldir; çıkarımsal test yapılmaz.

Kullanım:
  python experiments/final_analysis/senaryo_tablosu.py --set docs/evaluation/h10-02/nihai-kume \\
      --diagnostic <diagnostic.json> [...] --out <klasör>
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "experiments/final_eval"), str(ROOT / "experiments/paper_stats"),
                str(ROOT / "experiments/security_eval")]
from score_final import evaluate_final, labels_for  # noqa: E402  (kendi sys.path eklerini yapar)
from final_stats import RULE, identity  # noqa: E402
from dev_stats import LABELS, N_BOOT, ORDER, SEED, planned_from_reference  # noqa: E402
from actor_replay import replay_actor_match  # noqa: E402
from kume import OWASP_TO_TYPE, apps, load_ground_truth  # noqa: E402
from score_security import ROLE, RULE_TO_TYPE  # noqa: E402
from agent.evaluation.significance import bootstrap_f1_interval  # noqa: E402

STAGES = ("atlandi", "izsiz", "yurutulmedi", "yurutme_hatasi", "yurutuldu")
_DIAG = re.compile(r"(?P<sid>[A-Z0-9]+(?:-[A-Z0-9]+)+) üretilmedi \((?P<code>[A-Z_]+)\):\s*(?P<detail>.*)$")
_ELAPSED = re.compile(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\):\s*([\d:.]+)")
COLUMNS = ["model", "yontem", "tekrar", "uygulama", "senaryo", "gereksinim", "rol", "metot", "uc", "beklenen_durum",
           "asama", "neden_kodu", "neden", "motor", "ilk_gecis", "dogrulama", "onarim", "aktor_uyumu",
           "yurutme", "gozlenen_durum", "hata_turu", "yurutme_ms", "bulgu", "bulgu_turu", "llm_ms",
           "prompt_token", "completion_token"]
LABEL_COLUMNS = ["tur", "uygulanabilir", "acik", "acik_turu", "tespit_kumesi", "tespit_sonucu",
                 "tespit_sonucu_tur_eslesmeli", "dogru_sonuc"]


def asama(test: dict | None, skipped: dict | None) -> str:
    if test is None:
        return "atlandi" if skipped else "izsiz"
    ex = test.get("execution")
    if not ex or ex.get("status") in (None, "NOT_EXECUTED"):
        return "yurutulmedi"
    if ex.get("status") == "PASS" or (ex.get("status") == "FAIL" and ex.get("observed_status")):
        return "yurutuldu"
    return "yurutme_hatasi"


def uretilmeme_nedeni(run: dict, sid: str) -> tuple[str, str]:
    for s in run.get("skipped") or []:
        if s.get("scenario_id") == sid:
            return s.get("code") or "", s.get("detail") or ""
    for line in run.get("diagnostics") or []:
        m = _DIAG.search(line)
        if m and m["sid"] == sid:
            return m["code"], m["detail"].strip()
    return "", ""


def _reference_index(run: dict) -> dict[str, dict]:
    out = {}
    for x in run.get("reference") or []:
        if x.get("category") != "ACCESS_RULE":
            continue
        spec = x["specification"]
        for k, status in spec["expected_status_by_role"].items():
            out[f"{x['requirement_code']}-{ROLE.get(k, k.upper())}"] = {
                "gereksinim": x["requirement_code"], "rol": ROLE.get(k, k.upper()),
                "metot": spec["method"].upper(), "uc": spec["endpoint"], "beklenen_durum": status}
    return out


def _claims(run: dict) -> dict[str, str]:
    """Senaryo → ürünün kanıtlı güvenlik bulgusu türü (etiket gerektirmez)."""
    out = {}
    for f in run.get("findings") or []:
        for ev in f.get("evidence") or (f.get("details") or {}).get("evidence") or []:
            if ev.get("source") == "AUTH_TEST" and ev.get("requirement_code"):
                out.setdefault(ev["requirement_code"], RULE_TO_TYPE.get(f["rule_id"], f["rule_id"]))
    return out


def _label_index(doc: dict, set_root: Path) -> dict[str, dict]:
    """``proje|senaryo`` → etiket ve puanlayıcı sonuçları (türden bağımsız ve tür eşleşmeli)."""
    app_dirs = apps(set_root)
    agn = evaluate_final(doc, set_root, match_type=False)
    mat = evaluate_final(doc, set_root, match_type=True)
    out = {}
    for run in doc["runs"]:
        rows = load_ground_truth(app_dirs[run["project"]])
        det = {lb.scenario_id for lb in labels_for(rows)[0]}
        pv = {e["project"]: e for e in agn["per_variant"]}[run["project"]]
        pm = {e["project"]: e for e in mat["per_variant"]}[run["project"]]
        for s in rows:
            sid = s["scenario_id"]
            key = f"{run['project']}|{sid}"

            def outcome(p):
                if sid not in det:
                    return ""
                if sid in p["per_scenario"]:
                    return p["per_scenario"][sid]
                return "DENENMEDI" if sid in p["not_attempted"] else "UYGULANAMAZ"

            out[key] = {"tur": s["kind"], "uygulanabilir": bool(s["applicable"]), "acik": bool(s["vulnerable"]),
                        "acik_turu": OWASP_TO_TYPE.get(s.get("vulnerability_type")) if s["vulnerable"] else "",
                        "tespit_kumesi": sid in det, "tespit_sonucu": outcome(pv),
                        "tespit_sonucu_tur_eslesmeli": outcome(pm),
                        "dogru_sonuc": agn["correctness"]["per_scenario"].get(key) if s["applicable"] else None}
    return out


def satirlar(doc: dict, set_root: Path | None = None) -> list[dict]:
    model, method, rep = identity(doc)
    labels = _label_index(doc, set_root) if set_root else None
    planned = planned_from_reference(doc)
    rows = []
    for run in doc["runs"]:
        ref = _reference_index(run)
        tests = {t["scenario"]: t for t in run.get("tests") or []}
        skipped = {s["scenario_id"]: s for s in run.get("skipped") or []}
        claims = _claims(run)
        sids = sorted({k.split("|", 1)[1] for k in planned if k.split("|", 1)[0] == run["project"]} | set(tests))
        for sid in sids:
            t = tests.get(sid)
            ex = (t or {}).get("execution") or {}
            val = (t or {}).get("validation") or {}
            llm = (t or {}).get("llm") or {}
            code, why = ("", "") if t else uretilmeme_nedeni(run, sid)
            actor = None
            if t and val.get("first_pass_outcome") == "VALID":
                actor = replay_actor_match(t, run.get("reference") or [])
            r = {"model": model, "yontem": method, "tekrar": rep, "uygulama": run["project"], "senaryo": sid,
                 **ref.get(sid, {"gereksinim": sid.rpartition("-")[0], "rol": sid.rpartition("-")[2], "metot": "",
                                 "uc": "", "beklenen_durum": None}),
                 "asama": asama(t, skipped.get(sid)), "neden_kodu": code, "neden": why,
                 "motor": (t or {}).get("engine") or "", "ilk_gecis": val.get("first_pass_outcome") or "",
                 "dogrulama": val.get("outcome") or "", "onarim": (t or {}).get("repair_count"),
                 "aktor_uyumu": actor, "yurutme": ex.get("status") or "", "gozlenen_durum": ex.get("observed_status"),
                 "hata_turu": ex.get("error_type") or "", "yurutme_ms": ex.get("duration_ms"),
                 "bulgu": sid in claims, "bulgu_turu": claims.get(sid, ""), "llm_ms": llm.get("latency_ms"),
                 "prompt_token": llm.get("prompt_tokens"), "completion_token": llm.get("completion_tokens")}
            if labels is not None:
                lab = labels.get(f"{run['project']}|{sid}")
                if lab is None:
                    raise SystemExit(f"etiketi olmayan planlı senaryo: {run['project']}|{sid}")
                r.update(lab)
            rows.append(r)
    return rows


# ------------------------------------------------------------------ kayıt düzeltmeli analiz
# Ürünün ayrıştırıcısının birebir kopyası (backend/core/security_analysis.py, ``observed_from_failure``). Ürün,
# gözlenen durumu yalnızca davranışsal güvenlik bulgusu üretirken kaydeder; 400 bekleyen girdi doğrulama testlerinde
# ve güvenlik testi sayılmayan testlerde FAIL mesajında yazan gözlenen durum boş kalır. Buradaki kopya Django
# kurulumu gerektirmesin diye ayrı tutulur; davranışı testlerle sabitlenmiştir.
_H304_RX = re.compile(r"check=status expected=(\d{3}) observed=(\d{3})")
_ASSERT_RX = re.compile(r"assert (\d{3}) == (\d{3})\b")
_RESPONSE_RX = re.compile(r"where (\d{3}) = <\w*Response status_code=(\d{3})\b")


def gozlenen_kurtar(summary: str, expected: int | None) -> int | None:
    summary = summary or ""
    m = _H304_RX.search(summary)
    if m:
        return int(m.group(2))
    if expected is None:
        return None
    a = _ASSERT_RX.search(summary)
    if not a:
        return None
    left, right = int(a.group(1)), int(a.group(2))
    from_response = {int(w.group(1)) for w in _RESPONSE_RX.finditer(summary) if w.group(1) == w.group(2)}
    if left in from_response and right == expected:
        return left
    if right in from_response and left == expected:
        return right
    return None


def kayit_tamamla(doc: dict) -> tuple[dict, int]:
    """Gözlenen durumu boş FAIL'lerde mesajdan kurtarılmış bir **kopya** ve tamamlanan test sayısı. Özgün kanıt
    değişmez; bulgular (``findings``) olduğu gibi kalır, yani ürünün bulgu üretmediği bir açık FN olur."""
    out = json.loads(json.dumps(doc))
    n = 0
    for run in out["runs"]:
        ref = _reference_index(run)
        for t in run.get("tests") or []:
            ex = t.get("execution") or {}
            if ex.get("status") != "FAIL" or ex.get("observed_status"):
                continue
            obs = gozlenen_kurtar(ex.get("error_summary"), (ref.get(t["scenario"]) or {}).get("beklenen_durum"))
            if obs is not None:
                ex["observed_status"] = obs
                n += 1
    return out, n


def _f1(tp: int, fp: int, fn: int) -> float | None:
    d = 2 * tp + fp + fn
    return None if d == 0 else 2 * tp / d


def duyarlilik(doc: dict, set_root: Path, match_type: bool = False) -> dict:
    ev = evaluate_final(doc, set_root, match_type=match_type)
    app_dirs = apps(set_root)
    outcomes, untried_v, untried_s, tried, untried_ids = [], 0, 0, 0, []
    tot = Counter()
    for pv in ev["per_variant"]:
        vuln = {s["scenario_id"]: bool(s["vulnerable"]) for s in load_ground_truth(app_dirs[pv["project"]])}
        outcomes += list(pv["per_scenario"].values())
        tried += len(pv["per_scenario"])
        for k in ("tp", "fp", "fn", "tn"):
            tot[k] += pv[k]
        for sid in pv["not_attempted"]:
            untried_ids.append(f"{pv['project']}|{sid}")
            if vuln[sid]:
                untried_v += 1
            else:
                untried_s += 1
    sens = outcomes + ["FN"] * untried_v
    n_det = tried + untried_v + untried_s
    iv = lambda o: None if not o else bootstrap_f1_interval(o, n_boot=N_BOOT, seed=SEED)  # noqa: E731
    return {**dict(tot), "denenmeyen": untried_v + untried_s, "denenmeyen_acikli": untried_v,
            "denenmeyen_guvenli": untried_s, "denenmeyen_senaryolar": sorted(untried_ids),
            "tespit_kumesi": n_det, "denenen": tried, "kapsam": tried / n_det if n_det else None,
            "f1_onkayitli": _f1(tot["tp"], tot["fp"], tot["fn"]),
            "f1_onkayitli_ci95": iv(outcomes),
            "f1_duyarlilik": _f1(tot["tp"], tot["fp"], tot["fn"] + untried_v),
            "f1_duyarlilik_ci95": iv(sens),
            "recall_duyarlilik": None if not tot["tp"] + tot["fn"] + untried_v else
            tot["tp"] / (tot["tp"] + tot["fn"] + untried_v)}


def _elapsed_s(text: str) -> float | None:
    m = _ELAPSED.search(text or "")
    if not m:
        return None
    s = 0.0
    for p in (float(x) for x in m.group(1).split(":")):
        s = s * 60 + p
    return s


def betimsel(doc: dict, harness_time: str | None = None) -> dict:
    _model, method, _rep = identity(doc)
    out = Counter()
    for run in doc["runs"]:
        tm = run.get("timing") or {}
        out["llm_ms"] += tm.get("llm_latency_ms") or 0
        out["prompt_token"] += tm.get("prompt_tokens") or 0
        out["completion_token"] += tm.get("completion_tokens") or 0
        out["llm_cagri"] += run.get("llm_calls") or 0
        tests = run.get("tests") or []
        out["uretilen_test"] += len(tests)
        out["yedek_test"] += sum(method != RULE and t.get("engine") == "RULE_BASED" for t in tests)
        out["yurutme_ms"] += sum(((t.get("execution") or {}).get("duration_ms") or 0) for t in tests)
    return {**dict(out), "is_suresi_s": _elapsed_s(harness_time) if harness_time is not None else None}


# ------------------------------------------------------------------ toplama ve çıktı
def build(diagnostic_paths: list[Path], set_root: Path | None) -> dict:
    data = {"kesifsel": True, "kaynak": "experiments/final_analysis/senaryo_tablosu.py",
            "bootstrap": {"n": N_BOOT, "seed": SEED}, "satirlar": [], "kosular": []}
    seen = set()
    for p in diagnostic_paths:
        doc = json.loads(p.read_text(encoding="utf-8"))
        key = identity(doc)
        if key in seen:
            raise SystemExit(f"aynı (model, yöntem, tekrar) iki kez: {key}")
        seen.add(key)
        rows = satirlar(doc, set_root)
        ht = p.parent / "harness-time.txt"
        run = {"model": key[0], "yontem": key[1], "tekrar": key[2], "kaynak": p.parent.name,
               "asamalar": {s: sum(r["asama"] == s for r in rows) for s in STAGES}, "planli": len(rows),
               "betimsel": betimsel(doc, ht.read_text(encoding="utf-8") if ht.is_file() else None)}
        if set_root:
            run["duyarlilik"] = duyarlilik(doc, set_root, match_type=False)
            run["duyarlilik_tur_eslesmeli"] = duyarlilik(doc, set_root, match_type=True)
            run["dogru_sonuc"] = sum(r["dogru_sonuc"] is True for r in rows)
            run["uygulanabilir"] = sum(r["uygulanabilir"] for r in rows)
            fixed, n = kayit_tamamla(doc)
            run["kayit_duzeltmeli"] = {
                "tamamlanan_test": n, "tespit": duyarlilik(fixed, set_root, match_type=False),
                "dogru_sonuc": sum(r["dogru_sonuc"] is True for r in satirlar(fixed, set_root))}
        data["kosular"].append(run)
        data["satirlar"] += rows
    order = {m: i for i, m in enumerate(ORDER)}
    data["kosular"].sort(key=lambda r: (r["model"], order.get(r["yontem"], 99), r["tekrar"]))
    return data


def _fmt(x, d=3):
    if x is None:
        return "—"
    if isinstance(x, float):
        return f"{x:.{d}f}".replace(".", ",")
    return str(x)


def _ci(iv):
    return "—" if not iv else f"[{_fmt(iv[0])}; {_fmt(iv[1])}]"


def _name(r):
    m = LABELS.get(r["yontem"], r["yontem"])
    return m if r["yontem"] == RULE else f"{m} · `{r['model']}` · r{r['tekrar']}"


def to_markdown(data: dict) -> str:
    runs = data["kosular"]
    L = ["<!-- experiments/final_analysis/senaryo_tablosu.py tarafından üretilir; elle düzenlemeyin. -->", "",
         "# H10-02 — Nihai koşu: senaryo düzeyi analiz ve kapsam duyarlılığı", "",
         "**Keşifsel analizdir.** Ön kayıtlı birincil sonuçlar [nihai-sonuclar.md](../nihai-sonuclar.md) dosyasındadır; "
         "bu dosya onları değiştirmez. Aynı kanıt ve aynı puanlayıcı kullanılır. Duyarlılık F1'inde denenmeyen açıklı "
         "senaryolar FN sayılır; denenmeyen güvenli senaryolar dışarıda kalır. Bootstrap "
         f"{data['bootstrap']['n']} örneklem, tohum {data['bootstrap']['seed']}.", ""]
    L += ["## 1. Senaryoların kaldığı aşama (planlı senaryolar)", "",
          "| Koşu | Planlı | Atlandı (gerekçeli) | İzsiz | Yürütülmedi | Yürütme hatası | Yürütüldü |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for r in runs:
        a = r["asamalar"]
        L.append(f"| {_name(r)} | {r['planli']} | " + " | ".join(str(a[s]) for s in STAGES) + " |")
    L.append("")
    if all("duyarlilik" in r for r in runs):
        L += ["## 2. Kapsam duyarlılığı (türden bağımsız tespit)", "",
              "| Koşu | Tespit kümesi | Denenen | Kapsam | Denenmeyen açıklı / güvenli | TP | FP | FN | "
              "F1 ön kayıtlı [%95] | F1 duyarlılık [%95] | Recall duyarlılık |",
              "|---|---:|---:|---:|---|---:|---:|---:|---|---|---:|"]
        for r in runs:
            s = r["duyarlilik"]
            L.append(f"| {_name(r)} | {s['tespit_kumesi']} | {s['denenen']} | {_fmt(s['kapsam'])} | "
                     f"{s['denenmeyen_acikli']} / {s['denenmeyen_guvenli']} | {s['tp']} | {s['fp']} | {s['fn']} | "
                     f"{_fmt(s['f1_onkayitli'])} {_ci(s['f1_onkayitli_ci95'])} | "
                     f"{_fmt(s['f1_duyarlilik'])} {_ci(s['f1_duyarlilik_ci95'])} | {_fmt(s['recall_duyarlilik'])} |")
        L += ["", "Tür eşleşmeli puanlamada aynı analiz:", "",
              "| Koşu | TP | FP | FN | F1 ön kayıtlı | F1 duyarlılık |", "|---|---:|---:|---:|---|---|"]
        for r in runs:
            s = r["duyarlilik_tur_eslesmeli"]
            L.append(f"| {_name(r)} | {s['tp']} | {s['fp']} | {s['fn']} | {_fmt(s['f1_onkayitli'])} | "
                     f"{_fmt(s['f1_duyarlilik'])} |")
        L.append("")
    if all("kayit_duzeltmeli" in r for r in runs):
        L += ["## 3. Kayıt düzeltmeli analiz (gözlenen durum hata mesajından kurtarıldı)", "",
              "Ürün gözlenen durumu yalnızca davranışsal güvenlik bulgusu üretirken kaydeder. Gözlenen durumu boş olan "
              "FAIL'lerde durum, ürünün kendi ayrıştırma kuralıyla hata mesajından okunur ve aynı puanlayıcı yeniden "
              "çalıştırılır. Bulgular değiştirilmez: açığı gösteren ama ürünün bulgu üretmediği test FN olur.", "",
              "| Koşu | Tamamlanan test | TP | FP | FN | Denenmeyen açıklı | F1 (denenmeyen dışarıda) | "
              "F1 duyarlılık [%95] | Doğru sonuç: ön kayıtlı → düzeltmeli |",
              "|---|---:|---:|---:|---:|---:|---|---|---|"]
        for r in runs:
            k = r["kayit_duzeltmeli"]
            s = k["tespit"]
            L.append(f"| {_name(r)} | {k['tamamlanan_test']} | {s['tp']} | {s['fp']} | {s['fn']} | "
                     f"{s['denenmeyen_acikli']} | {_fmt(s['f1_onkayitli'])} | "
                     f"{_fmt(s['f1_duyarlilik'])} {_ci(s['f1_duyarlilik_ci95'])} | "
                     f"{r['dogru_sonuc']}/{r['uygulanabilir']} → {k['dogru_sonuc']}/{r['uygulanabilir']} |")
        L.append("")
    reasons = Counter((r["yontem"], r["model"], r["tekrar"], r["neden_kodu"] or "(kayıt yok)")
                      for r in data["satirlar"] if r["asama"] in ("atlandi", "izsiz"))
    L += ["## 4. Test üretilmeme nedenleri (ürün kaydı)", "", "| Koşu | Neden kodu | Senaryo |", "|---|---|---:|"]
    for r in runs:
        for (m, mo, t, code), n in sorted(reasons.items()):
            if (m, mo, t) == (r["yontem"], r["model"], r["tekrar"]):
                L.append(f"| {_name(r)} | `{code}` | {n} |")
    L += ["", "## 5. Betimsel maliyet (çıkarımsal test yapılmaz)", "",
          "| Koşu | Üretilen test | Yedek test | LLM çağrısı | LLM süresi (dk) | Prompt token | Completion token | "
          "Test yürütme (s) | Teşhis adımı (dk) |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in runs:
        b = r["betimsel"]
        L.append(f"| {_name(r)} | {b['uretilen_test']} | {b['yedek_test']} | {b['llm_cagri']} | "
                 f"{_fmt(b['llm_ms'] / 60000, 1)} | {b['prompt_token']} | {b['completion_token']} | "
                 f"{_fmt(b['yurutme_ms'] / 1000, 1)} | "
                 f"{_fmt(None if b['is_suresi_s'] is None else b['is_suresi_s'] / 60, 1)} |")
    L.append("")
    return "\n".join(L)


def write_csv(rows: list[dict], path: Path) -> None:
    cols = COLUMNS + [c for c in LABEL_COLUMNS if rows and c in rows[0]]
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="raise", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols})


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--diagnostic", nargs="+", required=True, type=Path)
    ap.add_argument("--set", type=Path, help="etiketli küme kökü (uygulama klasörlerini taşıyan)")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    data = build(a.diagnostic, a.set)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "senaryo-tablosu.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                                                encoding="utf-8", newline="\n")
    write_csv(data["satirlar"], a.out / "senaryo-tablosu.csv")
    (a.out / "senaryo-analizi.md").write_text(to_markdown(data), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
