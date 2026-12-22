"""H8-02 / #59 — frontend imajının backend'siz duman testi (CI ve yerel).

Tek başına çalışan `testkalkan-frontend` container'ına karşı (backend YOK) şunları doğrular:
sağlık ucu, SPA yönlendirmesi, statik dosya önbellek başlıkları, güvenlik başlıkları/CSP,
satır içi betik olmaması, eksik varlığın 404 olması ve backend erişilemezken `/api/`'nin
JSON 503 dönmesi. Yalnızca standart kütüphane kullanır.

Kullanım:  python e2e/h8-02/smoke_image.py http://127.0.0.1:18080
Çıkış kodu: 0 = tüm kontroller geçti, 1 = en az bir kontrol başarısız.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request


def fetch(base: str, path: str, timeout: float = 20.0) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(base.rstrip("/") + path, headers={"Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:  # noqa: S310 - yerel test adresi
            return res.status, {k.lower(): v for k, v in res.headers.items()}, res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read()


def main(base: str) -> int:
    # Windows konsolu (cp1254) Türkçe/oklu çıktıda hata vermesin.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, bool(ok), detail))

    st, _, body = fetch(base, "/healthz")
    check("healthz 200", st == 200 and body.strip() == b"ok", f"{st} {body[:20]!r}")

    st, h, body = fetch(base, "/")
    html = body.decode("utf-8", "replace")
    check("kök 200 text/html", st == 200 and h.get("content-type", "").startswith("text/html"), str(st))
    check("index.html önbelleğe alınmaz", "no-cache" in h.get("cache-control", ""), h.get("cache-control", ""))
    csp = h.get("content-security-policy", "")
    check("CSP script-src 'self'", "script-src 'self'" in csp and "unsafe-eval" not in csp, csp)
    check("CSP frame-ancestors 'none'", "frame-ancestors 'none'" in csp, csp)
    check("X-Content-Type-Options nosniff", h.get("x-content-type-options") == "nosniff")
    check("X-Frame-Options DENY", h.get("x-frame-options") == "DENY")
    check("Referrer-Policy same-origin", h.get("referrer-policy") == "same-origin")
    check("Server sürüm ifşa etmez", not re.search(r"\d", h.get("server", "")), h.get("server", ""))
    inline = [m for m in re.findall(r"<script\b([^>]*)>", html) if "src=" not in m]
    check("satır içi <script> yok (CSP uyumlu)", not inline, str(inline))
    check("tema betiği harici dosya", 'src="/theme-init.js"' in html)

    st, h, _ = fetch(base, "/theme-init.js")
    check("theme-init.js 200", st == 200 and "javascript" in h.get("content-type", ""), str(st))

    assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
    check("index.html karma adlı varlıklara bağlanır", bool(assets), str(assets[:3]))
    if assets:
        st, h, _ = fetch(base, assets[0])
        check("varlık 200 + immutable", st == 200 and "immutable" in h.get("cache-control", ""),
              f"{st} {h.get('cache-control', '')}")
        check("varlıkta da CSP başlığı var", "content-security-policy" in h)

    st, h, body = fetch(base, "/projects/123/analyses/7")
    check("derin bağlantı → SPA (200 text/html)",
          st == 200 and h.get("content-type", "").startswith("text/html") and b'id="root"' in body, str(st))

    st, _, _ = fetch(base, "/assets/yok-boyle-bir-dosya.js")
    check("eksik varlık 404 (index.html'e düşmez)", st == 404, str(st))

    st, h, body = fetch(base, "/api/health/")
    try:
        payload = json.loads(body.decode("utf-8"))
    except ValueError:
        payload = {}
    check("backend yokken /api/ → JSON 503",
          st == 503 and h.get("content-type", "").startswith("application/json")
          and payload.get("code") == "service_unavailable", f"{st} {body[:80]!r}")

    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail and not ok else ""))
    passed = sum(ok for _, ok, _ in results)
    print(f"{passed}/{len(results)} PASS")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
