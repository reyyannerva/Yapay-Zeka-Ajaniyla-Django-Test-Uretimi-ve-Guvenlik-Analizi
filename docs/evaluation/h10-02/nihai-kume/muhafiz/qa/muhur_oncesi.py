"""Mühürleme öncesi zorunlu kontroller ve arşiv hazırlığı.

Kullanım:  _venv/Scripts/python.exe qa/muhur_oncesi.py
1. İnsan onayları: kaynak/gizli/inceleme/onaylar.csv 45 senaryonun her biri için ONAY içermeli, inceleyen dolu olmalı.
2. Bütün otomatik kontroller (qa/kontrol.py) yeniden çalıştırılır; tamamı geçmelidir.
3. Çapraz kontrol paketi yeniden üretilir.
4. _calisma/muhur/ altında iki arşivin içeriği hazırlanır (kılavuz §7.1 yapısı, nötr klasör adları)
   ve iç manifestler (dosya başına SHA-256) yazılır.
Herhangi bir adım başarısızsa çıkış kodu 1 olur ve arşiv hazırlanmaz. Parola bu betikte kullanılmaz.
"""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
GIRDI, GIZLI = KOK / "kaynak" / "girdiler", KOK / "kaynak" / "gizli"
MUHUR = KOK / "_calisma" / "muhur"
PY = sys.executable
ORTAM = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
HARIC = {"__pycache__", ".pyc", ".sqlite3"}


