"""İstek sınırı için istemci IP'si — H8-02 / Issue #59.

``X-Forwarded-For`` istemcinin kendisi tarafından yazılabilir; bu yüzden yalnızca isteği doğrudan güvenilen bir ters
vekil (``TRUSTED_PROXY_HOSTS``) iletmişse dikkate alınır ve vekilin eklediği SON girdi kullanılır. Compose'da frontend
nginx'i başlığı ``$remote_addr`` ile üzerine yazar. Diğer her durumda ``REMOTE_ADDR`` döner.

Vekil adları (ör. Compose servis adı ``frontend``) DNS ile çözülür ve kısa süre önbelleğe alınır; container yeniden
başlayıp IP değişirse en geç ``_TTL_S`` sonra yeni adres tanınır. Çözümleme başarısızsa vekile güvenilmez (istemciler
geçici olarak vekilin ortak sayacını paylaşır: sınır gevşemez, daralır).
"""
from __future__ import annotations

import ipaddress
import socket
import threading
import time

from django.conf import settings

_TTL_S = 30.0
_lock = threading.Lock()
_cache: dict[tuple[str, ...], tuple[float, frozenset[str]]] = {}


def reset_cache() -> None:
    with _lock:
        _cache.clear()


def _valid_ip(value: str) -> str | None:
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def _resolve(host: str) -> set[str]:
    literal = _valid_ip(host)
    if literal:
        return {literal}
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except OSError:
        return set()
    return {ip for info in infos if (ip := _valid_ip(str(info[4][0])))}


def trusted_proxy_addresses() -> frozenset[str]:
    hosts = tuple(h.strip() for h in getattr(settings, "TRUSTED_PROXY_HOSTS", []) if h and h.strip())
    if not hosts:
        return frozenset()
    now = time.monotonic()
    with _lock:
        hit = _cache.get(hosts)
        if hit and now - hit[0] < _TTL_S:
            return hit[1]
    addresses = frozenset().union(*(_resolve(h) for h in hosts))
    with _lock:
        _cache[hosts] = (now, addresses)
    return addresses


def client_ip(request) -> str:
    remote = request.META.get("REMOTE_ADDR") or ""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded and remote and _valid_ip(remote) in trusted_proxy_addresses():
        last = _valid_ip(forwarded.split(",")[-1])
        if last:
            return last
    return remote
