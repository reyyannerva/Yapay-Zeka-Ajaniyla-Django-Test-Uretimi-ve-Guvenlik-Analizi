"""Deneme koşusu kümesi: GELİŞTİRME uygulamalarından nihai kümeyle aynı biçimde (kılavuz §4–§7) bir küme üretir.

Amaç nihai iş akışının bütün zincirini (şifreli arşiv → çözme → mühür doğrulama → üretim → puanlama) bağımsız kümeye
dokunmadan sınamaktır. Sonuçlar geliştirme verisidir.

Etiketler (``ground_truth.json``) H9-06 bağımsız HTTP yoklama kahininden (experiments/lifecycle/oracle.json) türetilir:
* beklenen ret/400 iken gözlenen 2xx → açıklı (``erisim`` için tür referans rol tablosundan; ``girdi_dogrulama`` için
  tür yok);
* gözlenen = beklenen → güvenli;
* başka bir gözlem → ``applicable: false`` (gerekçe: kahin gözlemi).
Beklenen durumu 400 olan senaryolar ``girdi_dogrulama``, diğerleri ``erisim`` sayılır.

Kullanım: python experiments/final_eval/build_dryrun_set.py <çıktı_kökü> <mühür.json> [uygulama,...]

Uygulama listesi verilmezse beşi de kullanılır. Deneme koşusu varsayılanı destek, ekipman ve rota (40 senaryo):
nihai kümenin ölçeğine (45) en yakın alt küme; süre tahmini de bu ölçekte doğrulanır.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from kume import CANONICAL_ROLE, files_of  # noqa: E402

H703 = ROOT / "experiments/h7_03_surprise_inputs"
DEV = ROOT / "experiments/phase2_dev_corpus"
APPS = {
    "destek_api": (H703 / "fixtures/destek_api", H703 / "references/destek_api.json"),
    "ekipman_api": (H703 / "fixtures/ekipman_api", H703 / "references/ekipman_api.json"),
    "rota_api": (ROOT / "experiments/audit_llm_diag/fixtures/rota_api",
                 ROOT / "experiments/audit_llm_diag/references/rota_api.json"),
    "siparis_api": (DEV / "fixtures/siparis_api", DEV / "references/siparis_api.json"),
    "kurs_api": (DEV / "fixtures/kurs_api", DEV / "references/kurs_api.json"),
}
ORACLE = ROOT / "experiments/lifecycle/oracle.json"


def owasp(role: str, allowed: set[str]) -> str:
    """score_security.vuln_type (reference_roles) kuralı, OWASP API 2023 koduyla. Rol tablosu karar vermiyorsa
    (ne sahip ne yönetici 2xx) rota yedeği yerine API1 yazılır; yalnızca deneme kümesi içindir."""
    if role == "ANONYMOUS":
        return "API2:2023"
    if role == "OWNER" or ("OWNER" not in allowed and "ADMIN" in allowed):
        return "API5:2023"
    return "API1:2023"


def ground_truth(app: str, reference: list[dict], oracle: dict) -> dict:
    rows = []
    for r in reference:
        if r.get("category") != "ACCESS_RULE":
            continue
        spec = r["specification"]
        table = spec["expected_status_by_role"]
        allowed = {CANONICAL_ROLE[k] for k, v in table.items() if 200 <= v < 300}
        for role, expected in table.items():
            sid = f"{r['requirement_code']}-{CANONICAL_ROLE[role]}"
            obs = oracle[sid]["observed"]
            kind = "girdi_dogrulama" if expected == 400 else "erisim"
            vulnerable = isinstance(obs, int) and 200 <= obs < 300 and not 200 <= expected < 300
            applicable = vulnerable or obs == expected
            rows.append({"scenario_id": sid, "requirement_code": r["requirement_code"], "role": role,
                         "method": spec["method"].upper(), "endpoint": spec["endpoint"],
                         "request_body": spec.get("request_body"), "kind": kind, "expected_secure_status": expected,
                         "vulnerable": vulnerable,
                         "vulnerability_type": owasp(CANONICAL_ROLE[role], allowed)
                         if vulnerable and kind == "erisim" else None,
                         "applicable": applicable,
                         "gerekce": f"deneme kümesi: kahin gözlemi {obs}, beklenen {expected}"})
    return {"kume_surumu": 1, "uygulama": app, "senaryolar": rows}


def build(out: Path, selected: list[str] | None = None) -> dict:
    oracle = json.loads(ORACLE.read_text(encoding="utf-8"))
    if out.exists():
        shutil.rmtree(out)
    for app, (project, ref_path) in APPS.items():
        if selected and app not in selected:
            continue
        d = out / app
        shutil.copytree(project, d / "proje", ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.sqlite3"))
        reference = json.loads(ref_path.read_text(encoding="utf-8"))
        (d / "reference.json").write_text(json.dumps(reference, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        gt = ground_truth(app, reference, oracle[app]["scenarios"])
        (d / "ground_truth.json").write_text(json.dumps(gt, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "kontrol-raporu.md").write_text("# Deneme kümesi\n\nGeliştirme uygulamalarından üretildi; bağımsız değildir.\n",
                                           encoding="utf-8")
    return {"olusturma_tarihi": dt.date.today().isoformat(), "tur": "deneme_kosusu",
            "dosyalar": [{"yol": f"nihai-kume/{k}", "sha256": v} for k, v in files_of(out).items()]}


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        raise SystemExit(__doc__)
    selected = [a for a in argv[2].split(",") if a] if len(argv) == 3 else None
    if selected and set(selected) - set(APPS):
        raise SystemExit(f"bilinmeyen uygulama: {sorted(set(selected) - set(APPS))}")
    seal = build(Path(argv[0]), selected)
    Path(argv[1]).write_text(json.dumps(seal, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"deneme kümesi: {len(seal['dosyalar'])} dosya")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
