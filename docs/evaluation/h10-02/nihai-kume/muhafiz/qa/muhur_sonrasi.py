"""Mühürleme sonrası arşiv bütünlüğü doğrulaması ve nihai hash manifesti.

muhurle.ps1 tarafından çağrılır. Parolayı görmez ve kullanmaz.
- Açılan arşivdeki dosya kümesi manifestle birebir aynı olmalı: manifest dışı dosya yok, eksik dosya yok.
- Her dosyanın SHA-256 değeri manifestle aynı olmalı.
- Başarılıysa arşivin SHA-256 değeri eklenir ve paylasim/nihai-kume-hash.json yazılır. Ardından açık metin
  hazırlık ve açma klasörleri silinir.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
MUHUR = KOK / "_calisma" / "muhur"
ARSIV = KOK / "muhur" / "nihai-kume.7z"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for parca in iter(lambda: f.read(1 << 20), b""):
            h.update(parca)
    return h.hexdigest()


def main():
    ozet = json.loads((MUHUR / "hash-taslak.json").read_text(encoding="utf-8"))
    beklenen = {d["yol"]: d["sha256"] for d in ozet["dosyalar"]}
    acilan = MUHUR / "acilan"
    bulunan = {str(p.relative_to(acilan)).replace("\\", "/"): p for p in acilan.rglob("*") if p.is_file()}
    eksik = sorted(set(beklenen) - set(bulunan))
    fazla = sorted(set(bulunan) - set(beklenen))
    degisen = sorted(y for y in set(beklenen) & set(bulunan) if sha(bulunan[y]) != beklenen[y])
    print(f"arşivdeki dosya: {len(bulunan)} | manifest: {len(beklenen)} | eksik: {len(eksik)} | "
          f"manifest dışı: {len(fazla)} | değişmiş: {len(degisen)}")
    if eksik or fazla or degisen:
        print("BÜTÜNLÜK DOĞRULAMASI BAŞARISIZ:", {"eksik": eksik[:10], "manifest_disi": fazla[:10], "degisen": degisen[:10]})
        sys.exit(1)
    ozet["arsiv"]["sha256"] = sha(ARSIV)
    ozet["arsiv"]["bayt"] = ARSIV.stat().st_size
    hedef = KOK / "paylasim" / "nihai-kume-hash.json"
    hedef.write_text(json.dumps(ozet, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.rmtree(MUHUR, ignore_errors=True)
    print(f"DOĞRULANDI. Arşiv SHA-256: {ozet['arsiv']['sha256']}")
    print(f"Hash manifesti: {hedef}")


if __name__ == "__main__":
    main()
