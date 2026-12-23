"""H9-03 / #66 — yük altında ETA doğruluğu (ham ``eta-ornekleri.csv`` + ``analizler.json``).

Kullanım: ``python e2e/h9-03/eta_analysis.py <ham-dizin>`` → ``<ham-dizin>/eta-analizi.json`` yazar ve özeti basar.

Her örnek için gerçek kalan süre = koşunun ``finished_at`` zamanı − örnek zamanı (aynı host saati: istemci ve
PostgreSQL aynı makinede). Hata = ETA − gerçek kalan (pozitif: fazla tahmin). Yüzde ilerlemesinin bir koşu
içinde geri gitmesi ayrıca sayılır. ETA'nın hangi durumlarda hiç verilmediği (ör. QUEUED) ayrıca raporlanır.
"""
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics as M  # noqa: E402


def _ts(iso: str | None) -> float | None:
    return datetime.fromisoformat(iso).timestamp() if iso else None


def analyze(raw: Path) -> dict:
    runs = {r["id"]: r for r in json.loads((raw / "analizler.json").read_text(encoding="utf-8"))}
    rows = list(csv.DictReader((raw / "eta-ornekleri.csv").open(encoding="utf-8")))
    by_status: dict[str, dict] = {}
    errors, abs_errors, regress, last_pct = [], [], 0, {}
    for r in rows:
        s = by_status.setdefault(r["status"], {"samples": 0, "with_eta": 0})
        s["samples"] += 1
        rid = int(r["run"])
        if r["percent"]:
            pct = float(r["percent"])
            if rid in last_pct and pct < last_pct[rid]:
                regress += 1
            last_pct[rid] = pct
        if r["eta_seconds"] == "":
            continue
        s["with_eta"] += 1
        fin = _ts((runs.get(rid) or {}).get("finished_at"))
        if fin is None:
            continue
        actual = max(0.0, fin - float(r["ts"]))
        err = float(r["eta_seconds"]) - actual
        errors.append(round(err, 3))
        abs_errors.append(abs(err))
    poll = [float(r["poll_latency_ms"]) for r in rows if r["poll_latency_ms"]]
    return {
        "samples": len(rows), "runs_watched": len({r["run"] for r in rows}), "by_status": by_status,
        "eta_error_s": {"n": len(errors), "median_abs": M.percentile(abs_errors, 50) if abs_errors else None,
                        "p95_abs": M.percentile(abs_errors, 95) if abs_errors else None,
                        "max_abs": max(abs_errors) if abs_errors else None,
                        "underestimates": sum(1 for e in errors if e < 0), "values": errors},
        "percent_regressions": regress,
        "poll_latency_ms": {"n": len(poll), "p50": M.percentile(poll, 50) if poll else None,
                            "p95": M.percentile(poll, 95) if poll else None},
    }


def main() -> int:
    raw = Path(sys.argv[1])
    res = analyze(raw)
    (raw / "eta-analizi.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "eta_error_s"} | {
        "eta_error_s": {k: v for k, v in res["eta_error_s"].items() if k != "values"}}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
