"""Kimlik uçları için istek sınırlaması (İST-10) — H4-02 / Issue #34; düzeltme: deploy öncesi kalite çalışması.

Giriş, şifre sıfırlama isteği ve şifre sıfırlama onayı anonim uçlardır; kaba kuvvet ve e-posta bombardımanına karşı
istemci IP'si başına ``login`` oranıyla (``LOGIN_THROTTLE_RATE``, varsayılan 10/dk) sınırlanır. Hesap kilidi
(django-axes, kullanıcı adı başına 3 hata → 15 dk) bundan bağımsız ikinci katmandır.

Önceki sürüm ``ScopedRateThrottle``'dan türetilip sınıfa ``scope`` yazıyordu; ``ScopedRateThrottle`` kapsamı
görünümün ``throttle_scope`` özniteliğinden okuduğu için sınır HİÇ uygulanmıyordu. Artık kapsam sınıfın kendisindedir
(``SimpleRateThrottle``) ve anahtar kimlik doğrulama durumundan bağımsız olarak istemci IP'sidir. Sayaç Django
önbelleğindedir; çok süreçli dağıtımda ``CACHE_URL`` (Redis) ile paylaşılır.
"""
from rest_framework.throttling import SimpleRateThrottle


class LoginRateThrottle(SimpleRateThrottle):
    """`login` oranıyla anonim kimlik uçlarını istemci IP'si başına sınırlar."""

    scope = "login"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
