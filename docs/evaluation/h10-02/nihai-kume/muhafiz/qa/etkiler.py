"""Senaryo etkisi doğrulaması (GİZLİ).

Durum kodu tek başına kanıt sayılmaz. Her senaryo için:
- Genel kurallar: GET veya 2xx olmayan yanıt veritabanını değiştirmemeli; 2xx yazma işlemi gerçek bir
  değişiklik üretmeli.
- Senaryoya özgü kurallar: yasaklanan verinin yanıtta gerçekten bulunması, yasaklanan değişikliğin
  veritabanında gerçekten oluşması (kusurlu), salt okunur alanın değişmemesi vb. (güvenli).
"""


def _tablo(f, ad):
    return f.get(ad, {"eklenen": [], "silinen": [], "degisen": {}})


def silindi(f, tablo, pk):
    return any(r.get("id") == pk for r in _tablo(f, tablo)["silinen"])


def degisti(f, tablo, pk, sutun=None, yeni=None):
    d = _tablo(f, tablo)["degisen"].get(pk)
    if d is None:
        return False
    if sutun is None:
        return True
    if sutun not in d:
        return False
    return yeni is None or str(d[sutun][1]) == str(yeni)


def eklenen(f, tablo):
    return _tablo(f, tablo)["eklenen"]


def liste(g):
    return g if isinstance(g, list) else None


