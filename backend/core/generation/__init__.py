"""Ortak AI test üretimi servisi — H6-01 / Issue #45.

Hafta 3/5 generatörlerini (kural tabanlı / LLM / hibrit) Django backend'inden çağrılabilen tek bir
servis arayüzünde birleştirir. LiteLLM sağlayıcı katmanı (Groq/Gemini/Ollama), kontrollü fallback,
#48 doğrulama/düzeltme entegrasyonu ve sonuç sözleşmesi burada toplanır. Celery görevi ve kalıcılık
`core.tasks`'tadır; DB erişimi servis çekirdeğinde yoktur (test edilebilirlik).
"""
