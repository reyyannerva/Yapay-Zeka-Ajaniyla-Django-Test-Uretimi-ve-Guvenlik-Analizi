"""Log kayıtlarından gizli değerleri temizleyen filtre — H6-02 / Issue #46.

Teknik teşhis için gereken bilgi (istisna türü, yığın izi, istek kimliği) korunur; yalnızca gizli
değerler maskelenir. Yığın izi ``exc_text`` olarak önceden biçimlendirilip maskelenir, böylece
formatter ham istisna mesajını yeniden üretmez. Her kayda ``request_id`` alanı eklenir.

H8-04 / #61: yapılandırılmış olay alanları (``record.fields``, bkz. ``core.observability.log_event``) da
aynı kurallarla maskelenir.
"""
from __future__ import annotations

import logging
import re

from .redaction import MASK, redact, redact_data

# Olay alanının adı hassas bir değerle bitiyorsa (refresh_token, smtp_password, prompt…) değer biçiminden bağımsız
# maskelenir; ``prompt_version``/``total_tokens`` gibi teşhis alanları etkilenmez.
_SENSITIVE_FIELD = re.compile(r"(?i)(^|_)(password|passwd|parola|secret|token|api_?key|authorization|cookie|"
                              r"credentials?|prompt|source_code)$")


def _redact_fields(fields: dict) -> dict:
    out = {}
    for key, value in fields.items():
        out[key] = MASK if isinstance(key, str) and _SENSITIVE_FIELD.search(key) and value not in (None, "") \
            else redact_data(value)
    return out


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # biçimlendirme hatası: kaydı düşürmeden ham mesajı kullan
            message = str(record.msg)
        record.msg = redact(message)
        record.args = ()
        if record.exc_info:
            if not record.exc_text:
                record.exc_text = logging.Formatter().formatException(record.exc_info)
            record.exc_text = redact(record.exc_text)
            record.exc_info = None
        if record.stack_info:
            record.stack_info = redact(record.stack_info)
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict) and fields:
            record.fields = _redact_fields(fields)
        if not hasattr(record, "request_id"):
            from core.api.errors import current_request_id
            # django.request kayıtları (4xx/5xx) ara katman bağlamı kapandıktan sonra yazılır; kimlik kaydın
            # taşıdığı istek nesnesinden alınır (H8-04 / #61).
            record.request_id = (current_request_id() or getattr(getattr(record, "request", None), "request_id", None)
                                 or "-")
        return True
