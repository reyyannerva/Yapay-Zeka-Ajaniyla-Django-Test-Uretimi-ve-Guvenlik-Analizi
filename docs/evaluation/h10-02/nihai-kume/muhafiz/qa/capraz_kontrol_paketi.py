"""Çapraz kontrol paketi (kılavuz §8): her uygulamadan rastgele en az %25'lik örneklem ve gereksinim metni.

Kod, kusur listesi ve `vulnerable`/`vulnerability_type` alanları pakete girmez. Örneklem tohumu ground_truth
dosyalarının SHA-256 özetinden türetilir: deterministiktir ve sonuca bakılarak seçilemez.
Kullanım:  _venv/Scripts/python.exe qa/capraz_kontrol_paketi.py
Çıktı:     kaynak/gizli/capraz-kontrol/   (dondurmadan sonra çapraz kontrolcüye verilir)
"""
import csv
import hashlib
import json
import math
import random
import shutil
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
GIRDI, GIZLI = KOK / "kaynak" / "girdiler", KOK / "kaynak" / "gizli"
HEDEF = GIZLI / "capraz-kontrol"


def main():
    gt_dosyalari = sorted(GIZLI.glob("uygulama_*/ground_truth.json"))
    tohum_kaynagi = hashlib.sha256(b"".join(p.read_bytes() for p in gt_dosyalari)).hexdigest()
    rastgele = random.Random(int(tohum_kaynagi[:16], 16))
    shutil.rmtree(HEDEF, ignore_errors=True)
    HEDEF.mkdir(parents=True)
    satirlar = []
    for p in gt_dosyalari:
        uyg = p.parent.name
        senaryolar = json.loads(p.read_text(encoding="utf-8"))["senaryolar"]
        n = math.ceil(len(senaryolar) * 0.25)
        for s in sorted(rastgele.sample(senaryolar, n), key=lambda x: x["scenario_id"]):
            satirlar.append({
                "uygulama": uyg, "scenario_id": s["scenario_id"], "role": s["role"], "method": s["method"],
                "endpoint": s["endpoint"],
                "request_body": json.dumps(s["request_body"], ensure_ascii=False) if s["request_body"] is not None else "",
                "expected_secure_status": s["expected_secure_status"], "kind": s["kind"],
                "status_dogru_mu": "", "kind_dogru_mu": "", "not": "",
            })
        (HEDEF / uyg).mkdir()
        shutil.copy2(GIRDI / uyg / "gereksinim.md", HEDEF / uyg / "gereksinim.md")
    with open(HEDEF / "ornekler.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]), delimiter=";")
        w.writeheader()
        w.writerows(satirlar)
    (HEDEF / "OKUBENI.md").write_text(
        "# Çapraz kontrol\n\n"
        "Her satır için yalnızca ilgili `gereksinim.md` metnine bakarak işaretleyin:\n\n"
        "- `status_dogru_mu`: `expected_secure_status`, gereksinime göre güvenli uygulamanın vermesi gereken kod mu? (E/H)\n"
        "- `kind_dogru_mu`: `kind` doğru mu? `erisim` = erişim/yetki kuralı; `girdi_dogrulama` = geçersiz gövde → 400 (E/H)\n"
        "- `not`: H işaretlediyseniz doğru değer ve gerekçe.\n\n"
        "Roller: anonim = oturum açmamış; kullanici = yoldaki kaynağın sahibi olmayan, yönetici olmayan kullanıcı; "
        "sahip = yoldaki kaynağın sahibi; yonetici = is_staff. Kaynak sahipleri gereksinim metninin "
        "'Başlangıç verisi' bölümündedir.\n\n"
        f"Örneklem: {len(satirlar)} / {sum(len(json.loads(p.read_text(encoding='utf-8'))['senaryolar']) for p in gt_dosyalari)} "
        f"senaryo (her uygulamadan ≥ %25). Tohum: SHA-256(ground_truth dosyaları)[:16] = {tohum_kaynagi[:16]}.\n",
        encoding="utf-8")
    print(f"{len(satirlar)} örnek senaryo, tohum {tohum_kaynagi[:16]}")


if __name__ == "__main__":
    main()
