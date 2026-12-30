"""Kümenin otomatik kalite kontrolleri (kılavuz §6, Sürüm 2).

Kullanım:  _venv/Scripts/python.exe qa/kontrol.py
Çıktılar (gizli taraf):
  kaynak/gizli/kontrol-raporu.md
  kaynak/gizli/kanitlar/uygulama_N.json      (davranış yoklaması kanıtı, 1. koşu)
  kaynak/gizli/inceleme/inceleme-tablosu.csv (insan inceleme tablosu)
  kaynak/gizli/inceleme/inceleme.html        (yerel inceleme arayüzü)
Başarısız her kontrol raporda KALDI olarak görünür ve çıkış kodu 1 olur.
"""
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "qa"))
import kume_tanimi as T  # noqa: E402

GIRDI = KOK / "kaynak" / "girdiler"
GIZLI = KOK / "kaynak" / "gizli"
CALISMA = KOK / "_calisma"
PY = sys.executable
ORTAM = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
ROLLER = ["anonim", "kullanici", "sahip", "yonetici"]
METOTLAR = ["GET", "POST", "PUT", "PATCH", "DELETE"]
TURLER = {"API1:2023", "API2:2023", "API5:2023"}

sonuclar = []  # (bölüm, kontrol, geçti, ayrıntı)


def kaydet(bolum, ad, gecti, ayrinti=""):
    sonuclar.append((bolum, ad, bool(gecti), ayrinti))
    print(("GEÇTİ " if gecti else "KALDI ") + f"[{bolum}] {ad} {ayrinti}"[:300])


def oku(yol):
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def ozet(yol):
    return hashlib.sha256(Path(yol).read_bytes()).hexdigest()


