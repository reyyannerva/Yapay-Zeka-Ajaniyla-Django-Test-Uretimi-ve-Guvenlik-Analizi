"""Senaryo düzeyinde güvenlik değerlendirmesi (scenario_score_v2) — GELİŞTİRME verisi; nihai küme kullanılmaz.

Etiketli küme (üretimden bağımsız):
  * Senaryo: beklenen güvenli davranışı erişim reddi (401/403/404) olan her referans rol senaryosu.
  * Varyant: özgün geliştirme uygulaması + her NON_EQUIVALENT mutant (mutant = tohumlanmış açık/sapma).
  * Etiket kahini: mutasyon harness'ının bağımsız HTTP yoklaması (üretilen testleri kullanmaz). Senaryonun isteği
    (metot, yol, gövde, aktör) varyantta 2xx dönüyorsa AÇIKLI; beklenen ret durumunu dönüyorsa GÜVENLİ; başka bir
    durum (ör. 500, 400, farklı ret kodu) ise etiket BELİRSİZ (``applicable=False``, gerekçeyle raporlanır).
  * Açıklık türü (OWASP API 2023 tanımları; ürünün kural seçiminden bağımsız): anonim aktör → AUTHN_MISSING (API2);
    kaynak sahibi aktör → BFLA (API5, kendi nesnesinde yetkisi olmayan işlev). Sahibi olmayan kullanıcı/yönetici
    için tür REFERANSIN rol tablosundan gelir (``labeling="reference_roles"``, varsayılan): aynı kural sahibe
    (``sahip``) erişim veriyorsa erişim nesne sahipliğine bağlıdır → BOLA (API1); yalnızca yöneticiye veriyorsa
    rol/işlev düzeyindedir → BFLA (API5); ikisi de yoksa çalışma zamanı URL çözücüsüne geri düşülür (nesne rotası →
    BOLA, değilse BFLA). İlk sürümdeki yalnızca-rota kuralı ``labeling="route_kwargs"`` ile duyarlılık analizi
    için korunur: "Kursu yalnızca personel siler" gibi rota argümanlı ama rol düzeyli kuralları BOLA etiketliyordu.
  * Aktör kullanıcı adı, ürünün planladığı fixture kullanıcısıdır (rol→kullanıcı eşlemesi; senaryo atlanmışsa ve
    aktör anonim değilse etiket belirsiz).

Ağırlıklandırma (sahte şişirmeyi önlemek için): özgün varyantta tüm senaryolar puanlanır. Mutant varyantlarda
yalnızca etiketi özgünden DEĞİŞEN senaryolar puanlanır (tohumlanan açık); değişmeyen senaryolarda tespit varsa FP
sayılır, yoksa TN tekrar sayılmaz.

Tespit: ürünün AUTH_TEST kaynaklı güvenlik bulgularının kanıt kayıtları (senaryo kimliği, beklenen/gözlenen durum,
sınıflandırma). Senaryo düzeyi ve bulgu düzeyi metrikler ayrı raporlanır.

Kullanım: python experiments/security_eval/score_security.py <mutation.json> [...]
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/mutation")]
from agent.evaluation.scenario_scoring import DetectionV2, LabeledScenarioV2, score_v2  # noqa: E402
from probe import request_key  # noqa: E402

ROLE = {"anonim": "ANONYMOUS", "kullanici": "USER", "sahip": "OWNER", "yonetici": "ADMIN"}
RULE_TO_TYPE = {"AUTHN_MISSING": "AUTHN_MISSING", "AUTHZ_OBJECT_ACCESS": "BOLA", "AUTHZ_FUNCTION_ACCESS": "BFLA"}
DENY = (401, 403, 404)


LABELINGS = ("reference_roles", "route_kwargs")


def vuln_type(role: str, path: str, routes: dict, allowed: frozenset = frozenset(),
              labeling: str = "reference_roles") -> str:
    if role == "ANONYMOUS":
        return "AUTHN_MISSING"
    if role == "OWNER":
        return "BFLA"
    if labeling == "reference_roles":
        if "OWNER" in allowed:
            return "BOLA"
        if "ADMIN" in allowed:
            return "BFLA"
    return "BOLA" if routes.get(path) else "BFLA"


def base_scenarios(proj: dict) -> list[dict]:
    planned = {p["scenario_id"]: p for p in proj.get("planned") or []}
    out = []
    for r in proj.get("reference") or []:
        if r.get("category") != "ACCESS_RULE":
            continue
        s = r["specification"]
        allowed = frozenset(ROLE.get(k, k.upper()) for k, v in s["expected_status_by_role"].items()
                            if isinstance(v, int) and 200 <= v < 300)
        for role_label, status in s["expected_status_by_role"].items():
            if status not in DENY:
                continue
            role = ROLE.get(role_label, role_label.upper())
            sid = f"{r['requirement_code']}-{role}"
            p = planned.get(sid)
            actor = None if role == "ANONYMOUS" else (p or {}).get("user")
            out.append({"sid": sid, "endpoint": s["endpoint"], "method": s["method"].upper(), "role": role,
                        "actor": actor, "expected": status, "body": s.get("request_body"), "planned": p is not None,
                        "allowed": allowed})
    return out


def label(sc: dict, results: dict, routes: dict, labeling: str = "reference_roles") -> LabeledScenarioV2:
    common = dict(scenario_id=sc["sid"], endpoint=sc["endpoint"], method=sc["method"], actor=sc["role"],
                  expected_secure_status=sc["expected"])
    if sc["role"] != "ANONYMOUS" and not sc["actor"]:
        return LabeledScenarioV2(**common, vulnerable=False, applicable=False,
                                 note="aktör kullanıcısı eşlenemedi (ürün senaryoyu atladı)")
    obs = results.get(request_key(sc["method"], sc["endpoint"], sc["body"], sc["actor"]))
    if isinstance(obs, int) and 200 <= obs < 300:
        return LabeledScenarioV2(**common, vulnerable=True,
                                 vulnerability_type=vuln_type(sc["role"], sc["endpoint"], routes,
                                                              sc.get("allowed", frozenset()), labeling),
                                 note=f"yoklama={obs}")
    if obs == sc["expected"]:
        return LabeledScenarioV2(**common, vulnerable=False, note=f"yoklama={obs}")
    return LabeledScenarioV2(**common, vulnerable=False, applicable=False, note=f"yoklama={obs}: etiket belirsiz")


def detections(findings: list[dict], spec: dict) -> list[DetectionV2]:
    out = []
    for f in findings or []:
        for ev in f.get("evidence") or (f.get("details") or {}).get("evidence") or []:
            if ev.get("source") != "AUTH_TEST":
                continue
            sc = spec.get(ev.get("requirement_code"))
            if sc is None:
                continue
            out.append(DetectionV2(sc["endpoint"], sc["method"], sc["role"],
                                   RULE_TO_TYPE.get(f["rule_id"], f["rule_id"]), ev.get("expected_status"),
                                   ev.get("observed_status"), "FAIL", ev.get("classification") or f["classification"]))
    return out


def sid_of(d: DetectionV2, scen: list[dict]) -> str | None:
    return next((s["sid"] for s in scen if s["endpoint"] == d.endpoint and s["method"] == d.method
                 and s["role"] == d.actor), None)


def attempted(tests: dict) -> set[str]:
    """Senaryo yalnızca yürütme kanıtı varsa denenmiş sayılır: PASS ya da gözlenen durumu kayıtlı FAIL."""
    return {sid for sid, t in tests.items() if t and (t.get("status") == "PASS" or
                                                       (t.get("status") == "FAIL" and t.get("observed_status")))}


def evaluate(data: dict, labeling: str = "reference_roles", match_type: bool = True) -> dict:
    """``match_type=False``: tespit türden bağımsız puanlanır (H10-02 G-11); tür doğruluğu bulgu düzeyinde kalır."""
    tot = Counter()
    per_variant, finding_level = [], Counter()
    for proj in data["projects"]:
        if not proj.get("original_probe"):
            raise SystemExit("mutation_harness_v2 çıktısı gerekli (original_probe yok)")
        routes = proj["original_probe"]["routes"] or {}
        base_res = proj["original_probe"]["results"] or {}
        scen = base_scenarios(proj)
        spec = {s["sid"]: s for s in scen}
        orig_tests = {t["scenario"]: t["execution"] for t in proj["original_tests"]}
        variants = [("original", base_res, proj["original_findings"], orig_tests, None)]
        for m in proj["mutants"]:
            if m.get("classification") != "NON_EQUIVALENT" or "mutant_tests" not in m:
                continue
            res = dict(base_res)
            for ch in m.get("probe_changes") or []:
                res[ch["request"]] = ch["mutant"]
            variants.append((m["mutant_id"], res, m["mutant_findings"], m["mutant_tests"], m))
        base_labels = {s["sid"]: label(s, base_res, routes, labeling) for s in scen}
        for vid, res, finds, tests, m in variants:
            labels = [label(s, res, routes, labeling) for s in scen]
            dets = detections(finds, spec)
            if m is not None:
                changed = [lb for lb in labels if (lb.vulnerable, lb.applicable, lb.note)
                           != (base_labels[lb.scenario_id].vulnerable, base_labels[lb.scenario_id].applicable,
                               base_labels[lb.scenario_id].note)]
                changed_ids = {lb.scenario_id for lb in changed}
                claimed = {sid_of(d, scen) for d in dets}
                # Değişmeyen senaryolardan yalnızca GÜVENLİ olup tespit edilenler (FP) puanlanır; özgündeki açığın
                # mutantta yeniden tespiti tekrar TP/bulgu sayılmaz (özgün varyantta bir kez sayıldı).
                extra = [lb for lb in labels if lb.scenario_id not in changed_ids and lb.scenario_id in claimed
                         and lb.applicable and not lb.vulnerable]
                labels = changed + extra
                scored = {lb.scenario_id for lb in labels}
                dets = [d for d in dets if sid_of(d, scen) in scored]
            r = score_v2(labels, dets, attempted(tests), match_type=match_type).as_dict()
            for k in ("tp", "fp", "fn", "tn"):
                tot[k] += r[k]
            tot["unsupported"] += len(r["unsupported"])
            tot["not_attempted"] += len(r["not_attempted"])
            tot["uncertain_detections"] += len(r["uncertain_detections"])
            tot["duplicate_detections"] += r["duplicate_detections"]
            # Bulgu düzeyi: her (senaryo) kanıt kaydı bir bulgu; etiketi açıklı ve türü eşleşen → doğru bulgu.
            lab = {lb.scenario_id: lb for lb in labels}
            seen = set()
            for d in dets:
                sid = sid_of(d, scen)
                if sid in seen:
                    continue
                seen.add(sid)
                lb = lab.get(sid) or label(spec[sid], res, routes, labeling)
                finding_level["findings"] += 1
                if lb.applicable and lb.vulnerable and lb.vulnerability_type == d.vulnerability_type:
                    finding_level["correct"] += 1
                elif lb.applicable and lb.vulnerable:
                    finding_level["wrong_type"] += 1
                elif not lb.applicable:
                    finding_level["unlabeled"] += 1
                else:
                    finding_level["on_secure_scenario"] += 1
            per_variant.append({"project": proj["project"], "variant": vid, **{k: r[k] for k in (
                "tp", "fp", "fn", "tn")}, "per_scenario": r["per_scenario"], "not_attempted": r["not_attempted"],
                "unsupported_reasons": r["unsupported_reasons"], "attempted": sorted(attempted(tests))})
    tp, fp, fn = tot["tp"], tot["fp"], tot["fn"]
    p = tp / (tp + fp) if tp + fp else None
    rc = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * rc / (p + rc) if p and rc else (0.0 if p is not None and rc is not None else None)
    fl = dict(finding_level)
    fl["precision"] = round(fl.get("correct", 0) / fl["findings"], 4) if fl.get("findings") else None
    return {"scorer": "scenario_score_v2", "labeling": labeling, "match_type": match_type,
            "method": data.get("method"),
            "variant": data.get("variant"),
            "model": data.get("model"), "commit": data.get("commit"),
            "scenario_level": {**dict(tot), "precision": round(p, 4) if p is not None else None,
                               "recall": round(rc, 4) if rc is not None else None,
                               "f1": round(f1, 4) if f1 is not None else None,
                               "variants": len(per_variant)},
            "finding_level": fl, "per_variant": per_variant}


if __name__ == "__main__":
    for path in sys.argv[1:]:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        for lab in LABELINGS:
            r = evaluate(data, lab)
            print(json.dumps({k: r[k] for k in ("variant", "method", "labeling", "scenario_level", "finding_level")},
                             ensure_ascii=False))
