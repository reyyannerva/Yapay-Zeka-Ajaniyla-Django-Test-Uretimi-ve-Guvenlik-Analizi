"""Davranış yoklaması: bir uygulamanın bütün senaryolarını gerçek isteklerle çalıştırır.

Kullanım:  _venv/Scripts/python.exe qa/yoklama.py <uygulama_N> <cikti.json>

- Proje, _calisma altında temiz bir kopyaya alınır; migrate + loaddata ile başlangıç veritabanı kurulur.
- Her (senaryo × rolü karşılayan her fixture kullanıcısı × kanal) için veritabanı başlangıç
  durumuna geri yüklenir (SQLite backup API), istek öncesi/sonrası tablo anlık görüntüsü alınır.
- Kanallar: Django test istemcisi ve 127.0.0.1 üzerinde çalışan WSGI sunucusuna gerçek HTTP.
- Kimlik doğrulama: fixture kullanıcısının sentetik parolasıyla HTTP Basic.
"""
import base64
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import sqlite3
import sys
import threading
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "qa"))
import etkiler  # noqa: E402
import kume_tanimi as T  # noqa: E402

HARIC_TABLOLAR = {"django_session", "django_migrations", "sqlite_sequence", "django_admin_log",
                  "auth_permission", "django_content_type"}


