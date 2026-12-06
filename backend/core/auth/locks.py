"""Sahiplik belirteçli, süreli kısa kilit — JWT refresh rotasyonunu jti başına tekilleştirmek için (PDQ-AUTH).

Tasarım:
* **Sahiplik:** her edinim rastgele bir belirteç (``secrets.token_hex``) üretir; yalnızca aynı belirteci taşıyan
  sahip kilidi serbest bırakabilir. Süresi dolup başkasına geçmiş bir kilit, eski sahip tarafından silinemez.
* **Süre (TTL):** kilit sahibi çökse/takılsa bile kilit ``ttl`` saniye sonra kendiliğinden düşer (kalıcı kilitlenme yok).
* **Redis (üretim):** redis-py ``Lock`` — ``SET NX PX`` ile edinim, Lua betiğiyle atomik "karşılaştır-sil" serbest
  bırakma. İstemci Django önbelleğinin ``LOCATION`` adresinden kurulur; anahtar ``cache.make_key`` ile önbellek ön ekini
  paylaşır.
* **Yerel önbellek (yalnızca geliştirme/test, tek süreç):** ``cache.add`` atomik edinim; serbest bırakma
  karşılaştır-sil (süreç içi). Çok süreçli üretimde bu arka uç sistem kontrolüyle engellenir (``core/checks.py``).

Redis bağlantı/komut hataları ``LockBackendUnavailable`` olarak yükseltilir; çağıran güvenli tarafta kalmalıdır
(kilitsiz rotasyona DÜŞMEZ).
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from functools import lru_cache

from django.core.cache import cache


class LockBackendUnavailable(RuntimeError):
    """Kilit arka ucu (Redis) erişilemez; kilitsiz devam etmek güvenli değildir."""


def _is_redis_cache() -> bool:
    # ``django.core.cache.cache`` bir vekildir (ConnectionProxy); arka uç türü gerçek örnekten okunur.
    from django.core.cache import caches
    from django.core.cache.backends.redis import RedisCache
    return isinstance(caches["default"], RedisCache)


@lru_cache(maxsize=4)
def _redis_client(location: str):
    import redis
    return redis.Redis.from_url(location, socket_connect_timeout=2, socket_timeout=2)


def _redis_location() -> str:
    from django.conf import settings
    loc = settings.CACHES["default"]["LOCATION"]
    return loc[0] if isinstance(loc, (list, tuple)) else loc


@dataclass
class HeldLock:
    key: str
    token: str
    _redis_lock: object | None = None


def acquire(name: str, ttl: float) -> HeldLock | None:
    """Kilidi beklemeden almaya çalışır; alınamazsa ``None``. ``ttl`` saniye sonra kendiliğinden düşer."""
    key = cache.make_key(name)
    token = secrets.token_hex(16)
    if _is_redis_cache():
        import redis
        try:
            lock = _redis_client(_redis_location()).lock(key, timeout=ttl, blocking=False)
            if lock.acquire(token=token):
                return HeldLock(key=key, token=token, _redis_lock=lock)
            return None
        except redis.RedisError as exc:
            raise LockBackendUnavailable(str(exc)) from exc
    if cache.add(name, token, timeout=ttl):
        return HeldLock(key=name, token=token)
    return None


def release(held: HeldLock) -> bool:
    """Yalnızca sahibi serbest bırakır. Süresi dolup başkasına geçmişse dokunmaz ve ``False`` döner."""
    if held._redis_lock is not None:
        import redis
        try:
            held._redis_lock.release()
            return True
        except redis.exceptions.LockError:
            return False  # süresi dolmuş ya da sahibi değişmiş: başkasının kilidi silinmez
        except redis.RedisError as exc:
            raise LockBackendUnavailable(str(exc)) from exc
    if cache.get(held.key) == held.token:
        cache.delete(held.key)
        return True
    return False