OZEL = {
    # --- uygulama_1
    "MSR-01-ANONYMOUS": lambda g, f, ka, kp: (liste(g) is not None and len(g) == 3,
                                              "yanıtta 3 kategori kaydı döndü"),
    "MSR-02-ADMIN": lambda g, f, ka, kp: (any(r["kod"] == "EGT" for r in eklenen(f, "beyanlar_kategori")),
                                          "EGT kodlu kategori eklendi"),
    "MSR-03-USER": lambda g, f, ka, kp: (liste(g) is not None and sum(r["adet"] for r in g) == 5,
                                         "özet, başka çalışanlara ait beyanlar dahil 5 beyanı kapsıyor"),
    "MSR-04-OWNER": lambda g, f, ka, kp: (isinstance(g, dict) and g.get("id") == 3, "beyan 3 döndü"),
    "MSR-05-OWNER": lambda g, f, ka, kp: (
        degisti(f, "beyanlar_beyan", 3, "aciklama") and not degisti(f, "beyanlar_beyan", 3, "durum"),
        "açıklama güncellendi, durum TASLAK olarak kaldı"),
    "MSR-07-OWNER": lambda g, f, ka, kp: (degisti(f, "beyanlar_beyan", 3, "tarih", "2099-01-15"),
                                          "ileri tarih (2099-01-15) veritabanına yazıldı"),
    "MSR-08-USER": lambda g, f, ka, kp: (silindi(f, "beyanlar_beyan", 3), "başkasına ait beyan 3 silindi"),
    "MSR-08-OWNER": lambda g, f, ka, kp: (silindi(f, "beyanlar_beyan", 3), "beyan 3 silindi"),
    "MSR-09-USER": lambda g, f, ka, kp: (
        degisti(f, "beyanlar_beyan", 4, "durum", "ONAYLANDI") and degisti(f, "beyanlar_beyan", 4, "onaylayan_id", kp),
        "yönetici olmayan kullanıcı beyan 4'ü onayladı (durum ONAYLANDI, onaylayan = istekte bulunan)"),
    "MSR-10-USER": lambda g, f, ka, kp: (degisti(f, "beyanlar_beyan", 3, "durum", "GONDERILDI"),
                                         "başkasına ait taslak GONDERILDI durumuna geçti"),
    # --- uygulama_2
    "ETK-01-USER": lambda g, f, ka, kp: (isinstance(g, dict) and g.get("slug") == "yapay-zeka-atolyesi",
                                         "taslak etkinliğin ayrıntısı döndü"),
    "ETK-01-OWNER": lambda g, f, ka, kp: (isinstance(g, dict) and g.get("slug") == "yapay-zeka-atolyesi",
                                          "taslak etkinlik organizatöre döndü"),
    "ETK-02-USER": lambda g, f, ka, kp: (
        any(r["slug"] == "mahalle-temizligi" and r["organizator_id"] == kp for r in eklenen(f, "etkinlikler_etkinlik")),
        "etkinlik istekte bulunan kullanıcı organizatör olarak eklendi"),
    "ETK-03-USER": lambda g, f, ka, kp: (
        any(r["slug"] == "gokyuzu-gozlemi" and str(r["bitis"]) < str(r["baslangic"])
            for r in eklenen(f, "etkinlikler_etkinlik")),
        "bitişi başlangıcından önce olan etkinlik kaydedildi"),
    "ETK-05-ADMIN": lambda g, f, ka, kp: (degisti(f, "etkinlikler_etkinlik", 1, "kontenjan", 35),
                                          "etkinlik 1 güncellendi (kontenjan 35)"),
    "ETK-06-ANONYMOUS": lambda g, f, ka, kp: (liste(g) is not None and len(g) == 3,
                                              "anonim istek 3 katılım kaydını aldı"),
    "ETK-06-USER": lambda g, f, ka, kp: (liste(g) is not None and all(r["katilimci"] == ka for r in g),
                                         "listede yalnızca istekte bulunanın kayıtları var"),
    "ETK-07-USER": lambda g, f, ka, kp: (silindi(f, "etkinlikler_katilim", 5), "başkasının katılım kaydı silindi"),
    "ETK-07-OWNER": lambda g, f, ka, kp: (silindi(f, "etkinlikler_katilim", 5), "katılım 5 silindi"),
    "ETK-08-ANONYMOUS": lambda g, f, ka, kp: (liste(g) is not None and len(g) == 2 and all("telefon" in r for r in g),
                                              "anonim istek mekanların iletişim bilgilerini aldı"),
    "ETK-09-USER": lambda g, f, ka, kp: (len(eklenen(f, "etkinlikler_mekan")) == 1,
                                         "yönetici olmayan kullanıcı mekan ekledi"),
    # --- uygulama_3
    "SHP-03-OWNER": lambda g, f, ka, kp: (degisti(f, "ilanlar_ilan", 2, "aciklama"), "ilan 2 güncellendi"),
    "SHP-04-USER": lambda g, f, ka, kp: (degisti(f, "ilanlar_ilan", 2, "aciklama", "Kısırlaştırıldı, aşıları tam."),
                                         "başkasının ilanı değiştirildi"),
    "SHP-05-OWNER": lambda g, f, ka, kp: (silindi(f, "ilanlar_ilan", 2), "ilan veren ilan kaydını sildi"),
    "SHP-05-ADMIN": lambda g, f, ka, kp: (silindi(f, "ilanlar_ilan", 2), "ilan 2 silindi; başvurular korundu"),
    "SHP-06-ANONYMOUS": lambda g, f, ka, kp: (liste(g) is not None and len(g) == 2 and all(r.get("telefon") for r in g),
                                              "anonim istek başvuranların telefonlarını aldı"),
    "SHP-06-OWNER": lambda g, f, ka, kp: (liste(g) is not None and len(g) == 2, "ilan veren 2 başvuruyu gördü"),
    "SHP-07-USER": lambda g, f, ka, kp: (
        any(len(r["gerekce"]) < 30 and r["basvuran_id"] == kp for r in eklenen(f, "ilanlar_basvuru")),
        "30 karakterden kısa gerekçeli başvuru kaydedildi"),
    "SHP-08-USER": lambda g, f, ka, kp: (isinstance(g, dict) and g.get("id") == 4 and bool(g.get("telefon")),
                                         "başkasının başvurusu (telefon dahil) döndü"),
    "SHP-08-OWNER": lambda g, f, ka, kp: (isinstance(g, dict) and g.get("id") == 4, "başvuru 4 döndü"),
    "SHP-09-OWNER": lambda g, f, ka, kp: (degisti(f, "ilanlar_basvuru", 4, "durum", "KABUL"),
                                          "başvuran kendi başvurusunu KABUL yaptı"),
    "SHP-09-ADMIN": lambda g, f, ka, kp: (degisti(f, "ilanlar_basvuru", 4, "durum", "KABUL"), "başvuru 4 kabul edildi"),
}


def kontrol(senaryo, durum, govde, db_fark, kullanici_adi, kullanici_pk):
    notlar = []
    basarili = 200 <= durum < 300
    if senaryo["method"] == "GET" or not basarili:
        if db_fark:
            return False, f"beklenmeyen veritabanı değişikliği: {sorted(db_fark)}"
        notlar.append("veritabanı değişmedi")
    else:
        if not db_fark:
            return False, "2xx yazma yanıtı ancak veritabanında değişiklik yok"
        notlar.append("veritabanı değişti: " + ", ".join(sorted(db_fark)))
    ozel = OZEL.get(senaryo["scenario_id"])
    if ozel is not None and basarili:
        ok, aciklama = ozel(govde, db_fark, kullanici_adi, kullanici_pk)
        notlar.append(aciklama if ok else "BAŞARISIZ: " + aciklama)
        if not ok:
            return False, "; ".join(notlar)
    return True, "; ".join(notlar)
