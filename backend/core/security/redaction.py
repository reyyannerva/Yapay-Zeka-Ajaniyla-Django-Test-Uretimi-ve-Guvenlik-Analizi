"""Hassas bilgi maskeleme — H6-02 / Issue #46.

API yanıtlarına, ``AnalysisRun`` hata alanlarına ve sunucu loglarına yazılabilecek metinlerden gizli
değerleri temizler. İki katmanlıdır:

1. **Değer tabanlı:** çalışan yapılandırmadaki gerçek gizli değerler (``SECRET_KEY``, sağlayıcı API
   anahtarları, veritabanı/SMTP parolaları, broker URL'sindeki parola) metinde geçiyorsa maskelenir.
   Biçimi bilinmeyen bir anahtar da bu sayede yakalanır.
2. **Desen tabanlı:** bilinen anahtar biçimleri (Groq ``gsk_``, Google ``AIza``, ``sk-``), JWT'ler,
   ``Authorization``/``Bearer`` başlıkları, ``parola=…``/``api_key=…`` biçimli atamalar ve URL içindeki
   kullanıcı:parola bilgisi.

Maskeleme yalnızca metin üzerinde çalışır; iç içe sözlük/listeler ``redact_data`` ile dolaşılır.
"""
from __future__ import annotations

import re
from typing import Any

MASK = "***"

_PATTERNS: tuple[re.Pattern, ...] = (
    re.compile(r"gsk_[A-Za-z0-9]{8,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"),
    # JWT: üç base64url parça (header genellikle eyJ ile başlar)
    re.compile(r"eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)\b(authorization\s*[:=]\s*)(bearer|basic|token)?\s*[A-Za-z0-9._~+/\-=]{8,}"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/\-=]{8,}"),
    # H8-04 / #61: sağlayıcı hata mesajlarındaki hesap kimlikleri (Groq kuruluş kimliği ``org_…``, Google Cloud
    # proje numarası ``projects/123…``). Gizli anahtar değildir ama hesabı tanımlar; log ve kayıtlara yazılmaz.
    re.compile(r"\borg_[A-Za-z0-9]{10,}"),
    re.compile(r"\bprojects/[0-9]{6,}"),
)
# anahtar=değer / "anahtar": "değer" biçimli atamalar (değer kısmı maskelenir)
# Anahtar adı ortam değişkeni biçiminde de olabilir (GROQ_API_KEY=…, EMAIL_HOST_PASSWORD: …); değer satır
# sonuna veya tırnak/virgül/noktalı virgüle kadar maskelenir (boşluk içeren parolalar dahil).
_ASSIGNMENT = re.compile(
    r"(?i)(?P<key>(?<![A-Za-z0-9])[A-Za-z0-9_]*(?:password|passwd|parola|secret|api[_-]?key|access[_-]?token|"
    r"refresh[_-]?token|auth[_-]?token|private[_-]?key|token)[A-Za-z0-9_]*[\"']?\s*[:=]\s*[\"']?)"
    r"(?P<val>[^\n\"',;&}]{3,})"
)
# şema://kullanıcı:parola@sunucu — parola '@' veya '/' içerebilir: kimlik bilgisi son '@' işaretine kadardır.
_URL_CREDENTIALS = re.compile(r"(?P<scheme>[a-zA-Z][a-zA-Z0-9+.\-]*://)(?P<cred>[^\s]*:[^\s]*)@(?=[^\s@]+$|[^\s@]+\s)")
_MIN_SECRET_LEN = 8


def configured_secrets() -> list[str]:
    """Çalışan yapılandırmadaki gizli değerler (uzundan kısaya; kısa/boş değerler hariç)."""
    try:
        from django.conf import settings
    except Exception:  # pragma: no cover — Django yüklenmeden çağrılırsa
        return []
    if not settings.configured:
        return []
    values: list[str] = [getattr(settings, "SECRET_KEY", "") or ""]
    for cfg in (getattr(settings, "LLM_PROVIDERS", {}) or {}).values():
        values.append(str(cfg.get("api_key") or ""))
    for db in (getattr(settings, "DATABASES", {}) or {}).values():
        values.append(str(db.get("PASSWORD") or ""))
    values.append(str(getattr(settings, "EMAIL_HOST_PASSWORD", "") or ""))
    for url in (getattr(settings, "CELERY_BROKER_URL", ""), getattr(settings, "CELERY_RESULT_BACKEND", "")):
        m = _URL_CREDENTIALS.search(str(url or ""))
        if m and ":" in m.group("cred"):
            values.append(m.group("cred").split(":", 1)[1])
    uniq = {v for v in values if v and len(v) >= _MIN_SECRET_LEN}
    return sorted(uniq, key=len, reverse=True)


def redact(text: Any) -> str:
    """Metindeki gizli değerleri ``***`` ile değiştirir. ``None`` → boş metin."""
    if text is None:
        return ""
    out = str(text)
    for secret in configured_secrets():
        out = out.replace(secret, MASK)
    out = _URL_CREDENTIALS.sub(lambda m: f"{m.group('scheme')}{MASK}@", out)
    out = _ASSIGNMENT.sub(lambda m: f"{m.group('key')}{MASK}", out)
    for pattern in _PATTERNS:
        out = pattern.sub(MASK, out)
    return out


def redact_data(value: Any, _depth: int = 0) -> Any:
    """Sözlük/liste/metin yapılarını özyinelemeli maskeler (anahtarlar da maskelenir)."""
    if _depth > 20:
        return MASK
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {redact(k) if isinstance(k, str) else k: redact_data(v, _depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_data(v, _depth + 1) for v in value]
    return value
