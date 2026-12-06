"""Çok süreçli Compose yığınında JWT refresh eşzamanlılığı ve paylaşılan hız sınırı duman testi (PDQ-AUTH).

Gerçek gunicorn worker'larına (varsayılan 4) HTTP ile istek atar; yalnızca standart kütüphane kullanır.

Ölçülenler:
* Eşzamanlı refresh: aynı eski refresh token'la N istek AYNI ANDA gönderilir. Doğru davranış: hepsi 200 ve TEK bir
  yeni refresh token (zincir çatallanmaz, kimse oturumdan düşmez). Her tur ayrı girişle tekrarlanır.
* Paylaşılan hız sınırı: giriş ucu `LOGIN_THROTTLE_RATE` (varsayılan 10/dk, istemci IP'si başına). Worker'lar önbelleği
  paylaşıyorsa pencere içindeki 429 olmayan yanıt sayısı sınırı AŞMAZ; süreç içi önbellekte worker sayısıyla çarpılır.

Kullanım: python compose_smoke.py --base http://127.0.0.1:18000 --username U --password P [--rounds 5 --parallel 8]
Çıktı: JSON özet (stdout). Parola/token değerleri yazdırılmaz.
"""
from __future__ import annotations

import argparse
import json
import threading
import time
import urllib.error
import urllib.request
import uuid


def post(base: str, path: str, body: dict, timeout: float = 15.0) -> tuple[int, dict]:
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read() or b"{}")
        except ValueError:
            return exc.code, {}


def concurrent_refresh_round(base: str, username: str, password: str, parallel: int) -> dict:
    status, body = post(base, "/api/auth/login/", {"username": username, "password": password})
    if status != 200:
        return {"login_status": status}
    r1 = body["refresh"]
    barrier = threading.Barrier(parallel)
    results: list[tuple[int, str | None, str | None]] = []
    lock = threading.Lock()

    def worker():
        barrier.wait()
        st, b = post(base, "/api/auth/refresh/", {"refresh": r1})
        with lock:
            results.append((st, b.get("refresh"), b.get("code")))

    threads = [threading.Thread(target=worker) for _ in range(parallel)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    statuses: dict[str, int] = {}
    for st, _r, _c in results:
        statuses[str(st)] = statuses.get(str(st), 0) + 1
    distinct = {r for st, r, _c in results if st == 200 and r}
    return {"statuses": statuses, "distinct_new_refresh_tokens": len(distinct),
            "error_codes": sorted({c for st, _r, c in results if st != 200 and c})}


def login_throttle_window(base: str, attempts: int) -> dict:
    """Var olmayan, her seferinde farklı kullanıcı adlarıyla (hesap kilidini tetiklemeden) giriş denemeleri."""
    codes: dict[str, int] = {}
    for _ in range(attempts):
        st, _b = post(base, "/api/auth/login/", {"username": f"yok_{uuid.uuid4().hex[:10]}", "password": "x"})
        codes[str(st)] = codes.get(str(st), 0) + 1
    return {"attempts": attempts, "statuses": codes, "non_429": attempts - codes.get("429", 0)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--username", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--parallel", type=int, default=8)
    ap.add_argument("--throttle-attempts", type=int, default=0, help="0: hız sınırı ölçümü yapılmaz")
    a = ap.parse_args()
    started = time.time()
    rounds = [concurrent_refresh_round(a.base, a.username, a.password, a.parallel) for _ in range(a.rounds)]
    out = {
        "base": a.base, "rounds": a.rounds, "parallel": a.parallel, "refresh_rounds": rounds,
        "rounds_all_200_single_chain": sum(1 for r in rounds if r.get("statuses") == {"200": a.parallel}
                                           and r.get("distinct_new_refresh_tokens") == 1),
        "rounds_forked_chain": sum(1 for r in rounds if r.get("distinct_new_refresh_tokens", 0) > 1),
        "rounds_with_session_loss_401": sum(1 for r in rounds if r.get("statuses", {}).get("401")),
    }
    if a.throttle_attempts:
        out["login_throttle"] = login_throttle_window(a.base, a.throttle_attempts)
        out["login_logins_used_before_throttle_probe"] = a.rounds
    out["duration_s"] = round(time.time() - started, 1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
