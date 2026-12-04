"""Test üretimi hata sınıfları → AnalysisRun hata kodu ve güvenli kullanıcı mesajı — H6-02 / Issue #46.

Arka plan görevinde oluşan hatalar (görev kuyruğa alındıktan sonra) HTTP yanıtını geriye dönük
değiştirmez; ``AnalysisRun.error_code`` / ``error_message`` üzerinden izlenir. ``error_message`` API'de
görünür olduğu için **her zaman bu katalogdan** gelir; ham istisna metni (``str(exc)``) yalnızca maskelenmiş
olarak sunucu loguna ve API'de gösterilmeyen ``processing_metadata["failure"]`` alanına yazılır.
"""
from __future__ import annotations

#: LLMProviderError.kind → AnalysisRun.error_code
LLM_KIND_CODES = {
    "auth": "LLM_AUTH",
    "quota": "LLM_QUOTA",
    "rate_limit": "LLM_RATE_LIMIT",
    "timeout": "LLM_TIMEOUT",
    "connection": "LLM_CONNECTION",
    "service_unavailable": "LLM_UNAVAILABLE",
    "model_not_found": "LLM_MODEL_NOT_FOUND",
    "bad_request": "LLM_BAD_REQUEST",
    "invalid_output": "LLM_INVALID_OUTPUT",
    "other": "LLM_ERROR",
}

#: AnalysisRun.error_code → kullanıcıya gösterilebilir güvenli mesaj
FAILURE_MESSAGES = {
    "QUEUE_ERROR": "Test üretimi görevi kuyruğa alınamadı; lütfen daha sonra tekrar deneyin.",
    "TASK_ERROR": "Test üretimi beklenmeyen bir hata nedeniyle tamamlanamadı.",
    "TASK_TIMEOUT": "Test üretimi zaman sınırını aştı ve durduruldu.",
    "TASK_LOST": "Test üretimi zamanında tamamlanmadı (işçi kesintisi veya zaman aşımı); kayıt sonlandırıldı.",
    "GENERATION_EMPTY": "Test üretimi hiçbir test üretemedi.",
    "AST_NOT_AVAILABLE": "Endpoint/AST analizi çıktısı bulunamadı; test üretilemedi.",
    "AST_NO_ENDPOINTS": "Analizde test üretilebilecek (GET/POST/PUT/PATCH/DELETE) endpoint bulunamadı.",
    "AST_INVALID": "Endpoint/AST analizi çıktısı geçersiz veya tutarsız.",
    "AST_PROJECT_MISMATCH": "Endpoint/AST analizi çıktısı bu projeye ait değil.",
    "REFERENCE_INVALID": "Bağımsız referans gereksinim verisi geçersiz.",
    "REFERENCE_MISSING": "Projenin bağımsız referans gereksinimi (erişim kuralı) yok; beklenen sonuç uydurulmadan test üretilemez.",
    "FIXTURE_DATA_MISSING": "Analiz edilen projede test verisi (kullanıcı/kaynak fixture JSON'u) bulunamadı.",
    # H7-05 (H703-D07): referans geçerli ama hiçbir vaka bu projede üretilebilir değil (desteklenmeyen uç ve
    # eksik veri gibi farklı nedenler birlikte); nedenler hata ayrıntısında listelenir.
    "NO_APPLICABLE_CASES": "Referans geçerli, ancak hiçbir vaka bu projede üretilebilir değil (desteklenmeyen uç veya eksik test verisi).",
    "LLM_AUTH": "LLM sağlayıcısında kimlik doğrulama veya yapılandırma hatası.",
    "LLM_QUOTA": "LLM sağlayıcısının kullanım kotası aşıldı.",
    "LLM_RATE_LIMIT": "LLM sağlayıcısının istek hızı sınırına ulaşıldı.",
    "LLM_TIMEOUT": "LLM sağlayıcısı zamanında yanıt vermedi.",
    "LLM_CONNECTION": "LLM sağlayıcısına bağlanılamadı.",
    "LLM_UNAVAILABLE": "LLM sağlayıcısı geçici olarak kullanılamıyor.",
    "LLM_MODEL_NOT_FOUND": "Seçilen model sağlayıcıda bulunamadı.",
    "LLM_BAD_REQUEST": "LLM sağlayıcısı isteği reddetti.",
    "LLM_INVALID_OUTPUT": "Model geçerli bir Pytest çıktısı üretmedi.",
    "LLM_ERROR": "LLM sağlayıcısında beklenmeyen bir hata oluştu.",
}


def llm_error_code(kind: str) -> str:
    return LLM_KIND_CODES.get(kind, "LLM_ERROR")


def failure_message(code: str) -> str:
    return FAILURE_MESSAGES.get(code, FAILURE_MESSAGES["TASK_ERROR"])