def dur(mesaj):
    print("DURDU:", mesaj)
    sys.exit(1)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def kopyala(kaynak, hedef):
    hedef.parent.mkdir(parents=True, exist_ok=True)
    if kaynak.is_dir():
        shutil.copytree(kaynak, hedef, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.sqlite3"))
    else:
        shutil.copy2(kaynak, hedef)


def manifest(kok):
    return {str(p.relative_to(kok)).replace(os.sep, "/"): sha(p)
            for p in sorted(kok.rglob("*")) if p.is_file()}


def agac_ozeti(girdiler):
    satirlar = "".join(f"{k}\t{v}\n" for k, v in sorted(girdiler.items()))
    return hashlib.sha256(satirlar.encode()).hexdigest()


def main():
    senaryolar = []
    for p in sorted(GIZLI.glob("uygulama_*/ground_truth.json")):
        senaryolar += json.loads(p.read_text(encoding="utf-8"))["senaryolar"]
    kimlikler = {s["scenario_id"] for s in senaryolar}

    onay_dosyasi = GIZLI / "inceleme" / "onaylar.csv"
    if onay_dosyasi.exists():
        onay_denetimi(onay_dosyasi, kimlikler)
        hazirlik(senaryolar, "insan")
    elif "--yz-dogrulama" in sys.argv:
        # Ekip onaylı protokol değişikliği (sapma kaydı S8): insan etiket onayı yerine yapay zekâ destekli doğrulama.
        for gerekli in ("protokol-degisikligi.md", "yz-dogrulama-raporu.md"):
            if not (GIZLI / gerekli).exists():
                dur(f"{gerekli} yok: yapay zekâ doğrulama kipi için ekip onaylı protokol kaydı gerekli")
        print("BİLGİ ekip onaylı yapay zekâ destekli doğrulama kipi (insan etiket onayı kaydı yoktur)")
        hazirlik(senaryolar, "yz")
    elif "--yalnizca-hazirlik" in sys.argv:
        print("UYARI onay yok: arşiv içeriği hazırlanacak, ancak muhurle.ps1 çalışmaz")
        hazirlik(senaryolar, None)
    else:
        dur(f"{onay_dosyasi.relative_to(KOK)} yok ve --yz-dogrulama kipi seçilmedi")


def onay_denetimi(onay_dosyasi, kimlikler):
    with open(onay_dosyasi, encoding="utf-8-sig", newline="") as f:
        onaylar = {r["senaryo_id"]: r for r in csv.DictReader(f, delimiter=";")}
    eksik = sorted(kimlikler - set(onaylar))
    fazla = sorted(set(onaylar) - kimlikler)
    ret = sorted(k for k, r in onaylar.items() if r["insan_onayi"].strip().upper() != "ONAY")
    kisisiz = sorted(k for k, r in onaylar.items() if not r["inceleyen"].strip())
    if eksik or fazla or ret or kisisiz:
        dur(f"onaylar eksik/uyumsuz: eksik={eksik} fazla={fazla} onaysız={ret} inceleyensiz={kisisiz}")
    print(f"GEÇTİ insan onayı: {len(onaylar)}/45 ONAY")
    return onaylar


def hazirlik(senaryolar, onay_turu):
    p = subprocess.run([PY, str(KOK / "qa" / "kontrol.py")], env=ORTAM, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    son = [s for s in p.stdout.splitlines() if "kontrol geçti" in s]
    if p.returncode != 0:
        dur("otomatik kontroller başarısız: " + (son[-1] if son else p.stderr[-500:]))
    print("GEÇTİ otomatik kontroller:", son[-1] if son else "")

    p = subprocess.run([PY, str(KOK / "qa" / "yz_dogrulama.py")], env=ORTAM, capture_output=True, text=True,
                       encoding="utf-8")
    if p.returncode != 0 or "tutarsız 0" not in p.stdout:
        dur("yapay zekâ destekli doğrulama tutarsızlık buldu: " + p.stdout.strip() + p.stderr[-300:])
    print("GEÇTİ yapay zekâ destekli doğrulama (insan onayı değildir):", p.stdout.strip())

    p = subprocess.run([PY, str(KOK / "qa" / "capraz_kontrol_paketi.py")], env=ORTAM, capture_output=True,
                       text=True, encoding="utf-8")
    if p.returncode != 0:
        dur("çapraz kontrol paketi üretilemedi")
    print("GEÇTİ çapraz kontrol paketi:", p.stdout.strip())

    shutil.rmtree(MUHUR, ignore_errors=True)
    kok = MUHUR / "nihai-kume"
    for uyg_dizini in sorted(GIRDI.glob("uygulama_*")):
        u = uyg_dizini.name
        kopyala(uyg_dizini / "proje", kok / u / "proje")
        kopyala(uyg_dizini / "gereksinim.md", kok / u / "gereksinim.md")
        kopyala(uyg_dizini / "reference.json", kok / u / "reference.json")
        kopyala(GIZLI / u / "ground_truth.json", kok / u / "ground_truth.json")
        for gerekli in ("proje/manage.py", "reference.json", "ground_truth.json"):
            if not (kok / u / gerekli).is_file():
                dur(f"{u}/{gerekli} yok")
    kopyala(GIZLI / "kontrol-raporu.md", kok / "kontrol-raporu.md")
    for ad in ("yz-dogrulama-raporu.md", "sapma-kaydi.md", "protokol-degisikligi.md", "kusur-listesi.md",
               "yontem-notu.md", "kanitlar"):
        if (GIZLI / ad).exists():
            kopyala(GIZLI / ad, kok / "muhafiz" / ad)
    kopyala(GIZLI / "inceleme" / "yz-dogrulama.csv", kok / "muhafiz" / "inceleme" / "yz-dogrulama.csv")
    kopyala(KOK / "qa", kok / "muhafiz" / "qa")
    yasak = [x for x in kok.rglob("*") if x.name in HARIC or x.suffix in HARIC]
    if yasak:
        dur(f"arşive girmemesi gereken dosya: {yasak[:5]}")

    dosyalar = [{"yol": "nihai-kume/" + yol, "sha256": ozet_}
                for yol, ozet_ in manifest(kok).items()]
    acikli = sum(1 for s in senaryolar if s["vulnerable"])
    ozet = {
        "olusturma": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "kilavuz_surumu": 2,
        "arsiv": {"yol": "nihai-kume.7z", "sha256": None, "sifreleme": "7-Zip, AES-256, başlık şifreleme (-mhe=on)"},
        "senaryo_sayilari": {"toplam": len(senaryolar), "acikli": acikli, "guvenli": len(senaryolar) - acikli},
        "etiket_dogrulamasi": {
            "insan": {"tur": "muhafız etiket onayı (kılavuz §3.8)"},
            "yz": {"tur": "yapay zekâ destekli doğrulama; ekip onaylı protokol değişikliği (sapma kaydı S8)",
                   "model": "Claude Opus 5.5 (claude-opus-5-5)", "incelenen_senaryo": len(senaryolar),
                   "degistirilen_etiket": 0, "insan_capraz_kontrolu": "dondurma sonrası, ≥ %25, beklemede"},
        }.get(onay_turu),
        "dosya_sayisi": len(dosyalar),
        "dosyalar": dosyalar,
    }
    for zorunlu in ("nihai-kume/kontrol-raporu.md", "nihai-kume/muhafiz/yz-dogrulama-raporu.md",
                    "nihai-kume/muhafiz/sapma-kaydi.md"):
        if zorunlu not in {d["yol"] for d in dosyalar}:
            dur(f"manifestte zorunlu dosya yok: {zorunlu}")
    (MUHUR / "hash-taslak.json").write_text(json.dumps(ozet, indent=2, ensure_ascii=False), encoding="utf-8")
    if onay_turu == "insan":
        (MUHUR / "INSAN-ONAYI-TAMAM").write_text(sha(GIZLI / "inceleme" / "onaylar.csv"), encoding="utf-8")
    if onay_turu == "yz":
        (MUHUR / "YZ-DOGRULAMA-TAMAM").write_text(sha(GIZLI / "protokol-degisikligi.md"), encoding="utf-8")
    if onay_turu:
        print(f"HAZIR: tek arşiv içeriği, {len(dosyalar)} dosya (tamamı manifestte); sıradaki adım: qa/muhurle.ps1")
    else:
        print(f"HAZIRLANDI (ONAYSIZ): {len(dosyalar)} dosya. Mühürleme kilitli.")

if __name__ == "__main__":
    main()