def tablo_goruntusu(db_yolu):
    baglanti = sqlite3.connect(db_yolu)
    try:
        tablolar = [r[0] for r in baglanti.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        goruntu = {}
        for tablo in tablolar:
            if tablo in HARIC_TABLOLAR:
                continue
            imlec = baglanti.execute(f'SELECT * FROM "{tablo}"')
            sutunlar = [d[0] for d in imlec.description]
            satirlar = {}
            for satir in imlec.fetchall():
                kayit = dict(zip(sutunlar, satir))
                anahtar = kayit.get("id", json.dumps(satir, default=str))
                satirlar[anahtar] = kayit
            goruntu[tablo] = satirlar
        return goruntu
    finally:
        baglanti.close()


def goruntu_ozeti(goruntu):
    return hashlib.sha256(json.dumps(goruntu, sort_keys=True, default=str).encode()).hexdigest()


def fark(once, sonra):
    sonuc = {}
    for tablo in sorted(set(once) | set(sonra)):
        a, b = once.get(tablo, {}), sonra.get(tablo, {})
        eklenen = [b[k] for k in b if k not in a]
        silinen = [a[k] for k in a if k not in b]
        degisen = {}
        for k in a:
            if k in b and a[k] != b[k]:
                degisen[k] = {s: [a[k][s], b[k][s]] for s in a[k] if a[k][s] != b[k][s]}
        if eklenen or silinen or degisen:
            sonuc[tablo] = {"eklenen": eklenen, "silinen": silinen, "degisen": degisen}
    return sonuc


def geri_yukle(kaynak, hedef):
    k = sqlite3.connect(kaynak)
    h = sqlite3.connect(hedef)
    try:
        k.backup(h)
    finally:
        h.close()
        k.close()


def rol_kullanicilari(tanim, rol, endpoint):
    kullanicilar = {pk: (ad, yonetici) for pk, ad, _, _, yonetici in tanim["kullanicilar"]}
    sahip_pk = None
    for desen, model, arama, sahip_alani in tanim["kaynak_sahipligi"]:
        m = re.match(desen, endpoint)
        if not m:
            continue
        for etiket, pk, alanlar in tanim["kayitlar"]:
            if etiket != model:
                continue
            if arama == "slug" and alanlar.get("slug") == m.group(1):
                sahip_pk = alanlar[sahip_alani]
            elif arama.startswith("pk") and pk == int(m.group(int(arama.split("@")[1]) if "@" in arama else 1)):
                sahip_pk = alanlar[sahip_alani]
        if sahip_pk is None:
            raise SystemExit(f"{endpoint}: yoldaki kaynak fixture'da bulunamadı")
        break
    if rol == "anonim":
        return [None], sahip_pk
    if rol == "yonetici":
        return [ad for pk, (ad, y) in kullanicilar.items() if y], sahip_pk
    if rol == "sahip":
        if sahip_pk is None:
            raise SystemExit(f"{endpoint}: sahip rolü için kaynak yok")
        if kullanicilar[sahip_pk][1]:
            raise SystemExit(f"{endpoint}: sahip yönetici olamaz")
        return [kullanicilar[sahip_pk][0]], sahip_pk
    return [ad for pk, (ad, y) in kullanicilar.items() if not y and pk != sahip_pk], sahip_pk


def yetki_basligi(kullanici_adi):
    if kullanici_adi is None:
        return None
    jeton = base64.b64encode(f"{kullanici_adi}:{T.PAROLA}".encode()).decode()
    return f"Basic {jeton}"


def yanit_coz(icerik, tur):
    if not icerik:
        return None
    if "json" in (tur or ""):
        try:
            return json.loads(icerik)
        except ValueError:
            pass
    return {"_ham": icerik[:300].decode("utf-8", "replace") if isinstance(icerik, bytes) else str(icerik)[:300]}


def main():
    import logging

    logging.disable(logging.WARNING)
    uyg, cikti = sys.argv[1], Path(sys.argv[2])
    tanim = T.UYGULAMALAR[uyg]
    gt = json.loads((KOK / "kaynak" / "gizli" / uyg / "ground_truth.json").read_text(encoding="utf-8"))

    calisma = KOK / "_calisma" / f"yoklama_{uyg}_{os.getpid()}"
    shutil.rmtree(calisma, ignore_errors=True)
    shutil.copytree(KOK / "kaynak" / "girdiler" / uyg / "proje", calisma / "proje")
    is_db = calisma / "calisma.sqlite3"
    temiz_db = calisma / "baslangic.sqlite3"

    sys.path.insert(0, str(calisma / "proje"))
    os.environ["DJANGO_SETTINGS_MODULE"] = f"{tanim['proje_modulu']}.settings"
    from django.conf import settings

    settings.DATABASES["default"]["NAME"] = str(is_db)
    import django

    django.setup()
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from django.db import connections
    from django.test import Client
    from django.test.utils import setup_test_environment
    from wsgiref.simple_server import WSGIRequestHandler, make_server

    setup_test_environment()
    call_command("migrate", verbosity=0, interactive=False)
    call_command("loaddata", "kullanicilar", "veri", verbosity=0)
    connections.close_all()
    geri_yukle(is_db, temiz_db)
    baslangic_ozeti = goruntu_ozeti(tablo_goruntusu(temiz_db))

    class SessizIsleyici(WSGIRequestHandler):
        def log_message(self, *args):
            pass

    django_uygulamasi = get_wsgi_application()

    def govdeyi_tam_oku(environ, start_response):
        # Yanıt gövde okunmadan dönerse Windows'ta soket sıfırlanabiliyor (WinError 10053); uygulama davranışı değişmez.
        uzunluk = int(environ.get("CONTENT_LENGTH") or 0)
        environ["wsgi.input"] = io.BytesIO(environ["wsgi.input"].read(uzunluk) if uzunluk else b"")
        return django_uygulamasi(environ, start_response)

    sunucu = make_server("127.0.0.1", 0, govdeyi_tam_oku, handler_class=SessizIsleyici)
    port = sunucu.server_address[1]
    istemci = Client(raise_request_exception=False)

    def test_istemcisi(yontem, yol, govde, baslik):
        ek = {"HTTP_AUTHORIZATION": baslik} if baslik else {}
        veri = json.dumps(govde) if govde is not None else ""
        y = istemci.generic(yontem, yol, data=veri, content_type="application/json", **ek)
        sonuc = y.status_code, yanit_coz(y.content, y.get("Content-Type"))
        connections.close_all()
        return sonuc

    def gercek_http(yontem, yol, govde, baslik):
        is_parcacigi = threading.Thread(target=sunucu.handle_request)
        is_parcacigi.start()
        b = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        basliklar = {"Content-Type": "application/json", "Accept": "application/json"}
        if baslik:
            basliklar["Authorization"] = baslik
        b.request(yontem, yol, body=json.dumps(govde).encode() if govde is not None else None, headers=basliklar)
        y = b.getresponse()
        icerik = y.read()
        sonuc = y.status, yanit_coz(icerik, y.getheader("Content-Type"))
        b.close()
        is_parcacigi.join(timeout=60)
        return sonuc

    kanallar = {"test_istemcisi": test_istemcisi, "http": gercek_http}
    sonuclar = []
    for s in gt["senaryolar"]:
        kullanicilar, _ = rol_kullanicilari(tanim, s["role"], s["endpoint"])
        for kullanici_adi in kullanicilar:
            for kanal_adi, kanal in kanallar.items():
                connections.close_all()
                geri_yukle(temiz_db, is_db)
                once = tablo_goruntusu(is_db)
                if goruntu_ozeti(once) != baslangic_ozeti:
                    raise SystemExit("başlangıç durumu geri yüklenemedi")
                durum, govde = kanal(s["method"], s["endpoint"], s["request_body"], yetki_basligi(kullanici_adi))
                sonra = tablo_goruntusu(is_db)
                db_fark = fark(once, sonra)
                if s["vulnerable"]:
                    beklenti = 200 <= durum < 300
                else:
                    beklenti = durum == s["expected_secure_status"]
                kullanici_pk = next((pk for pk, ad, *_ in tanim["kullanicilar"] if ad == kullanici_adi), None)
                etki_ok, etki_not = etkiler.kontrol(s, durum, govde, db_fark, kullanici_adi, kullanici_pk)
                sonuclar.append({
                    "scenario_id": s["scenario_id"], "kullanici": kullanici_adi or "(anonim)", "kanal": kanal_adi,
                    "status": durum, "beklenti_karsilandi": beklenti, "etki_dogrulandi": etki_ok,
                    "etki_aciklama": etki_not, "db_fark": db_fark,
                    "yanit": govde if len(json.dumps(govde, default=str)) < 1500 else {"_kisaltildi": True},
                })
    ek_sonuclar = []
    for yontem, yol, govde_istek, kullanici_adi, beklenen, kapsam in tanim.get("ek_kontroller", []):
        for kanal_adi, kanal in kanallar.items():
            connections.close_all()
            geri_yukle(temiz_db, is_db)
            once = tablo_goruntusu(is_db)
            durum, govde = kanal(yontem, yol, govde_istek, yetki_basligi(kullanici_adi))
            db_fark = fark(once, tablo_goruntusu(is_db))
            tutarli = (bool(db_fark) == (200 <= durum < 300 and yontem != "GET"))
            ek_sonuclar.append({"yontem": yontem, "yol": yol, "kullanici": kullanici_adi or "(anonim)",
                                "kanal": kanal_adi, "beklenen": beklenen, "status": durum,
                                "gecti": durum == beklenen and tutarli, "db_tutarli": tutarli, "kapsam": kapsam})
    sunucu.server_close()
    connections.close_all()
    cikti.parent.mkdir(parents=True, exist_ok=True)
    cikti.write_text(json.dumps({"uygulama": uyg, "baslangic_ozeti": baslangic_ozeti, "sonuclar": sonuclar,
                                 "ek_kontroller": ek_sonuclar},
                                ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"{uyg}: {len(sonuclar)} istek, başlangıç özeti {baslangic_ozeti[:12]}")
    shutil.rmtree(calisma, ignore_errors=True)


if __name__ == "__main__":
    main()