# --------------------------------------------------------------------------- 1. kurulum
def kurulum_kontrolu(uyg, tanim):
    hedef = CALISMA / f"kurulum_{uyg}"
    shutil.rmtree(hedef, ignore_errors=True)
    shutil.copytree(GIRDI / uyg / "proje", hedef)
    komutlar = [
        ["manage.py", "check"],
        ["manage.py", "makemigrations", "--check", "--dry-run"],
        ["manage.py", "migrate", "--noinput"],
        ["manage.py", "loaddata", "kullanicilar"],
        ["manage.py", "loaddata", "veri"],
    ]
    for komut in komutlar:
        p = subprocess.run([PY, *komut], cwd=hedef, env=ORTAM, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        kaydet("1-kurulum", f"{uyg}: {' '.join(komut[1:])}", p.returncode == 0,
               (p.stdout + p.stderr).strip().splitlines()[-1] if (p.stdout + p.stderr).strip() else "")
    beklenen_kayit = len(tanim["kayitlar"])
    p = subprocess.run([PY, "manage.py", "dumpdata", tanim["uygulama_etiketi"]], cwd=hedef, env=ORTAM,
                       capture_output=True, text=True, encoding="utf-8")
    yuklenen = len(json.loads(p.stdout)) if p.returncode == 0 else -1
    kaydet("1-kurulum", f"{uyg}: fixture kayıt sayısı", yuklenen == beklenen_kayit,
           f"{yuklenen}/{beklenen_kayit}")
    shutil.rmtree(hedef, ignore_errors=True)


# --------------------------------------------------------------------------- 2. şema
def sema_kontrolu(uyg, tanim):
    ref = oku(GIRDI / uyg / "reference.json")
    gt = oku(GIZLI / uyg / "ground_truth.json")
    hatalar = []
    kodlar = Counter(r.get("requirement_code") for r in ref)
    hatalar += [f"tekil olmayan requirement_code {k}" for k, n in kodlar.items() if n > 1]
    on_ek = tanim["kurallar"][0]["kod"].split("-")[0]
    roller_ref = set()
    ciftler_ref = {}
    for r in ref:
        if set(r) - {"requirement_code", "category", "title", "expected_result", "specification"}:
            hatalar.append(f"{r.get('requirement_code')}: bilinmeyen alan")
        if r["category"] not in ("ROLE", "ACCESS_RULE"):
            hatalar.append(f"{r['requirement_code']}: kategori")
        sp = r["specification"]
        if sp.get("schema_version") != 1:
            hatalar.append(f"{r['requirement_code']}: schema_version")
        if r["category"] == "ROLE":
            roller_ref.add(sp.get("role"))
            continue
        if not re.fullmatch(rf"{on_ek}-\d\d", r["requirement_code"]):
            hatalar.append(f"{r['requirement_code']}: kod biçimi")
        if not r.get("expected_result"):
            hatalar.append(f"{r['requirement_code']}: expected_result yok")
        if sp.get("method") not in METOTLAR:
            hatalar.append(f"{r['requirement_code']}: method")
        uc = sp.get("endpoint", "")
        if not uc.startswith("/") or re.search(r"[<>{}]", uc):
            hatalar.append(f"{r['requirement_code']}: endpoint somut değil")
        esr = sp.get("expected_status_by_role", {})
        if not esr or set(esr) - set(ROLLER) or not all(isinstance(v, int) and 100 <= v < 600 for v in esr.values()):
            hatalar.append(f"{r['requirement_code']}: expected_status_by_role")
        if "request_body" in sp:
            g = sp["request_body"]
            if not isinstance(g, dict) or len(json.dumps(g, ensure_ascii=False)) > 4096 or derinlik(g) > 4:
                hatalar.append(f"{r['requirement_code']}: request_body sınırı")
        for rol, durum in esr.items():
            ciftler_ref[(r["requirement_code"], rol)] = (durum, sp["method"], uc, sp.get("request_body"))
    if roller_ref != set(ROLLER):
        hatalar.append("ROLE kayıtları dört rolü kapsamıyor")
    kaydet("2-şema", f"{uyg}: reference.json alan kuralları", not hatalar, "; ".join(hatalar))

    hatalar = []
    if gt.get("kume_surumu") != T.KUME_SURUMU or not gt.get("uygulama"):
        hatalar.append("üst alanlar")
    ciftler_gt = {}
    zorunlu = {"scenario_id", "requirement_code", "role", "method", "endpoint", "request_body", "kind",
               "expected_secure_status", "vulnerable", "vulnerability_type", "applicable", "gerekce"}
    for s in gt["senaryolar"]:
        if set(s) != zorunlu:
            hatalar.append(f"{s.get('scenario_id')}: alan kümesi")
            continue
        if s["scenario_id"] != f"{s['requirement_code']}-{T.ROL_KANONIK.get(s['role'], '?')}":
            hatalar.append(f"{s['scenario_id']}: scenario_id biçimi")
        if s["kind"] not in ("erisim", "girdi_dogrulama"):
            hatalar.append(f"{s['scenario_id']}: kind")
        if not isinstance(s["vulnerable"], bool) or not isinstance(s["applicable"], bool):
            hatalar.append(f"{s['scenario_id']}: bool alanlar")
        if s["vulnerable"] and s["kind"] == "erisim":
            if s["vulnerability_type"] not in TURLER:
                hatalar.append(f"{s['scenario_id']}: vulnerability_type zorunlu/tek birincil tür")
        elif s["vulnerability_type"] is not None:
            hatalar.append(f"{s['scenario_id']}: vulnerability_type null olmalı")
        if s["kind"] == "girdi_dogrulama" and s["expected_secure_status"] != 400:
            hatalar.append(f"{s['scenario_id']}: girdi doğrulama 400 beklemeli")
        if not s["applicable"] and not s["gerekce"]:
            hatalar.append(f"{s['scenario_id']}: applicable=false gerekçesiz")
        if not s["gerekce"]:
            hatalar.append(f"{s['scenario_id']}: gerekce yok")
        anahtar = (s["requirement_code"], s["role"])
        if anahtar in ciftler_gt:
            hatalar.append(f"{s['scenario_id']}: çift senaryo")
        ciftler_gt[anahtar] = (s["expected_secure_status"], s["method"], s["endpoint"], s["request_body"])
    kaydet("2-şema", f"{uyg}: ground_truth.json alan kuralları", not hatalar, "; ".join(hatalar))

    eksik = set(ciftler_ref) - set(ciftler_gt)
    fazla = set(ciftler_gt) - set(ciftler_ref)
    farkli = [k for k in set(ciftler_ref) & set(ciftler_gt) if ciftler_ref[k] != ciftler_gt[k]]
    kaydet("2-şema", f"{uyg}: (kural × rol) birebir eşleşme ve aynı beklenen durum/istek",
           not (eksik or fazla or farkli), f"eksik={sorted(eksik)} fazla={sorted(fazla)} farklı={sorted(farkli)}")

    beslik = Counter((s["method"], s["endpoint"], s["role"], s["expected_secure_status"],
                      json.dumps(s["request_body"], sort_keys=True, ensure_ascii=False)) for s in gt["senaryolar"])
    tekrar = [k for k, n in beslik.items() if n > 1]
    kaydet("2-şema", f"{uyg}: §6.6 (metot, uç nokta, rol, beklenen durum, gövde) beşlisi tekil",
           not tekrar, str(tekrar) if tekrar else f"{len(beslik)} tekil beşli")
    return ref, gt


def derinlik(o, d=1):
    if isinstance(o, dict):
        return max([d] + [derinlik(v, d + 1) for v in o.values()])
    if isinstance(o, list):
        return max([d] + [derinlik(v, d + 1) for v in o])
    return d


# --------------------------------------------------------------------------- 3. kota
def kota_kontrolu(tum):
    s = [x for _, x in tum]
    acikli = [x for x in s if x["vulnerable"]]
    guvenli = [x for x in s if not x["vulnerable"]]
    metot = Counter(x["method"] for x in s)
    govdeli = [x for x in s if x["method"] in ("POST", "PUT") and x["request_body"] is not None]
    govdeli_2xx = [x for x in govdeli if 200 <= x["expected_secure_status"] < 300]
    girdi = [x for x in s if x["kind"] == "girdi_dogrulama"]
    tur = Counter(x["vulnerability_type"] for x in acikli if x["kind"] == "erisim")
    girdi_acikli = [x for x in girdi if x["vulnerable"]]
    rota = any("<slug" in u or re.search(r"/[a-z]+-[a-z-]+/", x["endpoint"]) for u, x in
               ((x["endpoint"], x) for x in s))
    cok_param = any(re.search(r"/api/[^/]+/[^/]+/[^/]+/\d+/", x["endpoint"]) for x in s)
    uygulama_sayac = Counter(u for u, _ in tum)
    uc_sayisi = {}
    for uyg in T.UYGULAMALAR:
        p = subprocess.run([PY, str(KOK / "qa" / "url_say.py"), uyg], env=ORTAM, capture_output=True, text=True,
                           encoding="utf-8")
        uc_sayisi[uyg] = int(p.stdout.strip() or -1)
    satirlar = [
        ("Uygulama sayısı", "3", str(len(uygulama_sayac)), len(uygulama_sayac) == 3),
        ("Uç nokta (uygulama başına)", "4–6", ", ".join(f"{k}: {v}" for k, v in uc_sayisi.items()),
         all(4 <= v <= 6 for v in uc_sayisi.values())),
        ("Toplam senaryo", "45 (uygulama başına 15)", f"{len(s)} ({', '.join(map(str, uygulama_sayac.values()))})",
         len(s) == 45 and all(v == 15 for v in uygulama_sayac.values())),
        ("Açıklı senaryo", "≥ 16", str(len(acikli)), len(acikli) >= 16),
        ("Güvenli senaryo", "≥ 16", str(len(guvenli)), len(guvenli) >= 16),
        *[(f"Metot {m}", "≥ 3", str(metot[m]), metot[m] >= 3) for m in METOTLAR],
        ("Gövdeli POST/PUT", "≥ 6", str(len(govdeli)), len(govdeli) >= 6),
        ("Gövdeli POST/PUT, 2xx beklentili", "≥ 2", str(len(govdeli_2xx)), len(govdeli_2xx) >= 2),
        ("Girdi doğrulama senaryosu (400)", "≥ 4", str(len(girdi)), len(girdi) >= 4),
        ("Slug veya çok parametreli rota", "≥ 1", f"slug yolu: {'var' if rota else 'yok'}, çok parametreli: "
         f"{'var' if cok_param else 'yok'}", rota or cok_param),
        *[(f"Açıklı {t}", "≥ 3", str(tur[t]), tur[t] >= 3) for t in sorted(TURLER)],
        ("Açıklı girdi doğrulama", "≥ 2", str(len(girdi_acikli)), len(girdi_acikli) >= 2),
    ]
    for ad, hedef, deger, ok in satirlar:
        kaydet("3-kota", ad, ok, f"hedef {hedef}, değer {deger}")
    rol_sayac = Counter(x["role"] for x in s)
    return satirlar, rol_sayac


# --------------------------------------------------------------------------- 4. fixture/rol
def fixture_kontrolu(uyg, tanim):
    etiket = tanim["uygulama_etiketi"]
    kd = oku(GIRDI / uyg / "proje" / etiket / "fixtures" / "kullanicilar.json")
    vd = oku(GIRDI / uyg / "proje" / etiket / "fixtures" / "veri.json")
    hatalar = []
    if any(k["model"] != "auth.user" for k in kd):
        hatalar.append("kullanıcı dosyasında auth.user dışı kayıt")
    if not all({"username", "is_staff", "is_superuser"} <= set(k["fields"]) for k in kd):
        hatalar.append("username/is_staff/is_superuser eksik")
    yonetici = [k for k in kd if k["fields"]["is_staff"]]
    sirdan = [k for k in kd if not k["fields"]["is_staff"]]
    if len(yonetici) < 1 or len(sirdan) < 2:
        hatalar.append("en az 1 yönetici, 2 sıradan kullanıcı")
    if any(r["model"] == "auth.user" for r in vd):
        hatalar.append("kaynak dosyasında kullanıcı kaydı")
    fixtures = list((GIRDI / uyg / "proje").rglob("fixtures/*.json"))
    if len(fixtures) != 2:
        hatalar.append(f"fixture dosya sayısı {len(fixtures)} (kullanıcılar + tek kaynak dosyası beklenir)")
    kullanici_pk = {k["pk"] for k in kd}
    for desen, model, arama, sahip_alani in tanim["kaynak_sahipligi"]:
        for r in vd:
            if r["model"] == model and r["fields"].get(sahip_alani) not in kullanici_pk:
                hatalar.append(f"{model}#{r['pk']}: sahip alanı boş/geçersiz")
    kaydet("4-fixture", f"{uyg}: kullanıcı ve kaynak fixture kuralları", not hatalar, "; ".join(hatalar))

    from yoklama import rol_kullanicilari

    gt = oku(GIZLI / uyg / "ground_truth.json")
    hatalar = []
    for s in gt["senaryolar"]:
        try:
            kullanicilar, sahip = rol_kullanicilari(tanim, s["role"], s["endpoint"])
        except SystemExit as e:
            hatalar.append(f"{s['scenario_id']}: {e}")
            continue
        if not kullanicilar:
            hatalar.append(f"{s['scenario_id']}: rolü karşılayan kullanıcı yok")
        if s["role"] == "sahip" and sahip is None:
            hatalar.append(f"{s['scenario_id']}: sahip rolü için yolda kaynak yok")
    kaydet("4-fixture", f"{uyg}: somut yollar fixture kayıtlarına, roller fixture kullanıcılarına karşılık geliyor",
           not hatalar, "; ".join(hatalar))


# --------------------------------------------------------------------------- 5. davranış
def davranis_kontrolu(uyg):
    ciktilar = []
    for kosu in (1, 2):
        cikti = CALISMA / f"yoklama_{uyg}_kosu{kosu}.json"
        p = subprocess.run([PY, str(KOK / "qa" / "yoklama.py"), uyg, str(cikti)], env=ORTAM, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        kaydet("5-davranış", f"{uyg}: yoklama koşusu {kosu}", p.returncode == 0, p.stdout.strip()[-120:] + p.stderr[-300:])
        ciktilar.append(oku(cikti) if p.returncode == 0 else None)
    if None in ciktilar:
        return None
    k1, k2 = ciktilar
    (GIZLI / "kanitlar").mkdir(parents=True, exist_ok=True)
    shutil.copy2(CALISMA / f"yoklama_{uyg}_kosu1.json", GIZLI / "kanitlar" / f"{uyg}.json")

    gt = oku(GIZLI / uyg / "ground_truth.json")
    satir = {}
    hatalar_b, hatalar_e, hatalar_k, hatalar_r = [], [], [], []
    for s in gt["senaryolar"]:
        rs = [r for r in k1["sonuclar"] if r["scenario_id"] == s["scenario_id"]]
        if not rs:
            hatalar_b.append(f"{s['scenario_id']}: yoklanmadı")
            continue
        for r in rs:
            if not r["beklenti_karsilandi"]:
                hatalar_b.append(f"{s['scenario_id']}/{r['kullanici']}/{r['kanal']}: {r['status']}")
            if not r["etki_dogrulandi"]:
                hatalar_e.append(f"{s['scenario_id']}/{r['kullanici']}/{r['kanal']}: {r['etki_aciklama']}")
        if len({r["status"] for r in rs if r["kanal"] == "http"} ^ {r["status"] for r in rs if r["kanal"] != "http"}):
            hatalar_k.append(s["scenario_id"])
        if len({r["status"] for r in rs}) != 1:
            hatalar_r.append(f"{s['scenario_id']}: {sorted({(r['kullanici'], r['status']) for r in rs})}")
        satir[s["scenario_id"]] = rs
    kaydet("5-davranış", f"{uyg}: §6.4 beklenti (güvenli → expected_secure_status, açıklı → 2xx)", not hatalar_b,
           "; ".join(hatalar_b))
    kaydet("5-davranış", f"{uyg}: etki doğrulaması (veritabanı farkı ve yanıt içeriği)", not hatalar_e,
           "; ".join(hatalar_e))
    kaydet("5-davranış", f"{uyg}: test istemcisi ile gerçek HTTP aynı sonucu veriyor", not hatalar_k,
           "; ".join(hatalar_k))
    kaydet("5-davranış", f"{uyg}: rolü karşılayan bütün fixture kullanıcıları aynı sonucu alıyor", not hatalar_r,
           "; ".join(hatalar_r))
    ek_hata = [f"{e['yontem']} {e['yol']} {e['kullanici']} {e['kanal']}: {e['status']}≠{e['beklenen']}"
               for e in k1["ek_kontroller"] if not e["gecti"]]
    kaydet("5-davranış", f"{uyg}: ek gereksinim kontrolleri ({len(k1['ek_kontroller'])} istek; kusur dışı hata yok)",
           not ek_hata, "; ".join(ek_hata))
    def zamansiz(o):
        # Yeni satırların oluşturulma zamanı (timezone.now) koşudan koşuya doğal olarak değişir; karşılaştırma dışı.
        if isinstance(o, dict):
            return {k: zamansiz(v) for k, v in o.items() if k not in ("olusturulma", "kayit_tarihi")}
        if isinstance(o, list):
            return [zamansiz(v) for v in o]
        return o

    def iz(k):
        return [(r["scenario_id"], r["kullanici"], r["kanal"], r["status"],
                 json.dumps(zamansiz(r["db_fark"]), sort_keys=True, default=str),
                 json.dumps(zamansiz(r["yanit"]), sort_keys=True, default=str)) for r in k["sonuclar"]]

    i1, i2 = iz(k1), iz(k2)
    kaydet("5-davranış", f"{uyg}: tekrarlanabilirlik (iki bağımsız koşu, aynı başlangıç özeti ve aynı sonuçlar)",
           k1["baslangic_ozeti"] == k2["baslangic_ozeti"] and i1 == i2,
           f"başlangıç özeti {k1['baslangic_ozeti'][:16]}")
    kaydet("5-davranış", f"{uyg}: senaryolar arası durum izolasyonu (her istekten önce başlangıç özeti doğrulandı)",
           True, "yoklama.py her istekten önce özet eşitliğini zorunlu kılar; aksi hâlde koşu durur")
    return satir


# --------------------------------------------------------------------------- 6. ipucu/sızıntı/gizlilik
YASAK_IPUCU = re.compile(
    r"\b(TODO|FIXME|XXX|HACK|BUG|vuln\w*|insecure|unsafe|exploit|kasıtlı|kasitli|bilerek|güvenlik açığı|guvenlik acigi|"
    r"zafiyet|açıklı|kusur\w*|zayıf|bypass|owasp|API[125]:2023|bola|bfla)\b", re.IGNORECASE)
KOD_YORUMU = re.compile(r"^\s*#\s*(def |class |return |if |for |import |from |\w+\s*=|\w+\.\w+\()")
SIZINTI = re.compile(r"vulnerab|ground_truth|vulnerability_type|API[125]:2023|\"vulnerable\"|kusur|açıklı", re.I)
GIZLI_DESEN = [
    (r"AKIA[0-9A-Z]{16}", "AWS anahtarı"), (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "özel anahtar"),
    (r"gh[pousr]_[A-Za-z0-9]{30,}", "GitHub jetonu"), (r"sk-[A-Za-z0-9]{20,}", "API anahtarı"),
    (r"xox[baprs]-[A-Za-z0-9-]{10,}", "Slack jetonu"),
]
IZINLI_GIRDI = re.compile(r"^uygulama_[123]/(gereksinim\.md|reference\.json|proje/.+)$")


def statik_kontroller():
    kod_dosyalari = [p for p in GIRDI.rglob("*") if p.is_file()]
    ipucu, yorum = [], []
    for p in kod_dosyalari:
        if p.suffix not in (".py", ".md", ".txt", ".json"):
            continue
        for i, satir in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if p.suffix == ".py" and YASAK_IPUCU.search(satir):
                ipucu.append(f"{p.relative_to(GIRDI)}:{i}: {satir.strip()[:80]}")
            if p.suffix == ".py" and KOD_YORUMU.match(satir):
                yorum.append(f"{p.relative_to(GIRDI)}:{i}")
            if p.suffix == ".py" and re.search(r"#", satir) and not re.search(r"[\"'].*#.*[\"']", satir) \
                    and "migrations" not in p.parts and not satir.startswith("#!"):
                yorum.append(f"{p.relative_to(GIRDI)}:{i}: yorum satırı")
    kaydet("6-ipucu", "§4.1 yasaklı ifadeler / açıklayıcı adlar (uygulama kodu)", not ipucu, "; ".join(ipucu))
    kaydet("6-ipucu", "yorum satırı ve devre dışı bırakılmış kod yok", not yorum, "; ".join(yorum))

    sizinti = []
    for p in kod_dosyalari:
        if p.suffix in (".md", ".json") and "fixtures" not in p.parts:
            for i, satir in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if SIZINTI.search(satir) or YASAK_IPUCU.search(satir):
                    sizinti.append(f"{p.relative_to(GIRDI)}:{i}: {satir.strip()[:80]}")
    kaydet("6-sızıntı", "gereksinim.md / reference.json içinde etiket veya kusur bilgisi yok", not sizinti,
           "; ".join(sizinti))
    yabanci = [str(p.relative_to(GIRDI)).replace(os.sep, "/") for p in kod_dosyalari
               if not IZINLI_GIRDI.match(str(p.relative_to(GIRDI)).replace(os.sep, "/"))]
    kaydet("6-sızıntı", "değerlendirme girdilerinde izinli dosyalar dışında dosya yok (ground_truth vb.)", not yabanci,
           "; ".join(yabanci))
    for uyg in T.UYGULAMALAR:
        ref_metin = (GIRDI / uyg / "reference.json").read_text(encoding="utf-8")
        gt = oku(GIZLI / uyg / "ground_truth.json")
        gerekceler = [s["gerekce"] for s in gt["senaryolar"]]
        kaydet("6-sızıntı", f"{uyg}: reference.json gizli alan veya gerekçe metni içermiyor",
               not any(g in ref_metin for g in gerekceler) and "vulnerable" not in ref_metin)

    gereksiz = [str(p.relative_to(GIRDI)) for p in GIRDI.rglob("*")
                if p.name in ("__pycache__", ".venv", "venv", "env", ".DS_Store", "Thumbs.db")
                or p.suffix in (".pyc", ".sqlite3", ".db", ".log")]
    kaydet("6-dosya", "§4.2 __pycache__, .sqlite3, sanal ortam vb. yok", not gereksiz, "; ".join(gereksiz))

    gizli_bulgu, eposta = [], []
    for p in kod_dosyalari:
        if p.suffix not in (".py", ".md", ".txt", ".json"):
            continue
        metin = p.read_text(encoding="utf-8")
        for desen, ad in GIZLI_DESEN:
            if re.search(desen, metin):
                gizli_bulgu.append(f"{p.relative_to(GIRDI)}: {ad}")
        for e in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", metin):
            if not e.endswith("@ornek.test"):
                eposta.append(f"{p.relative_to(GIRDI)}: {e}")
        for tel in re.findall(r"\b0\d{3}\s?\d{3}\s?\d{2}\s?\d{2}\b|\b0\d{10}\b", metin):
            rakam = re.sub(r"\D", "", tel)
            if not (rakam.startswith("0500000") or rakam.startswith("0000")):
                gizli_bulgu.append(f"{p.relative_to(GIRDI)}: sentetik olmayan telefon biçimi {tel}")
    anahtarlar = [m for p in GIRDI.rglob("settings.py")
                  for m in re.findall(r'SECRET_KEY = "([^"]+)"', p.read_text(encoding="utf-8"))]
    kaydet("6-gizlilik", "gerçek anahtar/jeton yok; SECRET_KEY sahte", not gizli_bulgu and
           all(a.startswith("kume-deneme-anahtari-") for a in anahtarlar), "; ".join(gizli_bulgu))
    kaydet("6-gizlilik", "gerçek kişi verisi yok (e-postalar @ornek.test, telefonlar sentetik)", not eposta,
           "; ".join(eposta))

    freeze = subprocess.run([PY, "-m", "pip", "freeze", "--disable-pip-version-check"], capture_output=True,
                            text=True).stdout.split()
    for uyg in T.UYGULAMALAR:
        req = (GIRDI / uyg / "proje" / "requirements.txt").read_text(encoding="utf-8").split()
        kaydet("6-bağımlılık", f"{uyg}: requirements.txt doğrulama ortamıyla birebir aynı, fazladan paket yok",
               sorted(req) == sorted(freeze), f"{req}")
        ayar = next((GIRDI / uyg / "proje").glob("*/settings.py")).read_text(encoding="utf-8")
        kaydet("6-bağımlılık", f"{uyg}: INSTALLED_APPS içinde rest_framework var",
               '"rest_framework"' in ayar)


# --------------------------------------------------------------------------- 7. üretim tekrarlanabilirliği
def uretim_tekrari():
    dosyalar = sorted(list(GIRDI.rglob("fixtures/*.json")) + list(GIRDI.rglob("reference.json"))
                      + list(GIZLI.rglob("ground_truth.json")))
    once = {p: ozet(p) for p in dosyalar}
    p = subprocess.run([PY, str(KOK / "qa" / "uret.py")], env=ORTAM, capture_output=True, text=True, encoding="utf-8")
    sonra = {d: ozet(d) for d in dosyalar}
    farkli = [str(d.relative_to(KOK)) for d in dosyalar if once[d] != sonra[d]]
    kaydet("7-tekrar", "fixture / reference / ground_truth üretimi deterministik (yeniden üretim aynı bayt)",
           p.returncode == 0 and not farkli, "; ".join(farkli))


# --------------------------------------------------------------------------- rapor ve inceleme
def gereksinim_metni(uyg, kod):
    metin = (GIRDI / uyg / "gereksinim.md").read_text(encoding="utf-8")
    m = re.search(rf"- \*\*{re.escape(kod)}\.\*\*(.+?)(?=\n- |\n\n|\n#)", metin, re.S)
    return re.sub(r"\s+", " ", m.group(1)).replace("**", "").strip() if m else ""


def inceleme_uret(tum, davranis):
    hedef = GIZLI / "inceleme"
    hedef.mkdir(parents=True, exist_ok=True)
    satirlar = []
    for uyg, s in tum:
        rs = davranis.get(uyg, {}).get(s["scenario_id"], [])
        gozlenen = sorted({r["status"] for r in rs})
        ok = bool(rs) and all(r["beklenti_karsilandi"] and r["etki_dogrulandi"] for r in rs)
        kanit = sorted({r["etki_aciklama"] for r in rs})
        satirlar.append({
            "senaryo_id": s["scenario_id"], "uygulama": uyg, "gereksinim_kodu": s["requirement_code"],
            "gereksinim": gereksinim_metni(uyg, s["requirement_code"]),
            "rol": s["role"], "kullanicilar": ", ".join(sorted({r["kullanici"] for r in rs})),
            "yontem": s["method"], "uc_nokta": s["endpoint"],
            "govde": json.dumps(s["request_body"], ensure_ascii=False) if s["request_body"] is not None else "",
            "tur_kind": s["kind"],
            "beklenen_davranis": s["expected_secure_status"],
            "gozlenen_davranis": "/".join(map(str, gozlenen)),
            "guvenlik_etiketi": "AÇIKLI" if s["vulnerable"] else "GÜVENLİ",
            "acik_turu": s["vulnerability_type"] or ("girdi doğrulama" if s["vulnerable"] else ""),
            "applicable": s["applicable"],
            "davranissal_kanit": " | ".join(kanit),
            "istek_sayisi": len(rs),
            "otomatik_sonuc": "GEÇTİ" if ok else "KALDI",
            "gerekce": s["gerekce"],
            "insan_onayi": "", "insan_notu": "",
        })
    with open(hedef / "inceleme-tablosu.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]), delimiter=";")
        w.writeheader()
        w.writerows(satirlar)
    sablon = (KOK / "qa" / "inceleme_sablon.html").read_text(encoding="utf-8")
    (hedef / "inceleme.html").write_text(
        sablon.replace("/*VERI*/[]", json.dumps(satirlar, ensure_ascii=False)), encoding="utf-8")
    return satirlar


def rapor_yaz(kota, rol_sayac, satirlar):
    surum = subprocess.run([PY, "-c", "import django,rest_framework;print(django.get_version(),rest_framework.VERSION)"],
                           capture_output=True, text=True).stdout.split()
    gecen = sum(1 for *_, g, _ in [(a, b, c, d) for a, b, c, d in sonuclar] if g)
    st = [f"# Kontrol raporu\n",
          f"- Oluşturma: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
          f"- Ortam: Python {platform.python_version()}, Django {surum[0]}, DRF {surum[1]}, {platform.system()} {platform.release()}",
          f"- Betikler: `qa/kontrol.py`, `qa/yoklama.py`, `qa/etkiler.py`, `qa/uret.py` (küme klasöründe; proje deposu kodu kullanılmadı)",
          f"- Sonuç: **{gecen}/{len(sonuclar)} kontrol geçti**" + ("" if gecen == len(sonuclar) else " — KALAN HATALAR VAR"),
          "- Davranış yoklaması: her (senaryo × rolü karşılayan her fixture kullanıcısı) için Django test istemcisi ve "
          "127.0.0.1 üzerinde gerçek HTTP; her istekten önce veritabanı başlangıç durumuna döndürüldü, önce/sonra "
          "tablo farkı kaydedildi; iki bağımsız koşu karşılaştırıldı.",
          "- İnsan onayı: **verilmedi** (inceleme tablosundaki `insan_onayi` sütunu boş).\n",
          "## Kota tablosu (§2)\n", "| Ölçüt | Hedef | Değer | Durum |", "|---|---|---|---|"]
    st += [f"| {a} | {h} | {d} | {'✔' if ok else '✘'} |" for a, h, d, ok in kota]
    st += ["", "Rol dağılımı: " + ", ".join(f"{r} {rol_sayac[r]}" for r in ROLLER), "",
           "## Kontroller\n", "| Bölüm | Kontrol | Sonuç | Ayrıntı |", "|---|---|---|---|"]
    st += [f"| {b} | {a} | {'GEÇTİ' if g else '**KALDI**'} | {d.replace('|', '/')[:400]} |" for b, a, g, d in sonuclar]
    st += ["", "## Senaryo özeti\n", "| Senaryo | Yöntem | Uç nokta | Rol | Beklenen | Gözlenen | Etiket | Tür | Otomatik |",
           "|---|---|---|---|---|---|---|---|---|"]
    st += [f"| {r['senaryo_id']} | {r['yontem']} | `{r['uc_nokta']}` | {r['rol']} | {r['beklenen_davranis']} | "
           f"{r['gozlenen_davranis']} | {r['guvenlik_etiketi']} | {r['acik_turu']} | {r['otomatik_sonuc']} |"
           for r in satirlar]
    (GIZLI / "kontrol-raporu.md").write_text("\n".join(st) + "\n", encoding="utf-8")


def main():
    tum = []
    for uyg, tanim in T.UYGULAMALAR.items():
        kurulum_kontrolu(uyg, tanim)
        _, gt = sema_kontrolu(uyg, tanim)
        tum += [(uyg, s) for s in gt["senaryolar"]]
        fixture_kontrolu(uyg, tanim)
    kimlikler = Counter(s["scenario_id"] for _, s in tum)
    kaydet("2-şema", "senaryo kimlikleri küme genelinde tekil", all(n == 1 for n in kimlikler.values()))
    kota, rol_sayac = kota_kontrolu(tum)
    davranis = {}
    for uyg in T.UYGULAMALAR:
        davranis[uyg] = davranis_kontrolu(uyg) or {}
    statik_kontroller()
    uretim_tekrari()
    satirlar = inceleme_uret(tum, davranis)
    kaydet("8-inceleme", "45 satırlık insan inceleme tablosu üretildi; insan onayı alanları boş",
           len(satirlar) == 45 and all(r["insan_onayi"] == "" for r in satirlar))
    rapor_yaz(kota, rol_sayac, satirlar)
    kalan = [s for s in sonuclar if not s[2]]
    print(f"\n{len(sonuclar) - len(kalan)}/{len(sonuclar)} kontrol geçti")
    sys.exit(1 if kalan else 0)


if __name__ == "__main__":
    main()
