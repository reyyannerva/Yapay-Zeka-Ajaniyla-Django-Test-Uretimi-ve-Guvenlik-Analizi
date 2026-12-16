"""Erişim reddi semantiği (üretim ve güvenlik analizinde ortak; bağımlılıksız)."""
from __future__ import annotations

#: Django oturum görünümlerinin kimliksiz isteği giriş sayfasına yönlendirmesi (``login_required``).
LOGIN_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
SAFE_METHODS = frozenset({"GET", "HEAD"})


def login_redirect_denial(status, role: str, method: str | None) -> bool:
    """F-030: anonim + güvenli metot + yönlendirme beklentisi = kimlik doğrulama reddi (giriş sayfasına).

    Yalnızca GET/HEAD: anonim POST'un 302'si başarılı form işlemini de gösterebilir (ör. kayıt), bu yüzden red
    sayılmaz."""
    return (status in LOGIN_REDIRECT_STATUSES and (role or "").lower() in ("anonymous", "anon", "unauthenticated")
            and (method or "").upper() in SAFE_METHODS)
