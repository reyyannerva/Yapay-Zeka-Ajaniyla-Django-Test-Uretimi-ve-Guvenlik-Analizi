"""Yapay zekâ destekli doğrulama kaydı (insan onayı DEĞİLDİR).

Her senaryo için otomatik kanıtı (kanitlar/) ve ajanın gereksinim ↔ etiket ↔ davranış incelemesini tek bir
kayıtta toplar. Kılavuz §3.8 ve §9'daki muhafız onayının yerine geçmez; muhur_oncesi.py bu dosyayı onay saymaz.
Kullanım:  _venv/Scripts/python.exe qa/yz_dogrulama.py
Çıktı:     kaynak/gizli/inceleme/yz-dogrulama.csv
"""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
GIZLI = KOK / "kaynak" / "gizli"

# Ajanın inceleme sırasında kaydettiği, insan kararına bırakılan notlar (hata değil).
NOTLAR = {
    "MSR-01-ANONYMOUS": "Sızan veri düşük hassasiyetli; kural (MSR-01, G1) açıkça çiğneniyor, API2 tanımına uyuyor.",
    "MSR-05-OWNER": "Salt okunur alan için 'yok say, 200' davranışı gereksinimde açıkça yazılı; durum alanının değişmediği veritabanından doğrulandı.",
    "MSR-09-USER": "API1 de savunulabilir; kılavuzdaki BFLA tanımına (yönetici denetimi yok) göre birincil tür API5.",
    "MSR-09-OWNER": "Kod reddi 'kendi beyanı' denetimiyle yapıyor; bu senaryoda kusur ortaya çıkmıyor (vulnerable=false doğru).",
    "MSR-11-OWNER": "İş durumu kuralı (409); gövdeye bağlı 400 olmadığı için kind=erisim.",
    "ETK-08-ANONYMOUS": "ETK-09-USER ile aynı kök neden (tek izin sınıfı); türler ve kurallar farklı.",
    "ETK-09-USER": "ETK-08-ANONYMOUS ile aynı kök neden; türler ve kurallar farklı.",
}


def main():
    zaman = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    satirlar = []
    for gt_yolu in sorted(GIZLI.glob("uygulama_*/ground_truth.json")):
        uyg = gt_yolu.parent.name
        kanit = json.loads((GIZLI / "kanitlar" / f"{uyg}.json").read_text(encoding="utf-8"))
        for s in json.loads(gt_yolu.read_text(encoding="utf-8"))["senaryolar"]:
            rs = [r for r in kanit["sonuclar"] if r["scenario_id"] == s["scenario_id"]]
            tutarli = bool(rs) and all(r["beklenti_karsilandi"] and r["etki_dogrulandi"] for r in rs) \
                and len({r["status"] for r in rs}) == 1
            satirlar.append({
                "senaryo_id": s["scenario_id"],
                "yz_sonucu": "TUTARLI" if tutarli else "TUTARSIZ",
                "gozlenen": "/".join(sorted({str(r["status"]) for r in rs})),
                "istek_sayisi": len(rs),
                "dayanak": "gereksinim metni + onaylı kusur listesi + gerçek HTTP ve test istemcisi yanıtı + "
                           "veritabanı farkı (kanitlar/" + uyg + ".json)",
                "insan_karari_gereken_not": NOTLAR.get(s["scenario_id"], ""),
                "dogrulayan": "Yapay zekâ ajanı (Claude) — İNSAN ONAYI DEĞİLDİR",
                "zaman": zaman,
            })
    hedef = GIZLI / "inceleme" / "yz-dogrulama.csv"
    with open(hedef, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]), delimiter=";")
        w.writeheader()
        w.writerows(satirlar)
    tutarsiz = [r["senaryo_id"] for r in satirlar if r["yz_sonucu"] != "TUTARLI"]
    print(f"{len(satirlar)} senaryo; tutarlı {len(satirlar) - len(tutarsiz)}, tutarsız {len(tutarsiz)} {tutarsiz}")


if __name__ == "__main__":
    main()
