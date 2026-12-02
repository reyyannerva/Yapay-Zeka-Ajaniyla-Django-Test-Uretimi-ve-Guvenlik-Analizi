"""Log kayıtlarından gizli değerleri temizleyen filtre — H6-02 / Issue #46.

Teknik teşhis için gereken bilgi (istisna türü, yığın izi, istek kimliği) korunur; yalnızca gizli
değerler maskelenir. Yığın izi ``exc_text`` olarak önceden biçimlendirilip maskelenir, böylece
formatter ham istisna mesajını yeniden üretmez. Her kayda ``request_id`` alanı eklenir.
"""
from __future__ import annotations

import logging

from .redaction import redact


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
        if not hasattr(record, "request_id"):
            from core.api.errors import current_request_id
            record.request_id = current_request_id() or "-"
        return True
