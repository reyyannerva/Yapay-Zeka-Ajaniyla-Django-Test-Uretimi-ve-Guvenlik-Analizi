"""H9-03 / #66 — ham veriden rapor tabloları (Markdown). El ile sayı aktarımı yapılmaz.

Kullanım: ``python docs/testing/h9-03/araclar/report_tables.py <ham-dizin> > tablolar.md``

Bütün yüzdelikler ham örneklerden (en yakın sıra yöntemi; ``metrics.percentile``) hesaplanır; birleşik P95 hiçbir
yerde tekrar P95'lerinin ortalaması değildir.
"""
import csv
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "e2e" / "h9-03"))  # metrics.py
import metrics as M  # noqa: E402

SERVICES = ["backend", "worker", "postgres", "redis", "frontend", "ollama", "sandbox", "sandbox-gate", "socket-proxy"]


def _ts(iso):
    return datetime.fromisoformat(iso).timestamp() if iso else None


def _f(v, nd=1):
    return "—" if v is None else (f"{v:.{nd}f}" if isinstance(v, float) else str(v))


def _p(vals, q):
    vals = [v for v in vals if v is not None]
    return M.percentile(vals, q) if vals else None


def read_tables(d):
    rows = json.loads((d / "okuma-ozeti.json").read_text(encoding="utf-8"))
    out = ["| Senaryo | Tekrar | İstek | Throughput (istek/sn) | Ortalama | P50 | P95 | P99 | Min | Max | "
           "Başarı | Beklenmeyen | 429 | 5xx | Zaman aşımı | Bağlantı hatası |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["phase"][0] in "RS" and r["rep"] == "pooled" or r["phase"].startswith("MIX"):
            lat = r["latency_ms"]
            out.append(f"| {r['phase']} | {r['rep']} | {r['requests']} | {r['throughput_rps']} | {lat['mean']} | "
                       f"{lat['p50']} | {lat['p95']} | {_f(lat['p99'], 2)} | {lat['min']} | {lat['max']} | "
                       f"{r['success_rate'] * 100:.2f}% | {r['unexpected']} | {r['http_429']} | {r['http_5xx']} | "
                       f"{r['timeouts']} | {r['connection_errors']} |")
    var = ["| Senaryo | Tekrar P95 değerleri (ms) | Tekrarlar arası P95 SD (ms) | Tekrar throughput |", "|---|---|---|---|"]
    by = {}
    for r in rows:
        if r["phase"][0] == "R" and r["rep"] != "pooled":
            by.setdefault(r["phase"], []).append(r)
    for ph, rs in by.items():
        p95 = [x["latency_ms"]["p95"] for x in rs]
        var.append(f"| {ph} | {', '.join(str(v) for v in p95)} | {statistics.stdev(p95):.2f} | "
                   f"{', '.join(str(x['throughput_rps']) for x in rs)} |" if len(p95) > 1 else f"| {ph} | {p95} | — | — |")
    return "\n".join(out), "\n".join(var)


def runs(d):
    return json.loads((d / "analizler.json").read_text(encoding="utf-8"))


def queue_table(d):
    rs = runs(d)
    out = ["| Seviye | Koşu | COMPLETED | Üretim kuyruk bekleme P50/P95 (sn) | Yürütme kuyruk bekleme P50/P95 (sn) | "
           "Toplam tamamlanma P50/P95/Max (sn) | Son koşunun bitişi (sn) |", "|---|---|---|---|---|---|---|"]
    levels = sorted({r["level"] for r in rs if str(r["phase"]).startswith("Q") and r["phase"] not in ("Q-ISO",)
                     and isinstance(r["level"], int)})
    for lv in levels:
        g = [r for r in rs if r["phase"] == f"Q{lv}"]
        if not g:
            continue
        gen_wait = [_ts(r["started_at"]) - _ts(r["created_at"]) for r in g if r["started_at"]]
        ex_wait = [_ts(r["execution"]["started_at"]) - _ts(r["execution"]["queued_at"]) for r in g
                   if r["execution"].get("started_at") and r["execution"].get("queued_at")]
        total = [_ts(r["finished_at"]) - _ts(r["created_at"]) for r in g if r["finished_at"]]
        first = min(_ts(r["created_at"]) for r in g)
        last = max((_ts(r["finished_at"]) for r in g if r["finished_at"]), default=None)
        out.append(f"| {lv} | {len(g)} | {sum(r['status'] == 'COMPLETED' for r in g)} | "
                   f"{_f(_p(gen_wait, 50), 2)} / {_f(_p(gen_wait, 95), 2)} | {_f(_p(ex_wait, 50), 2)} / "
                   f"{_f(_p(ex_wait, 95), 2)} | {_f(_p(total, 50), 2)} / {_f(_p(total, 95), 2)} / "
                   f"{_f(max(total) if total else None, 2)} | {_f(None if last is None else last - first, 2)} |")
    return "\n".join(out)


STAGES = [("ast_ms", "AST analizi", "timings"), ("static_scan_ms", "Statik güvenlik taraması", "timings"),
          ("generation_ms", "Test üretimi (doğrulama dahil)", "timings"), ("validation_ms", "  └ doğrulama", "timings"),
          ("llm_ms", "  └ model çağrıları", "timings"), ("persist_ms", "Kayıt (DB)", "timings"),
          ("prepare_ms", "Sandbox hazırlığı", "execution"), ("wall_ms", "Sandbox yürütmesi", "execution"),
          ("security_ms", "Güvenlik analizi (yürütme sonrası)", "execution")]


def stage_table(d):
    rs = runs(d)
    groups = [("Taban (yük yok)", [r for r in rs if r["phase"] == "PIPE"]),
              ("10 eşzamanlı", [r for r in rs if r["phase"] == "Q10"]),
              ("50 eşzamanlı", [r for r in rs if r["phase"] == "Q50"])]
    head = "| Aşama | " + " | ".join(f"{n} (n={len(g)}) medyan / P95 / max (ms)" for n, g in groups) + " |"
    out = [head, "|---|" + "---|" * len(groups)]
    for key, label, src in STAGES:
        cells = []
        for _, g in groups:
            vals = [(r.get(src) or {}).get(key) for r in g]
            vals = [v for v in vals if v is not None]
            cells.append(f"{_f(_p(vals, 50))} / {_f(_p(vals, 95))} / {_f(max(vals) if vals else None)}")
        out.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def resource_table(d):
    res = list(csv.DictReader((d / "kaynaklar.csv").open(encoding="utf-8")))
    out = ["| Servis | Örnek | CPU ort. (%) | CPU tepe (%) | Bellek ort. (MiB) | Bellek tepe (MiB) | Sınır (MiB) | "
           "Tepe / sınır |", "|---|---|---|---|---|---|---|---|"]
    for svc in SERVICES:
        g = [r for r in res if r["service"] == svc]
        if not g:
            continue
        cpu = [float(r["cpu_pct"]) for r in g if r["cpu_pct"]]
        mem = [int(r["mem_bytes"]) / 2**20 for r in g if r["mem_bytes"]]
        lim = next((int(r["mem_limit_bytes"]) / 2**20 for r in g if r["mem_limit_bytes"]), None)
        frac = [float(r["mem_limit_fraction"]) for r in g if r["mem_limit_fraction"]]
        out.append(f"| {svc} | {len(g)} | {statistics.fmean(cpu):.1f} | {max(cpu):.1f} | {statistics.fmean(mem):.0f} | "
                   f"{max(mem):.0f} | {_f(lim, 0)} | {_f(max(frac) if frac else None, 3)} |")
    host = list(csv.DictReader((d / "host.csv").open(encoding="utf-8")))
    avail = [float(h["mem_available_fraction"]) for h in host if h["mem_available_fraction"]]
    gen = [float(h["generator_cpu_s"]) for h in host if h["generator_cpu_s"]]
    note = (f"Host: en düşük kullanılabilir bellek oranı {min(avail):.3f}; en yüksek load1 "
            f"{max(float(h['load1']) for h in host if h['load1']):.2f}; yük üretecinin toplam CPU süresi "
            f"{max(gen):.1f} sn.") if avail else ""
    return "\n".join(out) + ("\n\n" + note if note else "")


def llm_table(d):
    s = json.loads((d / "h9-03-ozet.json").read_text(encoding="utf-8"))
    step = next((x for x in s["steps"] if x["id"] == "LLM-01"), None)
    if not step:
        return "LLM-01 yok."
    o = step["observed"]
    out = [f"Model: `{o['model']}` (Ollama, CPU). Planlanan koşu: {o.get('planned_runs', '—')}, başlayan: "
           f"{o.get('started_runs', '—')}. Toplam gerçek çağrı: {o['llm_calls_total']}.", "",
           "| Koşu | Etiket | Yöntem | Durum | Çağrı | Model çağrıları (sn) | Çağrı başına (sn) | Doğrulama (ms) | "
           "Üretim toplam (sn) | Fallback |", "|---|---|---|---|---|---|---|---|---|---|"]
    for rid, v in sorted(o["runs"].items(), key=lambda kv: int(kv[0])):
        t = v["timings"] or {}
        if "llm_ms" not in t:  # süre kaydı yok (koşu ölçüm penceresinde bitmedi)
            out.append(f"| {rid} | {v['label']} | {v['method']} | {v['status']} | {v['calls']} | — | — | — | — | "
                       f"{_f(v['fallback'])} |")
            continue
        per = t["llm_ms"] / v["calls"] / 1000 if v["calls"] else None
        out.append(f"| {rid} | {v['label']} | {v['method']} | {v['status']} | {v['calls']} | {t['llm_ms'] / 1000:.1f} | "
                   f"{_f(per, 1)} | {t['validation_ms']} | {t['generation_ms'] / 1000:.1f} | {v['fallback']} |")
    return "\n".join(out)


def stub_table(d):
    st = json.loads((d / "llm-stub.json").read_text(encoding="utf-8"))
    combos = {}
    for r in st["rows"]:
        combos.setdefault((r["method"], r["stub_latency_s"]), []).append(r)
    out = [f"Etiket: `{st.get('model_label', 'STUB')}` — SİMÜLE; gerçek Groq/Gemini çağrısı yok.", "",
           "| Yöntem | Stub gecikmesi (sn/çağrı) | n | Üretim medyan (ms) | Doğrulama medyan (ms) | Çağrı |",
           "|---|---|---|---|---|---|"]
    for (m, lat), g in combos.items():
        out.append(f"| {m} | {_f(lat)} | {len(g)} | {_p([x['generation_ms'] for x in g], 50)} | "
                   f"{_p([x['validation_ms'] for x in g], 50)} | {g[0]['llm_calls']} |")
    return "\n".join(out)


def probe_table(d):
    ek = json.loads((d / "ek.json").read_text(encoding="utf-8"))
    pr = ek.get("stdin_probe")
    if not pr:
        return "SBX-02 bu turda yok."
    out = ["| Kip | Eşzamanlı başlangıç (k) | Container | Teslim | Çıktı hiç gelmedi | Boş stdin |",
           "|---|---|---|---|---|---|"]
    for key, v in pr["summary"].items():
        mode, k = key.split("|")
        out.append(f"| {mode} | {k[2:]} | {v['containers']} | {v['delivered']} | {v['no_output']} | {v['empty_stdin']} |")
    out.append(f"\nGeride kalan container: {len(pr['container_leftovers'])}")
    return "\n".join(out)


def steps_table(d):
    s = json.loads((d / "h9-03-ozet.json").read_text(encoding="utf-8"))
    out = [f"Toplam {s['summary']['total']} adım, {s['summary']['passed']} PASS.", "", "| Adım | Sonuç | Başlık |",
           "|---|---|---|"]
    for x in s["steps"]:
        out.append(f"| {x['id']} | {x['result']} | {x['title']} |")
    return "\n".join(out)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    d = Path(sys.argv[1])

    def safe(fn):
        try:
            return fn()
        except (OSError, KeyError, ValueError, IndexError, statistics.StatisticsError) as exc:
            return f"(bu turda veri yok: {type(exc).__name__})"
    read = safe(lambda: read_tables(d))
    read, var = read if isinstance(read, tuple) else (read, read)
    for title, body in (("Adımlar", safe(lambda: steps_table(d))),
                        ("Okuma, stres ve karma akış (birleşik ham örneklem)", read),
                        ("Okuma yükü tekrar değişkenliği", var), ("Analiz kuyruğu", safe(lambda: queue_table(d))),
                        ("Hat aşamaları", safe(lambda: stage_table(d))), ("Kaynak kullanımı", safe(lambda: resource_table(d))),
                        ("Gerçek Ollama", safe(lambda: llm_table(d))), ("Stub (simüle)", safe(lambda: stub_table(d))),
                        ("SBX-02 stdin sondası", safe(lambda: probe_table(d)))):
        print(f"### {title}\n\n{body}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
