"""H7-04 (Issue #55) — ister gerçekleşme matrisinin doğrulanması ve türetilmiş çıktıların üretimi.

Kanonik veri yalnızca bu klasördeki CSV dosyalarıdır:

* ``ister-gerceklesme-matrisi.csv`` — 16 ana ister (İST-01…İST-16)
* ``ek-gereksinimler.csv`` / ``ek-alt-kontroller.csv`` — 10 zorunlu ek özellik grubu (EK-01…EK-10)
* ``kanit-kaydi.csv`` — kanıt kaydı (K-xx)
* ``eksiklik-listesi.csv`` — önceliklendirilmiş eksiklikler (G-xx); ``durum`` AÇIK/KAPANDI. Kapanan eksiklik silinmez,
  ``kapanis`` sütununda kapanış kanıtıyla (K-xx) tarihçede kalır (H8-06 / #63 güncellemesi).
* ``ekip-incelemesi.json`` — gerçek ekip incelemesinin durumu

Markdown tabloları, ``ozet.json`` ve ``figures/*.svg`` bu CSV'lerden ÜRETİLİR; elle düzenlenmez.

Kullanım (depo kökünden)::

    python docs/integration/h7-04/scripts/h7_04_matrix.py render   # türetilmiş dosyaları yeniden üretir
    python docs/integration/h7-04/scripts/h7_04_matrix.py check    # doğrular; türetilmiş dosyalar güncel mi?

Yalnızca standart kütüphane kullanılır; dış servis veya ağ çağrısı yoktur.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
REPO = HERE.parents[2]

STATUSES = ("TAMAMLANDI", "KISMEN TAMAMLANDI", "BAŞLANMADI", "DOĞRULANAMADI")
LEVELS = ("E0", "E1", "E2", "E3", "E4", "E5")
PRIORITIES = ("Kritik", "Yüksek", "Orta", "Düşük")
MAIN_IDS = [f"İST-{i:02d}" for i in range(1, 17)]
EK_IDS = [f"EK-{i:02d}" for i in range(1, 11)]
MAIN_COLS = ["ister_id", "ister_adi", "gereksinim_aciklamasi", "kabul_kosullari", "gerceklesme_durumu",
             "durum_gerekcesi", "kanit_seviyesi", "ilgili_ek_gereksinimler", "ilgili_haftalik_issuelar",
             "ilgili_pr_commit", "dogrulama_kanitlari", "h7_03_bulgulari", "h7_05_duzeltmeleri",
             "kalan_eksiklikler", "oncelik", "sorumlu_kisi", "hedef_hafta", "ilgili_gelecek_issue",
             "bagimliliklar", "kanit_guncelligi"]
EK_COLS = ["ek_id", "ozellik", "ust_isterler", "kabul_kosullari", "gerceklesme_durumu", "kanit_seviyesi",
           "mevcut_uygulama", "dogrulama_kanitlari", "eksik_bilesenler", "bilinen_sinirliliklar", "sorumlu_kisi",
           "hedef_hafta", "ilgili_issue"]
EVIDENCE_COLS = ["kanit_id", "ister_idler", "ek_idler", "tur", "aciklama", "yol", "kaynak_issue", "kaynak_pr",
                 "test_commit", "workflow_url", "gozlenen_sonuc", "ortam", "tarih", "guncellik", "sinirlilik"]
GAP_COLS = ["eksiklik_id", "ister_id", "ek_id", "tur", "eksik", "mevcut_davranis", "gereken_davranis", "oncelik",
            "teknik_etki", "guvenlik_etkisi", "akademik_etki", "bagimliliklar", "sonraki_adim", "gerekli_dogrulama",
            "sorumlu_kisi", "hedef_hafta", "ilgili_issue", "mvp_teslim_engeli", "durum", "kapanis"]
GAP_STATUSES = ("AÇIK", "KAPANDI")
#: Son değerlendirmenin tabanı. H7-04'ün ilk tabanı (04b235f) ve o andaki özet evidence/ altında saklanır.
EVAL_BASE = ("6167576 (main, H9-01…H9-05 birleştirmeleri ve düzeltmeler) + H9-06 PR'ı (#69); Hafta 8 tabanı 150a7f5 — "
             "bkz. evidence/ozet-hafta-8-150a7f5.json; ilk H7-04 tabanı 04b235f — "
             "bkz. evidence/ozet-h7-04-taban-04b235f.json")
STATUS_LABEL = {"TAMAMLANDI": "Tamamlandı", "KISMEN TAMAMLANDI": "Kısmen tamamlandı",
                "BAŞLANMADI": "Başlanmadı", "DOĞRULANAMADI": "Doğrulanamadı"}
STATUS_COLOR = {"TAMAMLANDI": "#0f766e", "KISMEN TAMAMLANDI": "#b45309", "BAŞLANMADI": "#6b7280",
                "DOĞRULANAMADI": "#7c3aed"}
STATUS_MARK = {"TAMAMLANDI": "✔", "KISMEN TAMAMLANDI": "◐", "BAŞLANMADI": "○", "DOĞRULANAMADI": "?"}
NAVY = "#1e2a4a"
GENERATED = "<!-- Bu dosya scripts/h7_04_matrix.py tarafından CSV'lerden üretilir; elle düzenlemeyin. -->"


def split(v: str) -> list[str]:
    return [x.strip() for x in (v or "").split("|") if x.strip() and x.strip() != "—"]


def read_csv(name: str) -> tuple[list[str], list[dict]]:
    with open(HERE / name, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        return list(r.fieldnames or []), list(r)


def load() -> dict:
    data = {}
    for key, name in (("main", "ister-gerceklesme-matrisi.csv"), ("ek", "ek-gereksinimler.csv"),
                      ("sub", "ek-alt-kontroller.csv"), ("evidence", "kanit-kaydi.csv"),
                      ("gaps", "eksiklik-listesi.csv")):
        cols, rows = read_csv(name)
        data[key + "_cols"], data[key] = cols, rows
    data["review"] = json.loads((HERE / "ekip-incelemesi.json").read_text(encoding="utf-8"))
    return data


def pct(n: int, d: int) -> str:
    """Yüzde, iki ondalık (Türkçe ondalık virgülü). Kesirle tam hesaplanır."""
    v = Fraction(n * 100, d)
    return f"{float(v):.2f}".replace(".", ",")


def distribution(rows: list[dict]) -> dict:
    c = Counter(r["gerceklesme_durumu"] for r in rows)
    n = len(rows)
    return {"payda": n, "sayilar": {s: c.get(s, 0) for s in STATUSES},
            "yuzdeler": {s: pct(c.get(s, 0), n) for s in STATUSES}}


def open_gaps(data: dict) -> list[dict]:
    return [g for g in data["gaps"] if g["durum"] == "AÇIK"]


def summary(data: dict) -> dict:
    sub = Counter(r["durum"] for r in data["sub"])
    opened = open_gaps(data)
    return {
        "degerlendirme_tabani": EVAL_BASE,
        "ana_isterler": distribution(data["main"]),
        "ek_ozellik_gruplari": distribution(data["ek"]),
        "ek_alt_kontroller": {"payda": len(data["sub"]), "sayilar": {s: sub.get(s, 0) for s in STATUSES},
                              "not": "Yalnızca bilgi amaçlı; ana ister oranına katılmaz."},
        "kanit_seviyesi_dagilimi": dict(sorted(Counter(r["kanit_seviyesi"] for r in data["main"]).items())),
        "kanit_sayisi": len(data["evidence"]),
        "eksiklik_sayisi": len(data["gaps"]),
        "acik_eksiklik_sayisi": len(opened),
        "kapanan_eksiklikler": [g["eksiklik_id"] for g in data["gaps"] if g["durum"] == "KAPANDI"],
        "eksiklik_oncelik": {p: sum(1 for g in opened if g["oncelik"] == p) for p in PRIORITIES},
        "eksiklik_oncelik_not": "Yalnızca açık eksiklikler sayılır.",
        "ekip_incelemesi": data["review"]["durum"],
    }


# ----------------------------------------------------------------------------------------------- doğrulama

def validate(data: dict) -> list[str]:
    e: list[str] = []
    if data["main_cols"] != MAIN_COLS:
        e.append(f"ana matris sütunları beklenenden farklı: {data['main_cols']}")
    if data["ek_cols"] != EK_COLS:
        e.append("ek gereksinim sütunları beklenenden farklı")
    if data["evidence_cols"] != EVIDENCE_COLS:
        e.append("kanıt kaydı sütunları beklenenden farklı")
    if data["gaps_cols"] != GAP_COLS:
        e.append("eksiklik listesi sütunları beklenenden farklı")
    ids = [r["ister_id"] for r in data["main"]]
    if ids != MAIN_IDS:
        e.append(f"ana isterler tam olarak İST-01…İST-16 (sıralı, tekil) olmalı: {ids}")
    ek_ids = [r["ek_id"] for r in data["ek"]]
    if ek_ids != EK_IDS:
        e.append(f"ek gruplar tam olarak EK-01…EK-10 olmalı: {ek_ids}")
    ev = {r["kanit_id"]: r for r in data["evidence"]}
    if len(ev) != len(data["evidence"]):
        e.append("kanıt kimlikleri tekil değil")
    gaps = {g["eksiklik_id"]: g for g in data["gaps"]}
    if len(gaps) != len(data["gaps"]):
        e.append("eksiklik kimlikleri tekil değil")

    for r in data["main"]:
        i = r["ister_id"]
        for col in MAIN_COLS:
            if not (r.get(col) or "").strip():
                e.append(f"{i}: boş sütun {col}")
        s = r["gerceklesme_durumu"]
        if s not in STATUSES:
            e.append(f"{i}: geçersiz durum {s!r}")
        if r["kanit_seviyesi"] not in LEVELS:
            e.append(f"{i}: geçersiz kanıt seviyesi {r['kanit_seviyesi']!r}")
        evs = split(r["dogrulama_kanitlari"])
        gap_ids = split(r["kalan_eksiklikler"])
        if not evs and not gap_ids:
            e.append(f"{i}: ne doğrulama kanıtı ne açık eksiklik açıklaması var")
        for k in evs:
            if k not in ev:
                e.append(f"{i}: kanıt kaydında olmayan kimlik {k}")
            elif i not in split(ev[k]["ister_idler"]):
                e.append(f"{i}: {k} kaydı bu isteri listelemiyor")
        for g in gap_ids:
            if g not in gaps:
                e.append(f"{i}: eksiklik listesinde olmayan kimlik {g}")
            elif gaps[g]["durum"] != "AÇIK":
                e.append(f"{i}: kapanmış eksiklik {g} kalan eksiklik olarak listelenemez")
        for x in split(r["ilgili_ek_gereksinimler"]):
            if x not in EK_IDS:
                e.append(f"{i}: geçersiz ek kimliği {x}")
        if s != "TAMAMLANDI":
            if not gap_ids:
                e.append(f"{i}: {s} isterin eksiklik kaydı yok")
            if r["oncelik"] not in PRIORITIES:
                e.append(f"{i}: tamamlanmamış isterin önceliği geçersiz {r['oncelik']!r}")
            if r["hedef_hafta"] in ("", "—"):
                e.append(f"{i}: tamamlanmamış isterin hedef haftası yok")
            if r["sorumlu_kisi"] in ("", "—"):
                e.append(f"{i}: tamamlanmamış isterin sorumlusu yok")
            own = [g for g in gap_ids if g in gaps and gaps[g]["ister_id"] == i and gaps[g]["durum"] == "AÇIK"]
            if not own:
                e.append(f"{i}: bu istere ait (ister_id={i}) en az bir eksiklik kaydı olmalı")

    for r in data["ek"]:
        i = r["ek_id"]
        if r["gerceklesme_durumu"] not in STATUSES:
            e.append(f"{i}: geçersiz durum")
        if r["kanit_seviyesi"] not in LEVELS:
            e.append(f"{i}: geçersiz kanıt seviyesi")
        parents = split(r["ust_isterler"])
        if not parents or any(p not in MAIN_IDS for p in parents):
            e.append(f"{i}: geçersiz üst ister {parents}")
        for p in parents:
            row = next(m for m in data["main"] if m["ister_id"] == p) if p in MAIN_IDS else None
            if row is not None and i not in split(row["ilgili_ek_gereksinimler"]) and p == parents[0]:
                e.append(f"{i}: birincil üst ister {p} bu eki listelemiyor")
        for k in split(r["dogrulama_kanitlari"]):
            if k not in ev:
                e.append(f"{i}: kanıt kaydında olmayan kimlik {k}")
        if r["gerceklesme_durumu"] != "TAMAMLANDI":
            if r["hedef_hafta"] in ("", "—") or r["sorumlu_kisi"] in ("", "—"):
                e.append(f"{i}: tamamlanmamış ek grubun hedef haftası/sorumlusu yok")
            if not any(i == g["ek_id"] and g["durum"] == "AÇIK" for g in data["gaps"]):
                e.append(f"{i}: tamamlanmamış ek grubun eksiklik kaydı yok")

    # Zorunlu ek özellik tamamlanmamışken ona bağlı ana ister TAMAMLANDI olamaz (README §3 karar kuralı).
    ek_status = {r["ek_id"]: r["gerceklesme_durumu"] for r in data["ek"]}
    for r in data["main"]:
        if r["gerceklesme_durumu"] == "TAMAMLANDI":
            open_ek = [x for x in split(r["ilgili_ek_gereksinimler"]) if ek_status.get(x) != "TAMAMLANDI"]
            if open_ek:
                e.append(f"{r['ister_id']}: tamamlanmamış bağlı ek özellik varken TAMAMLANDI: {open_ek}")
        for x in split(r["ilgili_ek_gereksinimler"]):
            ek_row = next((k for k in data["ek"] if k["ek_id"] == x), None)
            if ek_row is not None and r["ister_id"] not in split(ek_row["ust_isterler"]):
                e.append(f"{r['ister_id']}: {x} bağlı ama {x} bu isteri üst ister olarak listelemiyor")

    for s in data["sub"]:
        if s["ek_id"] not in EK_IDS or s["durum"] not in STATUSES:
            e.append(f"alt kontrol geçersiz: {s}")
    # Bir ek grubu, alt kontrollerinden biri tamamlanmamışken TAMAMLANDI olamaz.
    for r in data["ek"]:
        subs = [s["durum"] for s in data["sub"] if s["ek_id"] == r["ek_id"]]
        if r["gerceklesme_durumu"] == "TAMAMLANDI" and any(x != "TAMAMLANDI" for x in subs):
            e.append(f"{r['ek_id']}: tamamlanmamış alt kontrol varken TAMAMLANDI")

    for k, r in ev.items():
        for x in split(r["ister_idler"]):
            if x not in MAIN_IDS:
                e.append(f"{k}: geçersiz ister {x}")
        for x in split(r["ek_idler"]):
            if x not in EK_IDS:
                e.append(f"{k}: geçersiz ek {x}")
        path = REPO / r["yol"]
        if not r["yol"] or not path.exists():
            e.append(f"{k}: kanıt yolu bulunamadı: {r['yol']}")
        url = r["workflow_url"]
        if url and not re.fullmatch(r"https://github\.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-"
                                    r"Guvenlik-Analizi/actions/runs/\d+", url):
            e.append(f"{k}: geçersiz iş akışı bağlantısı")
        if r["test_commit"] not in ("—", "") and not re.fullmatch(r"[0-9a-f]{7,40}", r["test_commit"]):
            e.append(f"{k}: geçersiz commit {r['test_commit']!r}")

    for g in data["gaps"]:
        if g["ister_id"] not in MAIN_IDS + ["—"]:
            e.append(f"{g['eksiklik_id']}: geçersiz ister")
        if g["ek_id"] and g["ek_id"] not in EK_IDS:
            e.append(f"{g['eksiklik_id']}: geçersiz ek")
        if g["oncelik"] not in PRIORITIES:
            e.append(f"{g['eksiklik_id']}: geçersiz öncelik")
        for col in ("sorumlu_kisi", "hedef_hafta", "sonraki_adim", "gerekli_dogrulama"):
            if not g[col].strip():
                e.append(f"{g['eksiklik_id']}: boş {col}")
        if g["durum"] not in GAP_STATUSES:
            e.append(f"{g['eksiklik_id']}: geçersiz durum {g['durum']!r}")
        closing = re.findall(r"K-\d+", g["kapanis"])
        if g["durum"] == "KAPANDI" and not closing:
            e.append(f"{g['eksiklik_id']}: kapanan eksiklik kapanış kanıtı (K-xx) göstermeli")
        if g["durum"] == "AÇIK" and g["kapanis"] not in ("", "—"):
            e.append(f"{g['eksiklik_id']}: açık eksikliğin kapanış kaydı olamaz")
        for k in closing:
            if k not in ev:
                e.append(f"{g['eksiklik_id']}: kanıt kaydında olmayan kapanış kanıtı {k}")

    # Dağılım ve yüzdeler: dört sayı 16'ya, dört yüzde (yuvarlama payıyla) 100'e eşit.
    d = distribution(data["main"])
    if sum(d["sayilar"].values()) != 16:
        e.append("ana ister durum sayıları 16 etmiyor")
    total = sum(Fraction(d["sayilar"][s] * 100, 16) for s in STATUSES)
    if total != 100:
        e.append("ana ister yüzdeleri 100 etmiyor")

    # İnsan incelemesi uydurulamaz: TAMAMLANDI ise gerçek PR incelemesi bağlantısı ve inceleyen gerekir.
    rv = data["review"]
    if rv.get("durum") not in ("BEKLİYOR", "TAMAMLANDI"):
        e.append("ekip incelemesi durumu BEKLİYOR veya TAMAMLANDI olmalı")
    if rv.get("durum") == "TAMAMLANDI":
        links = rv.get("kanit_baglantilari") or []
        if not links or not all(re.match(r"https://github\.com/.+/pull/\d+#pullrequestreview-\d+", x) for x in links):
            e.append("ekip incelemesi TAMAMLANDI ise gerçek PR inceleme bağlantıları zorunludur")
        if "mervecaloglu" not in (rv.get("inceleyenler") or []):
            e.append("ekip incelemesi TAMAMLANDI ise mervecaloglu'nun incelemesi gereklidir")
    trace = (HERE / "izlenebilirlik.md").read_text(encoding="utf-8")
    ac11 = next((ln for ln in trace.splitlines() if ln.startswith("| AC11")), "")
    if rv.get("durum") != "TAMAMLANDI" and "Bekliyor" not in ac11:
        e.append("ekip incelemesi beklenirken izlenebilirlik.md AC11 'Bekliyor' olmalı")
    return e


# ----------------------------------------------------------------------------------------------- üretim

def md_cell(s: str) -> str:
    return (s or "").replace("|", "·").replace("\n", " ")


def links(ids: str) -> str:
    return ", ".join(split(ids)) or "—"


def render_main(data: dict) -> str:
    d = distribution(data["main"])
    out = [GENERATED, "", "# H7-04 — 16 Ana İsterin Gerçekleşme Tablosu (Issue #55)", "",
           "Kanonik veri: [ister-gerceklesme-matrisi.csv](ister-gerceklesme-matrisi.csv). Durum ve kanıt seviyesi "
           "tanımları: [README.md](README.md#3-yöntem). Kanıt kimlikleri (K-xx): [kanit-kaydi.csv](kanit-kaydi.csv). "
           "Eksiklik kimlikleri (G-xx): [eksiklik-listesi.md](eksiklik-listesi.md).", "",
           "## 1. Dağılım (payda = 16)", "", "| Durum | Sayı | Oran |", "|---|---|---|"]
    for s in STATUSES:
        out.append(f"| {STATUS_LABEL[s]} | {d['sayilar'][s]} | %{d['yuzdeler'][s]} |")
    out += ["", "Kısmen tamamlanan isterler tamamlanmış sayılmaz; kesirli ağırlık kullanılmaz.", "",
            "![Ana ister durum dağılımı](figures/ana-ister-durumu.svg)", "",
            "## 2. Genel görünüm", "",
            "| İster | Ad | Durum | Kanıt | Ek gereksinim | Ana kanıt | Kalan eksiklik | Öncelik | Hedef hafta |",
            "|---|---|---|---|---|---|---|---|---|"]
    for r in data["main"]:
        s = r["gerceklesme_durumu"]
        out.append(f"| {r['ister_id']} | {r['ister_adi']} | {STATUS_MARK[s]} {STATUS_LABEL[s]} | {r['kanit_seviyesi']} | "
                   f"{links(r['ilgili_ek_gereksinimler'])} | {links(r['dogrulama_kanitlari'])} | "
                   f"{links(r['kalan_eksiklikler'])} | {r['oncelik']} | {r['hedef_hafta']} |")
    out += ["", "![İster × kanıt seviyesi](figures/ister-kanit-seviyesi.svg)", "", "## 3. İster kartları", ""]
    for r in data["main"]:
        s = r["gerceklesme_durumu"]
        out += [f"### {r['ister_id']} — {r['ister_adi']}", "",
                f"**Durum:** {STATUS_MARK[s]} {STATUS_LABEL[s]} · **Kanıt seviyesi:** {r['kanit_seviyesi']} · "
                f"**Kanıt güncelliği:** {r['kanit_guncelligi']}", "",
                f"**Açıklama (orijinal issue):** {r['gereksinim_aciklamasi']}", "", "**Kabul koşulları (orijinal issue):**", ""]
        out += [f"- {c}" for c in split(r["kabul_kosullari"])]
        out += ["", f"**Durum gerekçesi:** {r['durum_gerekcesi']}", "",
                "| Alan | Değer |", "|---|---|",
                f"| İlgili ek gereksinimler | {links(r['ilgili_ek_gereksinimler'])} |",
                f"| Haftalık issue'lar | {links(r['ilgili_haftalik_issuelar'])} |",
                f"| PR | {links(r['ilgili_pr_commit'])} |",
                f"| Doğrulama kanıtı | {links(r['dogrulama_kanitlari'])} |",
                f"| H7-03 bulguları | {md_cell(r['h7_03_bulgulari'])} |",
                f"| H7-05 düzeltmeleri | {md_cell(r['h7_05_duzeltmeleri'])} |",
                f"| Kalan eksiklikler | {links(r['kalan_eksiklikler'])} |",
                f"| Öncelik / hedef hafta | {r['oncelik']} / {r['hedef_hafta']} |",
                f"| Sorumlu | {md_cell(r['sorumlu_kisi'])} |",
                f"| İlgili gelecek issue | {md_cell(r['ilgili_gelecek_issue'])} |",
                f"| Bağımlılıklar | {links(r['bagimliliklar'])} |", ""]
    return "\n".join(out) + "\n"


def render_ek(data: dict) -> str:
    d = distribution(data["ek"])
    out = [GENERATED, "", "# H7-04 — Zorunlu Ek Özellikler (EK-01…EK-10)", "",
           "Kanonik veri: [ek-gereksinimler.csv](ek-gereksinimler.csv), [ek-alt-kontroller.csv](ek-alt-kontroller.csv). "
           "Ek gruplar ana ister paydasına (16) **katılmaz**; ayrı hesaplanır.", "",
           "## 1. Dağılım (payda = 10)", "", "| Durum | Sayı | Oran |", "|---|---|---|"]
    for s in STATUSES:
        out.append(f"| {STATUS_LABEL[s]} | {d['sayilar'][s]} | %{d['yuzdeler'][s]} |")
    out += ["", "![Ek özellik durum dağılımı](figures/ek-ozellik-durumu.svg)", "", "## 2. Gruplar", "",
            "| EK | Özellik | Üst ister | Durum | Kanıt | Doğrulama | Eksik bileşen | Sorumlu / hafta |",
            "|---|---|---|---|---|---|---|---|"]
    for r in data["ek"]:
        s = r["gerceklesme_durumu"]
        out.append(f"| {r['ek_id']} | {r['ozellik']} | {links(r['ust_isterler'])} | {STATUS_MARK[s]} {STATUS_LABEL[s]} | "
                   f"{r['kanit_seviyesi']} | {links(r['dogrulama_kanitlari'])} | {md_cell(r['eksik_bilesenler']) or '—'} | "
                   f"{md_cell(r['sorumlu_kisi'])} / {r['hedef_hafta']} |")
    out += ["", "## 3. Ayrıntılar ve alt kontroller", ""]
    for r in data["ek"]:
        s = r["gerceklesme_durumu"]
        out += [f"### {r['ek_id']} — {r['ozellik']}", "",
                f"**Durum:** {STATUS_MARK[s]} {STATUS_LABEL[s]} · **Kanıt:** {r['kanit_seviyesi']} · "
                f"**Üst ister:** {links(r['ust_isterler'])} · **İlgili issue:** {md_cell(r['ilgili_issue'])}", "",
                f"- **Kabul koşulları:** {r['kabul_kosullari']}",
                f"- **Mevcut uygulama:** {r['mevcut_uygulama']}",
                f"- **Eksik bileşenler:** {r['eksik_bilesenler'] or '—'}",
                f"- **Bilinen sınırlılıklar:** {r['bilinen_sinirliliklar'] or '—'}", ""]
        subs = [x for x in data["sub"] if x["ek_id"] == r["ek_id"]]
        if subs:
            out += ["| Alt kontrol | Durum | Kanıt | Not |", "|---|---|---|---|"]
            out += [f"| {x['alt_kontrol']} | {STATUS_MARK[x['durum']]} {STATUS_LABEL[x['durum']]} | {links(x['kanit'])} | "
                    f"{md_cell(x['not']) or '—'} |" for x in subs]
            out.append("")
    return "\n".join(out) + "\n"


def render_gaps(data: dict) -> str:
    opened = open_gaps(data)
    closed = [g for g in data["gaps"] if g["durum"] == "KAPANDI"]
    out = [GENERATED, "", "# H7-04 — Önceliklendirilmiş Eksiklik Listesi", "",
           "Kanonik veri: [eksiklik-listesi.csv](eksiklik-listesi.csv). Öncelik: Kritik > Yüksek > Orta > Düşük. "
           "Hiçbir eksiklik H7-06 MVP teslimini engellemez; ancak tamamlanmamış özellikler demoda tamamlanmış gibi "
           "gösterilmemelidir. Kapanan eksiklikler silinmez; kapanış kanıtıyla ayrı tabloda tutulur.", "",
           f"Açık: **{len(opened)}** · Kapanan: **{len(closed)}** (toplam {len(data['gaps'])}).", "",
           "![Açık eksiklikler: hedef hafta ve öncelik](figures/eksiklikler-hafta-oncelik.svg)", "",
           "## Açık eksiklikler", "",
           "| ID | İster / EK | Tür | Eksik | Öncelik | Sorumlu | Hedef | Issue | Teslim engeli |",
           "|---|---|---|---|---|---|---|---|---|"]
    order = {p: i for i, p in enumerate(PRIORITIES)}
    for g in sorted(opened, key=lambda g: (order[g["oncelik"]], g["eksiklik_id"])):
        out.append(f"| {g['eksiklik_id']} | {g['ister_id']}{' / ' + g['ek_id'] if g['ek_id'] else ''} | {g['tur']} | "
                   f"{md_cell(g['eksik'])} | {g['oncelik']} | {md_cell(g['sorumlu_kisi'])} | {g['hedef_hafta']} | "
                   f"{md_cell(g['ilgili_issue'])} | {md_cell(g['mvp_teslim_engeli'])} |")
    out += ["", "## Kapanan eksiklikler", "", "| ID | İster / EK | Eksik | Kapanış (kanıt) |", "|---|---|---|---|"]
    for g in closed:
        out.append(f"| {g['eksiklik_id']} | {g['ister_id']}{' / ' + g['ek_id'] if g['ek_id'] else ''} | "
                   f"{md_cell(g['eksik'])} | {md_cell(g['kapanis'])} |")
    if not closed:
        out.append("| — | — | — | — |")
    out += ["", "## Ayrıntılar", ""]
    for g in data["gaps"]:
        out += [f"### {g['eksiklik_id']} — {g['eksik']}", "",
                "| Alan | Değer |", "|---|---|",
                f"| Durum | {'Kapandı — ' + md_cell(g['kapanis']) if g['durum'] == 'KAPANDI' else 'Açık'} |",
                f"| Mevcut davranış | {md_cell(g['mevcut_davranis'])} |",
                f"| Gereken davranış | {md_cell(g['gereken_davranis'])} |",
                f"| Teknik / güvenlik / akademik etki | {md_cell(g['teknik_etki'])} / {md_cell(g['guvenlik_etkisi'])} / "
                f"{md_cell(g['akademik_etki'])} |",
                f"| Bağımlılıklar | {md_cell(g['bagimliliklar'])} |",
                f"| Sonraki adım | {md_cell(g['sonraki_adim'])} |",
                f"| Gerekli doğrulama | {md_cell(g['gerekli_dogrulama'])} |", ""]
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------------------------------- SVG

def _svg(w: int, h: int, body: list[str], title: str) -> str:
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
                      f'role="img" aria-label="{title}" font-family="Segoe UI, Arial, sans-serif">',
                      f"<title>{title}</title>", f'<rect width="{w}" height="{h}" fill="#ffffff"/>',
                      f'<text x="16" y="26" font-size="15" font-weight="600" fill="{NAVY}">{title}</text>', *body, "</svg>"]) + "\n"


def svg_distribution(dist: dict, title: str) -> str:
    n = dist["payda"]
    w, x0, bw, rowh = 640, 190, 360, 34
    body = []
    for i, s in enumerate(STATUSES):
        y = 50 + i * rowh
        c = dist["sayilar"][s]
        bar = round(bw * c / n)
        body.append(f'<text x="16" y="{y + 17}" font-size="13" fill="{NAVY}">{STATUS_MARK[s]} {STATUS_LABEL[s]}</text>')
        body.append(f'<rect x="{x0}" y="{y + 4}" width="{bw}" height="18" fill="#f1f5f9" stroke="#cbd5e1"/>')
        if bar:
            body.append(f'<rect x="{x0}" y="{y + 4}" width="{bar}" height="18" fill="{STATUS_COLOR[s]}"/>')
        body.append(f'<text x="{x0 + bw + 10}" y="{y + 17}" font-size="13" fill="{NAVY}">{c}/{n} (%{dist["yuzdeler"][s]})</text>')
    return _svg(w, 50 + 4 * rowh + 10, body, title)


def svg_levels(rows: list[dict]) -> str:
    w, x0, cw, rh = 700, 250, 70, 22
    body = [f'<text x="{x0 + i * cw + cw // 2}" y="48" font-size="12" text-anchor="middle" fill="{NAVY}">{lv}</text>'
            for i, lv in enumerate(LEVELS)]
    for j, r in enumerate(rows):
        y = 56 + j * rh
        s = r["gerceklesme_durumu"]
        body.append(f'<text x="16" y="{y + 15}" font-size="12" fill="{NAVY}">{r["ister_id"]} {r["ister_adi"][:22]}</text>')
        for i, lv in enumerate(LEVELS):
            x = x0 + i * cw
            body.append(f'<rect x="{x + 2}" y="{y + 2}" width="{cw - 4}" height="{rh - 4}" fill="#f8fafc" stroke="#e2e8f0"/>')
            if r["kanit_seviyesi"] == lv:
                body.append(f'<rect x="{x + 2}" y="{y + 2}" width="{cw - 4}" height="{rh - 4}" fill="{STATUS_COLOR[s]}"/>')
                body.append(f'<text x="{x + cw // 2}" y="{y + 15}" font-size="11" text-anchor="middle" fill="#ffffff">'
                            f'{STATUS_MARK[s]}</text>')
    y = 56 + len(rows) * rh + 18
    legend = "  ".join(f"{STATUS_MARK[s]} {STATUS_LABEL[s]}" for s in STATUSES)
    body.append(f'<text x="16" y="{y}" font-size="12" fill="{NAVY}">Hücre: isterin kanıt seviyesi · {legend}</text>')
    return _svg(w, y + 14, body, "İster × kanıt seviyesi (E0–E5)")


def svg_gaps(gaps: list[dict]) -> str:
    weeks = sorted({g["hedef_hafta"] for g in gaps}, key=lambda s: [int(x) for x in re.findall(r"\d+", s)] or [99])
    colors = {"Kritik": "#991b1b", "Yüksek": "#b45309", "Orta": "#0f766e", "Düşük": "#64748b"}
    w, x0, unit, rh = 720, 130, 36, 34
    body = []
    for j, wk in enumerate(weeks):
        y = 50 + j * rh
        body.append(f'<text x="16" y="{y + 18}" font-size="13" fill="{NAVY}">{wk}</text>')
        x = x0
        for p in PRIORITIES:
            for g in [g for g in gaps if g["hedef_hafta"] == wk and g["oncelik"] == p]:
                body.append(f'<rect x="{x}" y="{y + 4}" width="{unit - 4}" height="20" fill="{colors[p]}"/>')
                body.append(f'<text x="{x + (unit - 4) // 2}" y="{y + 18}" font-size="10" text-anchor="middle" '
                            f'fill="#ffffff">{g["eksiklik_id"]}</text>')
                x += unit
    y = 50 + len(weeks) * rh + 14
    legend = " · ".join(f"{p}: {sum(1 for g in gaps if g['oncelik'] == p)}" for p in PRIORITIES)
    body.append(f'<text x="16" y="{y}" font-size="12" fill="{NAVY}">Renk = öncelik (Kritik koyu kırmızı, Yüksek amber, '
                f'Orta teal, Düşük gri) · {legend}</text>')
    return _svg(w, y + 14, body, "Açık eksiklikler — hedef hafta ve öncelik")


def outputs(data: dict) -> dict[Path, str]:
    s = summary(data)
    return {
        HERE / "ister-gerceklesme-tablosu.md": render_main(data),
        HERE / "ek-gereksinimler.md": render_ek(data),
        HERE / "eksiklik-listesi.md": render_gaps(data),
        HERE / "ozet.json": json.dumps(s, ensure_ascii=False, indent=2) + "\n",
        HERE / "figures/ana-ister-durumu.svg": svg_distribution(s["ana_isterler"], "Ana isterler — gerçekleşme durumu (payda 16)"),
        HERE / "figures/ek-ozellik-durumu.svg": svg_distribution(s["ek_ozellik_gruplari"], "Zorunlu ek özellikler — durum (payda 10)"),
        HERE / "figures/ister-kanit-seviyesi.svg": svg_levels(data["main"]),
        HERE / "figures/eksiklikler-hafta-oncelik.svg": svg_gaps(open_gaps(data)),
    }


def stale(data: dict) -> list[str]:
    return [str(p.relative_to(REPO)) for p, text in outputs(data).items()
            if not p.exists() or p.read_text(encoding="utf-8") != text]


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "check"
    data = load()
    errors = validate(data)
    if cmd == "render":
        for p, text in outputs(data).items():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8", newline="\n")
    else:
        errors += [f"türetilmiş dosya güncel değil: {p}" for p in stale(data)]
    for x in errors:
        print("HATA:", x)
    s = summary(data)
    print(json.dumps({"ana": s["ana_isterler"]["sayilar"], "ek": s["ek_ozellik_gruplari"]["sayilar"],
                      "hata": len(errors)}, ensure_ascii=False))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
