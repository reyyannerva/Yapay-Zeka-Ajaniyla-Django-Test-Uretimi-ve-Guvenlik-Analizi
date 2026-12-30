"""Fixture, migration, reference.json ve ground_truth.json dosyalarını kume_tanimi.py'den üretir.

Kullanım:  _venv/Scripts/python.exe qa/uret.py [--migrations]
Çıktı deterministiktir (sabit tuzlu parola özetleri, sıralı JSON).
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "qa"))
import kume_tanimi as T  # noqa: E402

GIRDI = KOK / "kaynak" / "girdiler"
GIZLI = KOK / "kaynak" / "gizli"
CALISMA = KOK / "_calisma"
ROL_SIRASI = ["anonim", "kullanici", "sahip", "yonetici"]


def json_yaz(yol, veri):
    yol.parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "w", encoding="utf-8", newline="\n") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)
        f.write("\n")


def parola_ozeti(kullanici_adi, uyg):
    from django.contrib.auth.hashers import make_password

    tuz = hashlib.sha256(f"{uyg}:{kullanici_adi}".encode()).hexdigest()[:24]
    return make_password(T.PAROLA, salt=tuz)


def fixture_uret(uyg, tanim):
    etiket = tanim["uygulama_etiketi"]
    hedef = GIRDI / uyg / "proje" / etiket / "fixtures"
    kullanicilar = []
    for pk, ad, isim, soyad, yonetici in tanim["kullanicilar"]:
        kullanicilar.append({
            "model": "auth.user", "pk": pk,
            "fields": {
                "password": parola_ozeti(ad, uyg), "last_login": None, "is_superuser": False,
                "username": ad, "first_name": isim, "last_name": soyad, "email": f"{ad}@ornek.test",
                "is_staff": yonetici, "is_active": True, "date_joined": "2026-09-01T09:00:00Z",
                "groups": [], "user_permissions": [],
            },
        })
    json_yaz(hedef / "kullanicilar.json", kullanicilar)
    kayitlar = [{"model": m, "pk": pk, "fields": alanlar} for m, pk, alanlar in tanim["kayitlar"]]
    json_yaz(hedef / "veri.json", kayitlar)


def beklenen_metin(roller):
    return ", ".join(f"{r} {roller[r]['status']}" for r in ROL_SIRASI if r in roller)


def reference_uret(uyg, tanim):
    kayitlar = []
    for kod, baslik, rol in T.ROL_KAYITLARI:
        kayitlar.append({"requirement_code": kod, "category": "ROLE", "title": baslik,
                         "specification": {"schema_version": 1, "role": rol}})
    for k in tanim["kurallar"]:
        spec = {"schema_version": 1, "endpoint": k["endpoint"], "method": k["method"],
                "expected_status_by_role": {r: k["roller"][r]["status"] for r in ROL_SIRASI if r in k["roller"]}}
        if k["body"] is not None:
            spec["request_body"] = k["body"]
        kayitlar.append({"requirement_code": k["kod"], "category": "ACCESS_RULE", "title": k["baslik"],
                         "expected_result": beklenen_metin(k["roller"]), "specification": spec})
    json_yaz(GIRDI / uyg / "reference.json", kayitlar)


def ground_truth_uret(uyg, tanim):
    senaryolar = []
    for k in tanim["kurallar"]:
        for rol in ROL_SIRASI:
            if rol not in k["roller"]:
                continue
            e = k["roller"][rol]
            erisim_kusuru = e["vulnerable"] and k["kind"] == "erisim"
            if erisim_kusuru and e["type"] is None:
                raise SystemExit(f"{k['kod']}-{rol}: erişim kusurunun türü yok")
            senaryolar.append({
                "scenario_id": f"{k['kod']}-{T.ROL_KANONIK[rol]}",
                "requirement_code": k["kod"],
                "role": rol,
                "method": k["method"],
                "endpoint": k["endpoint"],
                "request_body": k["body"],
                "kind": k["kind"],
                "expected_secure_status": e["status"],
                "vulnerable": e["vulnerable"],
                "vulnerability_type": e["type"] if erisim_kusuru else None,
                "applicable": True,
                "gerekce": k["gerekce"],
            })
    json_yaz(GIZLI / uyg / "ground_truth.json",
             {"kume_surumu": T.KUME_SURUMU, "uygulama": tanim["uygulama_adi"], "senaryolar": senaryolar})


def migration_uret(uyg, tanim):
    kaynak = GIRDI / uyg / "proje"
    hedef = CALISMA / f"migrasyon_{uyg}"
    shutil.rmtree(hedef, ignore_errors=True)
    shutil.copytree(kaynak, hedef)
    ortam = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    subprocess.run([sys.executable, "manage.py", "makemigrations", tanim["uygulama_etiketi"]],
                   cwd=hedef, env=ortam, check=True)
    for dosya in (hedef / tanim["uygulama_etiketi"] / "migrations").glob("0*.py"):
        shutil.copy2(dosya, kaynak / tanim["uygulama_etiketi"] / "migrations" / dosya.name)
    shutil.rmtree(hedef, ignore_errors=True)


def main():
    import django
    from django.conf import settings

    settings.configure()
    django.setup()
    for uyg, tanim in T.UYGULAMALAR.items():
        if "--migrations" in sys.argv:
            migration_uret(uyg, tanim)
        fixture_uret(uyg, tanim)
        reference_uret(uyg, tanim)
        ground_truth_uret(uyg, tanim)
        print(uyg, "tamam:", sum(len(k["roller"]) for k in tanim["kurallar"]), "senaryo")


if __name__ == "__main__":
    main()
