#!/usr/bin/env python3
"""H9-03 grafikleri: ``run.py`` ham çıktısından deterministik olarak üretilir (elle veri yok).

Kullanım: python e2e/h9-03/charts.py <ham_dizin> <grafik_dizini>
Gerekli: matplotlib. Renkler sabit sırayla atanır; stub (simüle) sonuçlar taramalı dolguyla gerçeklerden ayrılır.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

_spec = importlib.util.spec_from_file_location("h903_metrics", Path(__file__).with_name("metrics.py"))
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

S = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 10,
                     "axes.titleweight": "bold", "lines.linewidth": 2, "lines.markersize": 6, "legend.frameon": False})


def load(raw: Path):
    d = {"read": json.loads((raw / "okuma-ozeti.json").read_text(encoding="utf-8")),
         "runs": json.loads((raw / "analizler.json").read_text(encoding="utf-8")),
         "env": json.loads((raw / "ortam.json").read_text(encoding="utf-8"))}
    d["res"] = list(csv.DictReader(open(raw / "kaynaklar.csv", encoding="utf-8")))
    d["queue"] = list(csv.DictReader(open(raw / "kuyruk-ornekleri.csv", encoding="utf-8")))
    stub = raw / "llm-stub.json"
    d["stub"] = json.loads(stub.read_text(encoding="utf-8")) if stub.exists() else None
    return d


def footer(fig, d, extra: str = ""):
    e = d["env"]
    txt = (f"Kaynak: e2e/h9-03 ham verisi · commit {e.get('git_commit_short')} · GitHub Actions "
           f"{e['host'].get('cpu_count')} vCPU / {round((e['host'].get('mem_total_bytes') or 0) / 2**30, 1)} GiB, "
           f"aynı makinede yük üretici + hedef" + (f" · {extra}" if extra else ""))
    fig.text(0.01, 0.005, txt, fontsize=7, color=INK2, ha="left", va="bottom")


def pooled(d, prefix):
    rows = [r for r in d["read"] if r.get("rep") == "pooled" and str(r["phase"]).startswith(prefix)
            and str(r["phase"])[len(prefix):].isdigit()]
    return sorted(rows, key=lambda r: r["level"])


def chart_latency_throughput(d, out: Path):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for ax, prefix, title in ((axes[0], "R", "Okuma yükü (bekleme 0,5–1,5 sn)"),
                              (axes[1], "S", "Bekleme süresiz stres")):
        rows = pooled(d, prefix)
        x = [r["level"] for r in rows]
        for i, (key, label) in enumerate((("mean", "Ortalama"), ("p50", "Medyan (P50)"), ("p95", "P95"))):
            ax.plot(x, [r["latency_ms"][key] for r in rows], marker="o", color=S[i], label=label)
        if prefix == "R":
            sd = [r["p95_across_reps"]["sd"] or 0 for r in rows]
            ax.errorbar(x, [r["latency_ms"]["p95"] for r in rows], yerr=sd, fmt="none", ecolor=S[2], capsize=3,
                        linewidth=1)
        ax.set_xscale("log")
        ax.set_xticks(x, [str(v) for v in x])
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_xlabel("Eşzamanlı kullanıcı")
        ax.set_ylabel("Yanıt süresi (ms)")
        reps = rows[0]["reps"] if rows else 0
        ax.set_title(f"{title}\nbirleşik ham örneklem, {reps} tekrar" + ("\n(hata çubuğu: tekrarlar arası P95 SD)" if prefix == "R" else ""))
        ax.legend()
    ax = axes[2]
    for i, (prefix, label) in enumerate((("R", "Okuma yükü"), ("S", "Stres"))):
        rows = pooled(d, prefix)
        ax.plot([r["level"] for r in rows], [r["throughput_rps"] for r in rows], marker="o", color=S[i], label=label)
    ax.set_xscale("log")
    lv = sorted({r["level"] for r in pooled(d, "R") + pooled(d, "S")})
    ax.set_xticks(lv, [str(v) for v in lv])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel("Eşzamanlı kullanıcı")
    ax.set_ylabel("Throughput (istek/sn)")
    ax.set_title("Throughput\n(penceredeki istek / pencere süresi)")
    ax.legend()
    footer(fig, d)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out / "01-yanit-suresi-throughput.png", dpi=150)
    plt.close(fig)


def chart_rates(d, out: Path):
    fig, ax = plt.subplots(figsize=(9, 3.8))
    rows = [(f"R{r['level']}", r) for r in pooled(d, "R")] + [(f"S{r['level']}", r) for r in pooled(d, "S")]
    x = range(len(rows))
    w = 0.38
    ax.bar([i - w / 2 for i in x], [100 * (r["success_rate"] or 0) for _, r in rows], w - 0.02, color=S[0],
           label="HTTP 2xx başarı oranı")
    ax.bar([i + w / 2 for i in x], [100 * (r["unexpected_error_rate"] or 0) for _, r in rows], w - 0.02, color=S[7],
           label="Beklenmeyen hata oranı")
    for i, (_, r) in enumerate(rows):
        ax.text(i + w / 2, 100 * (r["unexpected_error_rate"] or 0) + 1, f"{r['unexpected']}/{r['requests']}",
                ha="center", fontsize=7, color=INK2)
    ax.set_xticks(list(x), [k for k, _ in rows])
    ax.set_ylim(0, 125)
    ax.set_yticks(range(0, 101, 20))
    ax.set_ylabel("Oran (%)")
    ax.set_xlabel("Senaryo (R = okuma yükü, S = stres) ve eşzamanlı kullanıcı")
    ax.set_title("Yük seviyelerine göre başarı ve beklenmeyen hata oranı (etiket: beklenmeyen / toplam istek)")
    ax.legend(loc="upper center", ncol=2, frameon=False)
    footer(fig, d)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(out / "02-basari-hata-oranlari.png", dpi=150)
    plt.close(fig)


SERVICES = ["backend", "worker", "postgres", "redis", "frontend", "ollama", "sandbox"]


def chart_resources(d, out: Path):
    by = {s: [r for r in d["res"] if r["service"] == s] for s in SERVICES}
    by = {s: v for s, v in by.items() if v}
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    names = list(by)
    x = range(len(names))
    w = 0.38
    cpu = {s: [float(r["cpu_pct"]) for r in v if r["cpu_pct"]] for s, v in by.items()}
    mem = {s: [int(r["mem_bytes"]) / 2**20 for r in v if r["mem_bytes"]] for s, v in by.items()}
    for ax, data, ylabel, title in ((axes[0], cpu, "CPU (% bir çekirdek; 4 çekirdek = %400)", "CPU kullanımı"),
                                    (axes[1], mem, "Bellek (MiB)", "Bellek kullanımı")):
        ax.bar([i - w / 2 for i in x], [statistics.fmean(data[s]) if data[s] else 0 for s in names], w - 0.02,
               color=S[0], label="Ortalama")
        ax.bar([i + w / 2 for i in x], [max(data[s]) if data[s] else 0 for s in names], w - 0.02, color=S[1],
               label="Tepe")
        ax.set_xticks(list(x), names)
        ax.set_ylabel(ylabel)
        ax.set_title(f"{title} — servis bazında\n(tüm deney boyunca, docker stats ~1-2 sn aralık)")
        ax.legend()
    lim = {s: next((int(r["mem_limit_bytes"]) for r in v if r["mem_limit_bytes"]), None) for s, v in by.items()}
    for i, s in enumerate(names):
        if lim.get(s):
            axes[1].plot([i - 0.4, i + 0.4], [lim[s] / 2**20] * 2, color=INK, linewidth=1, linestyle="--",
                         label="Bellek sınırı" if i == next(j for j, n in enumerate(names) if lim.get(n)) else None)
    axes[1].legend(loc="upper left")
    footer(fig, d, "sandbox: kısa ömürlü container'lardan örnek anına denk gelenler")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(out / "03-cpu-bellek.png", dpi=150)
    plt.close(fig)


def _ts(s):
    return datetime.fromisoformat(s).timestamp() if s else None


def run_durations(r):
    ex = r.get("execution") or {}
    c, st, fin = _ts(r.get("created_at")), _ts(r.get("started_at")), _ts(r.get("finished_at"))
    q, es = _ts(ex.get("queued_at")), _ts(ex.get("started_at"))
    if None in (c, st, fin, q, es):
        return None
    return {"gen_queue_s": st - c, "gen_active_s": q - st, "exec_queue_s": es - q, "exec_active_s": fin - es,
            "total_s": fin - c}


def chart_queue(d, out: Path):
    levels = sorted({r["level"] for r in d["runs"] if str(r.get("phase", "")).startswith("Q") and r.get("level")})
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    keys = [("gen_queue_s", "Üretim kuyruk bekleme"), ("exec_queue_s", "Yürütme kuyruk bekleme"),
            ("total_s", "Toplam tamamlanma")]
    for i, (k, label) in enumerate(keys):
        p50, p95 = [], []
        for lv in levels:
            vals = [v[k] for r in d["runs"] if r.get("phase") == f"Q{lv}" and (v := run_durations(r))]
            p50.append(M.percentile(vals, 50) if vals else None)
            p95.append(M.percentile(vals, 95) if vals else None)
        axes[0].plot(levels, p50, marker="o", color=S[i], label=f"{label} (P50)")
        axes[0].plot(levels, p95, marker="o", color=S[i], linestyle=":", label=f"{label} (P95)")
    axes[0].set_xscale("log")
    axes[0].set_xticks(levels, [str(v) for v in levels])
    axes[0].set_xlabel("Aynı anda başlatılan analiz (farklı kullanıcı)")
    axes[0].set_ylabel("Süre (sn)")
    axes[0].set_title("Celery kuyruk bekleme ve tamamlanma süreleri\n(RULE_BASED; worker eşzamanlılığı "
                      f"{d['env'].get('worker', {}).get('celery_concurrency')})")
    axes[0].legend(fontsize=7)
    ax = axes[1]
    for i, lv in enumerate(levels):
        rows = [q for q in d["queue"] if q["phase"] == f"Q{lv}" and q["pending_runs"] != ""]
        if not rows:
            continue
        t0 = float(rows[0]["ts"])
        ax.plot([float(q["ts"]) - t0 for q in rows], [int(q["pending_runs"]) for q in rows], color=S[i % 8],
                label=f"{lv} analiz")
    ax.set_xlabel("Patlamadan sonra geçen süre (sn)")
    ax.set_ylabel("Terminal duruma ulaşmamış analiz")
    ax.set_title("Kuyruğun boşalması (yük sonrası toparlanma)")
    ax.legend(fontsize=7)
    footer(fig, d, "zaman damgaları PostgreSQL kayıtlarından (aynı host saati)")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(out / "04-kuyruk-tamamlanma.png", dpi=150)
    plt.close(fig)


STAGES = [("ast_ms", "AST analizi"), ("static_scan_ms", "Statik güvenlik taraması"), ("generation_ms", "Test üretimi*"),
          ("persist_ms", "Kayıt (DB)"), ("prepare_ms", "Sandbox hazırlığı"), ("wall_ms", "Sandbox yürütmesi"),
          ("security_ms", "Güvenlik analizi")]


def stage_values(r):
    t, ex = r.get("timings") or {}, r.get("execution") or {}
    return {k: (t.get(k) if k in t else ex.get(k)) for k, _ in STAGES} | {"validation_ms": t.get("validation_ms"),
                                                                          "llm_ms": t.get("llm_ms")}


def chart_pipeline(d, out: Path):
    groups = [("PIPE", "Taban çizgisi (yük yok)"), ("Q50", "50 eşzamanlı analiz")]
    fig, ax = plt.subplots(figsize=(11, 3.6))
    for gi, (phase, label) in enumerate(groups):
        rows = [stage_values(r) for r in d["runs"] if r.get("phase") == phase]
        if not rows:
            continue
        left = 0
        for si, (k, name) in enumerate(STAGES):
            vals = [v[k] for v in rows if v[k] is not None]
            med = M.percentile(vals, 50) if vals else 0
            ax.barh(gi, med, left=left, color=S[si % 8], edgecolor="white", linewidth=2,
                    label=name if gi == 0 else None)
            left += med
        ax.text(left + 20, gi, f"{int(left)} ms (n={len(rows)})", va="center", fontsize=8, color=INK)
    ax.set_yticks(range(len(groups)), [g[1] for g in groups])
    ax.set_xlabel("Medyan süre (ms) — aşamalar ardışık; kuyruk bekleme hariç")
    ax.set_title("RULE_BASED analiz hattı aşama süreleri (* üretim süresi doğrulamayı içerir)")
    ax.legend(ncol=4, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.25))
    footer(fig, d)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out / "05-pipeline-asamalari.png", dpi=150)
    plt.close(fig)


def chart_methods(d, out: Path):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    real = []
    base = [stage_values(r) for r in d["runs"] if r.get("phase") == "PIPE"]
    if base:
        real.append(("RULE_BASED\n(taban, n=%d)" % len(base), base))
    for label, phase, method in (("DIRECT_LLM\nsoğuk", "LLM-cold", "DIRECT_LLM"),
                                 ("DIRECT_LLM\nsıcak", "LLM-warm", "DIRECT_LLM"),
                                 ("HYBRID\nsıcak", "LLM-warm", "HYBRID"), ("HYBRID\neşzamanlı 2", "LLM-pair", "HYBRID")):
        rows = [stage_values(r) for r in d["runs"] if r.get("phase") == phase and r.get("method") == method]
        if rows:
            real.append((f"{label} (n={len(rows)})", rows))
    ax = axes[0]
    parts = [("llm_ms", "Model çağrıları (gerçek Ollama)", S[0]), ("validation_ms", "Doğrulama", S[1]),
             ("wall_ms", "Sandbox yürütmesi", S[2])]
    for i, (label, rows) in enumerate(real):
        bottom = 0
        for k, name, col in parts:
            vals = [v[k] for v in rows if v.get(k) is not None]
            med = M.percentile(vals, 50) if vals else 0
            ax.bar(i, med / 1000, bottom=bottom, color=col, edgecolor="white", linewidth=2,
                   label=name if i == 0 else None)
            bottom += med / 1000
        ax.text(i, bottom + 0.3, f"{bottom:.1f} sn", ha="center", fontsize=7, color=INK)
    ax.set_xticks(range(len(real)), [r[0] for r in real], fontsize=7)
    ax.set_ylabel("Medyan süre (sn)")
    ax.set_title("GERÇEK ölçüm: üç yöntem\n(Ollama "
                 f"{d['env'].get('worker', {}).get('ollama_model')}, CPU)")
    ax.legend(fontsize=7)
    ax = axes[1]
    if d["stub"]:
        rows = d["stub"]["rows"]
        combos = []
        for r in rows:
            key = (r["method"], r["stub_latency_s"])
            if key not in combos:
                combos.append(key)
        for i, key in enumerate(combos):
            g = [r for r in rows if (r["method"], r["stub_latency_s"]) == key]
            med_gen = M.percentile([r["generation_ms"] for r in g], 50)
            med_val = M.percentile([r["validation_ms"] for r in g], 50)
            med_llm = M.percentile([r["llm_ms_reported"] for r in g], 50)
            other = max(0, med_gen - med_val - med_llm)
            ax.bar(i, med_llm, color="white", edgecolor=S[0], hatch="///", linewidth=1,
                   label="Stub bekleme (simüle)" if i == 1 else None)
            ax.bar(i, med_val, bottom=med_llm, color=S[1], edgecolor="white", linewidth=2,
                   label="Doğrulama" if i == 0 else None)
            ax.bar(i, other, bottom=med_llm + med_val, color=S[3], edgecolor="white", linewidth=2,
                   label="Diğer hat yükü" if i == 0 else None)
            ax.text(i, med_gen * 1.02 + 5, f"{med_gen} ms", ha="center", fontsize=7, color=INK)
        ax.set_xticks(range(len(combos)), [f"{m}\n" + ("—" if l is None else f"stub {l} sn/çağrı") for m, l in combos],
                      fontsize=7)
        ax.set_ylabel("Medyan üretim süresi (ms)")
        ax.set_title("SİMÜLE (stub; gerçek Groq/Gemini DEĞİL)\n"
                     f"üretim hattı, n={max(r['rep'] for r in rows)}/kombinasyon")
        ax.legend(fontsize=7)
    footer(fig, d, "sol ve sağ panel karşılaştırılamaz: sağdaki bekleme süresi seçilmiş bir parametredir")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(out / "06-uretim-yontemleri.png", dpi=150)
    plt.close(fig)


def chart_recovery(d, out: Path):
    fig, ax = plt.subplots(figsize=(12, 3.8))
    t0 = min(float(r["ts"]) for r in d["res"])
    for i, svc in enumerate(["backend", "worker", "postgres", "ollama"]):
        rows = [r for r in d["res"] if r["service"] == svc and r["cpu_pct"]]
        ax.plot([(float(r["ts"]) - t0) / 60 for r in rows], [float(r["cpu_pct"]) for r in rows], color=S[i],
                linewidth=1, label=svc)
    spans, cur = [], None
    for r in d["res"]:
        ph = r["phase"].split("-r")[0]
        if cur is None or cur[0] != ph:
            cur = [ph, float(r["ts"]), float(r["ts"])]
            spans.append(cur)
        cur[2] = float(r["ts"])
    ymax = ax.get_ylim()[1]
    for ph, a, b in spans:
        if ph.startswith(("IDLE", "REC", "Q50", "R50", "S50", "LLM-cold", "MIX")) and b - a > 5:
            ax.axvspan((a - t0) / 60, (b - t0) / 60, color="#f0f0f0", zorder=0)
            ax.text((a - t0) / 60, ymax * 0.97, ph, fontsize=6, color=INK2, rotation=90, va="top")
    ax.set_xlabel("Deney başlangıcından itibaren dakika")
    ax.set_ylabel("CPU (% bir çekirdek)")
    ax.set_title("Deney boyunca servis CPU kullanımı: yük aşamaları ve yük sonrası boşta/toparlanma dönemleri")
    ax.legend(fontsize=7, loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False)
    footer(fig, d)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(out / "07-toparlanma-zaman-serisi.png", dpi=150)
    plt.close(fig)


def main() -> int:
    raw, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    d = load(raw)
    for fn in (chart_latency_throughput, chart_rates, chart_resources, chart_queue, chart_pipeline, chart_methods,
               chart_recovery):
        fn(d, out)
        print("ok", fn.__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
