"""H9-06 / #69 — metrik hesaplama, hedef karşılaştırması, tablolar ve grafikler.

Kullanım (repo kökünden): ``python docs/testing/h9-06/araclar/metrikler.py``

Girdi: ``ham/kanonik-sonuclar.json`` (kanonik kaynaklardan koşu kimliği ve commit ile aktarılmış sayımlar) ve
``ham/test-sayilari.json`` (CI günlüklerinden ``ci_test_sayilari.py`` ile). Çıktı: ``tablolar.md`` ve
``grafikler/*.png``.

* Precision, Recall, F1 sayımlardan (TP/FP/FN) yeniden hesaplanır; kaynaktaki yuvarlanmış değerden 0,0006'dan fazla
  sapan satır varsa betik hata verir (aktarım hatası yakalanır).
* "Denenmemiş" senaryolar TN/FN sayılmaz; ayrı sütundadır. Payda veya ground truth değiştirilmez.
* Hedefler (F1 ≥ 0,80, ilk geçiş ≥ %70) yalnızca karşılaştırılır; bağımsız nihai küme olmadığından sonuç
  "geliştirme verisinde" diye etiketlenir ve kabul kriteri karşılanmış sayılmaz.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HAM = ROOT / "ham"

# Doğrulanmış varsayılan kategorik palet (dataviz referansı), ilk üç dilim: mavi, turuncu, aqua.
BLUE, ORANGE, AQUA, GRAY, INK, INK2 = "#257de0", "#f47230", "#00b894", "#9c9c9c", "#191919", "#666666"


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def fmt(x: float | None, nd: int = 3) -> str:
    return "—" if x is None else f"{x:.{nd}f}".replace(".", ",")


def security_rows(data: dict) -> list[dict]:
    sec = data["guvenlik_senaryo"]
    out = []
    for row in sec["satirlar"]:
        p, r, f = prf(row["TP"], row["FP"], row["FN"])
        if abs(round(f, 3) - row["f1_kaynak"]) > 0.0006:
            raise SystemExit(f"F1 aktarım uyuşmazlığı: {row['yontem']} hesap {f:.4f} kaynak {row['f1_kaynak']}")
        out.append({**row, "precision": p, "recall": r, "f1": f,
                    "mutasyon": row["mutasyon_olduren"] / sec["mutant_sayisi"],
                    "degerlendirilen": row["TP"] + row["FP"] + row["FN"] + row["TN"]})
    return out


def tables(data: dict, sec: list[dict], counts: dict | None) -> str:
    hedef = data["hedefler"]
    L = ["# H9-06 tablolar (betikle üretildi: `araclar/metrikler.py`)", "",
         "**Veri türü: geliştirme verisi.** Bağımsız nihai değerlendirme yapılmadı; hedef karşılaştırmaları kabul "
         "kriteri kanıtı değildir (README §6).", "",
         "## 1. Güvenlik tespiti: senaryo düzeyi (1.5B, 64 mutant, `scenario_score_v2`)", "",
         "| Yöntem | Koşu | TP | FP | FN | TN | Denenmemiş | Precision | Recall | F1 | F1 ≥ 0,80 | Mutasyon skoru |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|"]
    for r in sec:
        L.append(f"| {r['yontem']} | {r['kosu']} (`{r['commit']}`) | {r['TP']} | {r['FP']} | {r['FN']} | {r['TN']} | "
                 f"{r['denenmemis']} | {fmt(r['precision'])} | {fmt(r['recall'])} | **{fmt(r['f1'])}** | "
                 f"{'evet (geliştirme)' if r['f1'] >= hedef['senaryo_f1'] else 'hayır'} | "
                 f"{r['mutasyon_olduren']}/{data['guvenlik_senaryo']['mutant_sayisi']} = {fmt(r['mutasyon'])} |")
    L += ["", "## 2. Üretim kalitesi: ilk geçiş ve düzeltme sonrası (payda: tüm planlı senaryolar)", "",
          "| Yöntem | Model | Koşu | Planlı | İlk geçiş çalıştırılabilir | ≥ %70 | Düzeltme sonrası | Senaryo doğruluğu | Yanlış | Yedek |",
          "|---|---|---|---:|---:|---|---:|---:|---:|---:|"]
    for r in data["uretim_kalitesi"]["satirlar"]:
        L.append(f"| {r['yontem']} | {r['model']} | {r['kosu']} (`{r['commit']}`) | {r['planli']} | {fmt(r['ilk_gecis'])} | "
                 f"{'evet (geliştirme)' if r['ilk_gecis'] >= hedef['ilk_gecis_calistirilabilirlik'] else 'hayır'} | "
                 f"{fmt(r['onarim_sonrasi'])} | {fmt(r['dogruluk'])} | {r['yanlis']} | {r.get('yedek', '—')} |")
    L += ["", "## 3. İlk geçiş ayrıntısı (gerçek koşular, test düzeyi)", "",
          "| Kaynak | Yöntem | Sağlayıcı | Üretilen | Sözdizimi geçerli | İlk geçişte VALID | Oran | Düzeltme/ikame sonrası VALID | İkame | Yürütülen | PASS | FAIL (geçerli assertion) | ERROR |",
          "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in data["ilk_gecis_ayrintili"]["satirlar"]:
        L.append(f"| {r['kaynak']} | {r['yontem']} | {r['saglayici']} | {r['uretilen']} | {r.get('sozdizimi_gecerli', '—')} | "
                 f"{r['ilk_gecis_gecerli']} | {fmt(r['ilk_gecis_gecerli'] / r['uretilen'])} | {r['duzeltme_sonrasi_gecerli']} | "
                 f"{r['ikame']} | {r['yurutulen']} | {r['pass']} | {r['fail']} | {r['error']} |")
    L += ["", "## 4. Tarihsel karşılaştırma (farklı kümeler; eşdeğer deney değil)", "",
          "| Hafta | Küme | Yöntem | F1 | İlk geçiş | Kaynak |", "|---|---|---|---:|---:|---|"]
    for h in data["tarihsel"]["satirlar"]:
        for y, v in h["yontemler"].items():
            L.append(f"| {h['hafta']} | {h['kume']} | {y} | {fmt(v.get('f1'))} | {fmt(v.get('ilk_gecis'))} | `{h['kaynak']}` |")
    if counts:
        L += ["", "## 5. Test sayıları (CI günlükleri; her test tek kategoride)", "",
              "| Kategori | Kaynak | Toplanan | PASS | FAIL | ERROR | SKIPPED | Koşu |", "|---|---|---:|---:|---:|---:|---:|---|"]
        for c in counts["kategoriler"]:
            L.append(f"| {c['kategori']} | {c['kaynak']} | {c.get('toplam', '—')} | {c.get('passed', '—')} | "
                     f"{c.get('failed', 0)} | {c.get('errors', 0)} | {c.get('skipped', 0)} | {c['kosu']} |")
    gpath = HAM / "hafta9-ci-gecmisi.json"
    if gpath.exists():
        g = json.loads(gpath.read_text(encoding="utf-8"))
        cats = list(dict.fromkeys(k for a in g["asamalar"] for k in a["kategoriler"]))
        L += ["", "## 6. Hafta 9 boyunca test sayıları (PR başı koşuları; artış = önceki aşamaya göre fark)", "",
              "| Aşama | Commit | Koşu | " + " | ".join(cats) + " |", "|---|---|---|" + "---:|" * len(cats)]
        prev: dict = {}
        for a in g["asamalar"]:
            cells = []
            for c in cats:
                v = a["kategoriler"].get(c)
                if v is None:
                    cells.append("—")
                    continue
                d = v["toplam"] - prev[c] if c in prev else None
                cells.append(f"{v['toplam']}" + (f" ({d:+d})" if d else "") + (f"; {v['skipped']} atlandı" if v.get("skipped") else ""))
                prev[c] = v["toplam"]
            L.append(f"| {a['asama']} | `{a['commit']}` | {a['kosu']} | " + " | ".join(cells) + " |")
    return "\n".join(L) + "\n"


def charts(data: dict, sec: list[dict], counts: dict | None) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRAY,
                         "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
    out_dir = ROOT / "grafikler"
    out_dir.mkdir(exist_ok=True)
    written = []

    def bars(ax, labels, values, target, title, note):
        y = range(len(labels))
        ax.barh(list(y), values, color=BLUE, height=0.5)
        for i, v in enumerate(values):
            ax.text(v + 0.01, i, fmt(v), va="center", color=INK, fontsize=9)
        ax.axvline(target, color=ORANGE, lw=2, ls="--")
        ax.set_yticks(list(y), labels)
        ax.set_ylim(len(labels) - 0.5, -0.9)
        ax.text(target, -0.6, f" hedef {fmt(target, 2)}", color=INK2, fontsize=9, va="center")
        ax.set_xlim(0, 1.08)
        ax.set_title(title, loc="left", color=INK, fontsize=11)
        ax.text(0, -0.18, note, transform=ax.transAxes, color=INK2, fontsize=8)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.grid(axis="x", color="#e5e5e5", lw=0.8)
        ax.set_axisbelow(True)

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), constrained_layout=True)
    bars(axes[0], [r["yontem"] for r in sec], [r["f1"] for r in sec], data["hedefler"]["senaryo_f1"],
         "Senaryo F1 (geliştirme verisi)", "1.5B, 64 mutant; direct-v2'de 23, bilimselde 18 senaryo denenmemiş")
    q = [r for r in data["uretim_kalitesi"]["satirlar"] if r["model"] in ("—", "qwen2.5-coder:1.5b")]
    bars(axes[1], [r["yontem"] for r in q], [r["ilk_gecis"] for r in q], data["hedefler"]["ilk_gecis_calistirilabilirlik"],
         "İlk geçiş çalıştırılabilirlik (geliştirme verisi)", "99 planlı senaryo; 4 ürün atlaması paydada")
    p = out_dir / "01-hedef-karsilastirma.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    written.append(p.name)

    if counts:
        cats = [c for c in counts["kategoriler"] if isinstance(c.get("passed"), int)]
        fig, ax = plt.subplots(figsize=(11, 0.5 * len(cats) + 1.6), constrained_layout=True)
        y = list(range(len(cats)))
        passed = [c["passed"] for c in cats]
        skipped = [c.get("skipped", 0) for c in cats]
        failed = [c.get("failed", 0) + c.get("errors", 0) for c in cats]
        ax.barh(y, passed, color=BLUE, height=0.55, label="PASS")
        ax.barh(y, skipped, left=passed, color=GRAY, height=0.55, label="SKIPPED")
        ax.barh(y, failed, left=[a + b for a, b in zip(passed, skipped)], color=ORANGE, height=0.55, label="FAIL/ERROR")
        for i, c in enumerate(cats):
            ax.text((passed[i] + skipped[i] + failed[i]) * 1.12, i,
                    f"{c['passed']} PASS" + (f" · {c['skipped']} SKIP" if c.get("skipped") else ""), va="center",
                    color=INK, fontsize=8)
        unit = lambda c: " — adım" if c["kategori"].startswith("Uçtan uca") else " — test"
        ax.set_yticks(y, [c["kategori"] + unit(c) for c in cats])
        ax.invert_yaxis()
        ax.set_xscale("log")
        ax.set_xlim(1, max(passed) * 12)
        ax.set_title("Son main CI sonuçları (log eksen; test ve adım ayrı birim)", loc="left", color=INK, fontsize=11)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, frameon=False, fontsize=8)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        p = out_dir / "02-test-sonuclari.png"
        fig.savefig(p, dpi=150)
        plt.close(fig)
        written.append(p.name)
    return written


def main() -> int:
    data = json.loads((HAM / "kanonik-sonuclar.json").read_text(encoding="utf-8"))
    cpath = HAM / "test-sayilari.json"
    counts = json.loads(cpath.read_text(encoding="utf-8")) if cpath.exists() else None
    sec = security_rows(data)
    (ROOT / "tablolar.md").write_text(tables(data, sec, counts), encoding="utf-8", newline="\n")
    names = charts(data, sec, counts) if "--grafiksiz" not in sys.argv else []
    print("tablolar.md yazıldı; grafikler:", ", ".join(names) or "yok")
    for r in sec:
        print(f"{r['yontem']}: P={r['precision']:.3f} R={r['recall']:.3f} F1={r['f1']:.3f} mutasyon={r['mutasyon']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
