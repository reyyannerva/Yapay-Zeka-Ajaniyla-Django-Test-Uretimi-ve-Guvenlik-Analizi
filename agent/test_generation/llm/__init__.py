"""LLM tabanlı Pytest üretim prototipi — H3-05 / Issue #31.

Groq üzerinden açık-ağırlıklı bir dil modeli (LiteLLM ile; varsayılan gpt-oss-120b — Issue #31
"Llama 3.3 70B" dese de bu model Groq'ta erişilemediğinden) kullanarak, H3-04'ün ortak endpoint
özeti ve H3-03'ün bağımsız referans gereksinimlerinden çalıştırılabilir Pytest testleri üretir.
Kural tabanlı baseline (H3-04) ile aynı girdi sözleşmesini, sınıflandırmayı ve rapor
yapısını kullanır; böylece H3-06 karşılaştırması adildir.

Not: Bu modül gizli bilgi (API anahtarı) içermez; anahtar ortam değişkeninden/.env'den okunur.
"""

VERSION = "1.0.0"
#: Ürünün varsayılan istem sürümü (sürüm seçimi: docs/audit/week-01-07/istem-deneyleri.md).
#: pytest_v2: geliştirme matrisinde (qwen2.5-coder:1.5b, 47400851466 ve 47406266425) eşleştirilmiş 34 vakada
#: 26/34 doğru sonuç verdi; pytest_v3 15/34'e geriledi (model kimlik satırını atladı), bu yüzden varsayılan
#: değildir. Diğer sürümler LLM_PROMPT_VERSION ile seçilir.
PROMPT_VERSION = "pytest_v2"
PROMPT_VERSIONS = ("pytest_v1", "pytest_v2", "pytest_v3", "pytest_v4", "pytest_v5_scaffold")
#: İskelet destekli sürümler doğrudan LLM olarak raporlanmaz.
SCAFFOLD_ASSISTED = frozenset({"pytest_v5_scaffold"})
