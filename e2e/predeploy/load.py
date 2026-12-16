#!/usr/bin/env python3
"""Dağıtım öncesi SINIRLI yük ve eşzamanlılık ölçümü (çalışan yerel/CI Docker Compose yığınına karşı).

Yalnızca yetkili yerel/CI örneği hedeflenir; dış sistemlere istek atılmaz; LLM çağrısı yapılmaz (RULE_BASED).
Ölçülenler (her biri gözlenen değerle kaydedilir; beklenti karşılanmazsa adım FAIL):
  L1  Okuma uçlarında eşzamanlı istek: gecikme p50/p95/p99, hata oranı, verim (istek/sn).
  L2  Aynı projeye eşzamanlı analiz isteği: tam olarak bir 201, diğerleri 409 (tekrar analiz önleme).
  L3  Farklı kullanıcıların eşzamanlı RULE_BASED analizleri: hepsi COMPLETED, test sayıları tek koşuyla aynı,
      çapraz kullanıcı erişimi 404; uçtan uca süreler.
  L4  Büyük ama desteklenen arşiv (~20 MB) kabul edilir; sınırı aşan arşiv (> PROJECT_UPLOAD_MAX_BYTES) reddedilir.
  L5  Redis kesintisinde analiz isteği yanıltıcı başarı döndürmez; Redis dönünce yeni istek kabul edilir.
Bu küçük kontrollü test üretim ölçeğinde kapasite iddiası DEĞİLDİR.

Kullanım: python e2e/predeploy/load.py --base http://127.0.0.1:8000 --out <json>
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import json
import os
import secrets
import statistics
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("verify_compose", ROOT / "e2e/h8-01/verify_compose.py")
vc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc)



def _items(body) -> list:
    """Liste ucu sayfalanmamışsa düz liste, sayfalanmışsa ``results`` döner; ikisini de kabul et."""
    if isinstance(body, list):
        return body
    return (body or {}).get("results", []) if isinstance(body, dict) else []

def pct(values: list[float], p: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    return round(s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))], 1)


def timed(api, *args, **kw):
    """Bağlantı hatası (ör. sunucunun büyük gövdeyi okumadan kapatması) durum 0 olarak kaydedilir."""
    t = time.perf_counter()
    try:
        status, body = api.call(*args, **kw)
    except Exception as exc:  # noqa: BLE001
        status, body = 0, {"connection_error": type(exc).__name__}
    return status, body, (time.perf_counter() - t) * 1000


def oversize_upload(base: str, token: str, data: bytes, name: str) -> tuple[int, dict, float, str]:
    """Sınırı aşan yükleme: sunucu Content-Length'e bakıp gövdeyi okumadan 413 döndürüp bağlantıyı kapatabilir.

    İstemci gövdeyi parça parça yollar; yazma bağlantı kapanmasıyla kesilirse sunucunun erken yanıtı yine okunur.
    Dönüş: (durum, gövde, ms, gönderim notu). Yanıt okunamazsa durum 0 (TN/başarı sayılmaz)."""
    import http.client
    from urllib.parse import urlsplit
    body, ctype = vc.multipart({"name": name}, "archive", "proje.zip", data)
    u = urlsplit(base)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=120)
    t = time.perf_counter()
    note = "gövde tamamen gönderildi"
    try:
        conn.putrequest("POST", "/api/projects/")
        conn.putheader("Authorization", f"Bearer {token}")
        conn.putheader("Content-Type", ctype)
        conn.putheader("Content-Length", str(len(body)))
        conn.endheaders()
        import select
        try:
            for i in range(0, len(body), 64 * 1024):
                # Sunucu erken yanıt verdiyse gönderimi bırak ve yanıtı bağlantı sıfırlanmadan oku.
                if select.select([conn.sock], [], [], 0)[0]:
                    note = f"sunucu {i} bayt sonra erken yanıt verdi; gönderim durduruldu"
                    break
                conn.send(body[i:i + 64 * 1024])
        except (BrokenPipeError, ConnectionResetError) as exc:
            note = f"sunucu gövdeyi okumadan kapattı ({type(exc).__name__}); erken yanıt okunuyor"
        try:
            resp = conn.getresponse()
            raw = resp.read()
            try:
                parsed = json.loads(raw or b"{}")
            except ValueError:
                parsed = {}
            return resp.status, parsed, (time.perf_counter() - t) * 1000, note
        except (http.client.HTTPException, OSError) as exc:
            return 0, {"connection_error": type(exc).__name__}, (time.perf_counter() - t) * 1000, note
    finally:
        conn.close()


def new_user(api, tag: str) -> tuple[str, str]:
    name, pw = f"load_{tag}_{secrets.token_hex(3)}", secrets.token_urlsafe(18)
    vc.create_user(name, pw)
    for attempt in range(4):  # giriş ucu hız sınırı (LOGIN_THROTTLE_RATE) korunur: aşılırsa beklenir
        try:
            return name, api.login(name, pw)
        except SystemExit:
            time.sleep(30)
    raise SystemExit(f"giriş yapılamadı: {name}")


def upload(api, token, data: bytes, name: str):
    body, ctype = vc.multipart({"name": name}, "archive", "proje.zip", data)
    return timed(api, "POST", "/api/projects/", token, raw=body, content_type=ctype, timeout=300)


def project_with_refs(api, token, tag):
    s, proj, ms = upload(api, token, vc.zip_fixture(), f"yuk {tag}")
    if s != 201:
        raise SystemExit(f"yükleme başarısız: {s}")
    for r in json.loads(vc.REFERENCE.read_text(encoding="utf-8")):
        api.call("POST", "/api/reference-requirements/", token, body={**r, "project": proj["id"]})
    return proj["id"], ms


def wait_run(api, token, rid, timeout=900):
    deadline, detail = time.monotonic() + timeout, {}
    while time.monotonic() < deadline:
        _, detail = api.call("GET", f"/api/analysis-runs/{rid}/", token)
        if (detail or {}).get("status") in ("COMPLETED", "FAILED", "CANCELLED"):
            break
        time.sleep(2)
    return detail


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--readers", type=int, default=8)
    ap.add_argument("--requests", type=int, default=40)
    ap.add_argument("--parallel-runs", type=int, default=3)
    args = ap.parse_args()
    rep, api = vc.Report("predeploy-load"), vc.Api(args.base)
    rep.data["report"] = "Dağıtım öncesi sınırlı yük ve eşzamanlılık ölçümü"
    rep.data["issue"] = None
    rep.data["conditions"] = {"readers": args.readers, "requests_per_reader": args.requests,
                              "parallel_runs": args.parallel_runs, "host_cpus": os.cpu_count()}

    # L1 ----------------------------------------------------------------------------------------------------
    _, tok = new_user(api, "okur")
    pid, _ = project_with_refs(api, tok, "okur")
    paths = ["/api/projects/", "/api/analysis-runs/", f"/api/projects/{pid}/", "/api/health/live/"]
    lat, codes = [], []
    lock = threading.Lock()

    def reader(i):
        for k in range(args.requests):
            s, _, ms = timed(api, "GET", paths[(i + k) % len(paths)], tok, timeout=60)
            with lock:
                lat.append(ms)
                codes.append(s)
    t0 = time.perf_counter()
    with ThreadPoolExecutor(args.readers) as ex:
        list(ex.map(reader, range(args.readers)))
    wall = time.perf_counter() - t0
    errors = sum(1 for c in codes if c >= 500 or c == 0)
    rep.step("L1", "Eşzamanlı okuma: hata yok, gecikme dağılımı kaydedildi", errors == 0 and len(codes) == args.readers * args.requests,
             {"requests": len(codes), "errors_5xx_or_conn": errors, "non_200": sum(1 for c in codes if c != 200),
              "throughput_rps": round(len(codes) / wall, 1), "p50_ms": pct(lat, 50), "p95_ms": pct(lat, 95),
              "p99_ms": pct(lat, 99), "max_ms": round(max(lat), 1), "mean_ms": round(statistics.mean(lat), 1)})

    # L2 ----------------------------------------------------------------------------------------------------
    pid2, _ = project_with_refs(api, tok, "tekrar")
    barrier = threading.Barrier(8)

    def create(_):
        barrier.wait()
        return api.call("POST", "/api/analysis-runs/", tok, body={"project": pid2, "method": "RULE_BASED",
                                                                  "fallback_enabled": True})[0]
    with ThreadPoolExecutor(8) as ex:
        statuses = list(ex.map(create, range(8)))
    rep.step("L2", "Aynı projeye 8 eşzamanlı analiz isteği: tek 201, kalanı 409",
             statuses.count(201) == 1 and statuses.count(409) == 7, {"statuses": sorted(statuses)})
    _, runs = api.call("GET", f"/api/analysis-runs/?project={pid2}", tok)
    first = next(iter(_items(runs)), None)
    if first:
        wait_run(api, tok, first["id"])

    # L3 ----------------------------------------------------------------------------------------------------
    users = [new_user(api, f"paralel{i}") for i in range(args.parallel_runs)]
    projects = [project_with_refs(api, t, f"paralel{i}")[0] for i, (_, t) in enumerate(users)]

    def full_run(i):
        t = time.perf_counter()
        s, run = api.call("POST", "/api/analysis-runs/", users[i][1],
                          body={"project": projects[i], "method": "RULE_BASED", "fallback_enabled": True})
        if s != 201:
            return {"http": s}
        detail = wait_run(api, users[i][1], run["id"])
        c = vc.counts(api, users[i][1], run["id"], projects[i])
        return {"run": run["id"], "status": detail.get("status"), "seconds": round(time.perf_counter() - t, 1),
                "counts": c, "exec_counts": (detail.get("execution") or {}).get("counts")}
    t0 = time.perf_counter()
    with ThreadPoolExecutor(args.parallel_runs) as ex:
        results = list(ex.map(full_run, range(args.parallel_runs)))
    total = round(time.perf_counter() - t0, 1)
    same = len({json.dumps(r.get("counts"), sort_keys=True) for r in results}) == 1
    cross = [api.call("GET", f"/api/analysis-runs/{results[(i + 1) % len(results)].get('run')}/", users[i][1])[0]
             for i in range(len(results))] if all("run" in r for r in results) else []
    rep.step("L3", f"{args.parallel_runs} kullanıcının eşzamanlı analizi: hepsi COMPLETED, sonuçlar aynı, çapraz erişim 404",
             all(r.get("status") == "COMPLETED" for r in results) and same and cross and all(c == 404 for c in cross),
             {"wall_seconds": total, "runs": results, "cross_user_status": cross})

    # L4 ----------------------------------------------------------------------------------------------------
    def padded(mb: int) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            base = vc.zip_fixture()
            with zipfile.ZipFile(io.BytesIO(base)) as src:
                for n in src.namelist():
                    z.writestr(n, src.read(n))
            z.writestr("destek_api/veri/ek.bin", os.urandom(mb * 1024 * 1024))
        return buf.getvalue()
    big = padded(20)
    s, proj, ms = upload(api, tok, big, "buyuk arsiv")
    over = padded(52)
    s2, body2, ms2, note2 = oversize_upload(args.base, tok, over, "sinir asimi")
    rep.step("L4", "~20 MB arşiv kabul edilir; 52 MB arşiv reddedilir (sunucu hatası yok)",
             s == 201 and s2 in (400, 413) and s2 < 500,
             {"accepted": {"bytes": len(big), "http": s, "ms": round(ms, 1),
                           "validation_status": (proj or {}).get("validation_status")},
              "oversize": {"bytes": len(over), "http": s2, "ms": round(ms2, 1), "transfer": note2,
                           "code": (body2 or {}).get("code") if isinstance(body2, dict) else None}})

    # L5 ----------------------------------------------------------------------------------------------------
    pid5, _ = project_with_refs(api, tok, "redis")
    vc.compose("stop", "redis")
    try:
        s_down, b_down = api.call("POST", "/api/analysis-runs/", tok,
                                  body={"project": pid5, "method": "RULE_BASED", "fallback_enabled": True}, timeout=90)
    finally:
        vc.compose("start", "redis")
    time.sleep(8)
    _, listing = api.call("GET", f"/api/analysis-runs/?project={pid5}", tok)
    left = [r.get("status") for r in _items(listing)]
    s_up, run_up = api.call("POST", "/api/analysis-runs/", tok,
                            body={"project": pid5, "method": "RULE_BASED", "fallback_enabled": True})
    final = wait_run(api, tok, run_up["id"]).get("status") if s_up == 201 else None
    rep.step("L5", "Redis kesintisi: yanıltıcı başarı yok; Redis dönünce yeni analiz tamamlanır",
             s_down >= 500 and s_down != 201 and "QUEUED" not in left and s_up == 201 and final == "COMPLETED",
             {"during_outage_http": s_down, "error_code": (b_down or {}).get("code") if isinstance(b_down, dict) else None,
              "runs_left_after_outage": left, "after_recovery_http": s_up, "after_recovery_final": final})
    return rep.finish(args.out)


if __name__ == "__main__":
    raise SystemExit(main())
