# AI Test Üretimi Servisi — H6-01 / Issue #45

Hafta 3/5 generatörlerini (kural tabanlı, LLM, hibrit) Django/DRF backend'ine entegre eden ortak servis.
Test üretimini DRF endpoint → AnalysisRun → **Celery + Redis** → ortak servis → **#48 doğrulama/düzeltme**
→ PostgreSQL akışında asenkron çalıştırır.

## Mimari

```
core/api/views.py  AnalysisRunViewSet.create   # QUEUED kaydı + görevi kuyruğa gönderir (kuyruk hatası -> 503)
core/tasks.py      run_test_generation          # Celery görevi: durum geçişleri + kalıcılık
core/generation/
  service.py       generate_tests(...)          # yöntem seçimi + fallback + #48 doğrulama
  providers.py     build_client / LLMClient      # LiteLLM: Groq/Gemini/Ollama (tek arayüz)
  engines.py       run_rule_based / run_llm       # mevcut H3/H5 generatörlerini yeniden kullanır
  fixtures.py      load_controlled_bundle         # kontrollü fixture (endpoint özeti + ground_truth + senaryolar)
  contracts.py     GeneratedArtifact / GenerationServiceResult
```

Servis çekirdeğinde **DB erişimi yoktur** (test edilebilirlik); kalıcılık yalnızca `core.tasks`'tadır.

## Durum akışı (bu kapsam)

`QUEUED → ANALYZING → GENERATING → GENERATED` (hata: `… → FAILED`). **`GENERATED`**, üretim (+ statik
doğrulama) tamamlandığında kullanılan **terminal** durumdur; gerçek test **yürütmesi** entegre
olmadığından asla `EXECUTING`/`COMPLETED` üretilmez (üretim tamamlanması ≠ yürütme tamamlanması —
İST-14 / akademik dürüstlük). Bkz. `docs/database/schema_changes_h6_01.md`.

## Kontrollü fixture ve #76 (gerçek AST) bağımlılığı

Gerçek AST analiz motoru (#76) henüz hazır değildir. Bu kapsamda üretim girdileri depodaki **kontrollü
Django/DRF fixture**'ından gelir (endpoint özeti + bağımsız referans `ground_truth.json` + senaryolar).
#45 kabul kriteri de üretimi kontrollü fixture üzerinde ister. Yüklenen **gerçek projeden** otomatik
AST/endpoint çıkarımı **#76 tamamlanınca** `fixtures.py` adaptör sınırından bağlanacaktır; o zamana
kadar "gerçek kaynak kod analizi" tamamlanmış sayılmaz.

## LiteLLM sağlayıcıları ve model

- `GROQ` / `GEMINI` / `OLLAMA` tek arayüzden; model dizesi `"<sağlayıcı>/<model>"`.
- **Groq modeli:** Issue "Llama 3.3 70B" önerir; Groq bu modeli kaldırdığından varsayılan
  `openai/gpt-oss-120b`'dir (hesapta mevcut + H3-05/H5-05'in gerçek modeli). `GROQ_MODEL` ile değiştirin.
- **tiktoken önbelleği:** LiteLLM token sayımı için `cl100k_base` indirir; OneDrive gibi senkronlanan
  yollarda bozulur. `CUSTOM_TIKTOKEN_CACHE_DIR` kararlı bir dizine ayarlanır (settings bunu import'tan
  önce yapar; varsayılan `~/.cache/litellm_tiktoken`).

## Kontrollü fallback

LLM sağlayıcısına erişilemez (anahtar yok/geçersiz), kota/timeout/bağlantı hatası veya geçersiz çıktı
durumunda `fallback_enabled` ise **kural tabanlı** üretime düşülür; ilk istenen yöntem, fallback nedeni
ve son kullanılan yöntem `AnalysisRun.processing_metadata`'ya kaydedilir. Fallback kapalıysa yanıltıcı
başarı dönülmez.

## Doğrulama / sınırlı düzeltme (#48)

Her üretilen test `agent/test_generation/validation` (#48) modülünden geçer; sonuç (geçerli/geçersiz/
düzeltildi/doğrulanamadı), ≤1 düzeltme ve hata metadata'sı `GeneratedTest` alanlarına eşlenir
(`validation_status`, `validation_errors`, `repair_count`, `generation_metadata`). Doğrulama #45'te
yeniden geliştirilmez.

## Çalıştırma

```bash
# 1) Redis (broker)  — örn. Docker:
docker run -d -p 6379:6379 redis:7
# 2) Celery worker (backend/ içinde):
celery -A config worker -l info
# 3) Django API:
python manage.py runserver
```

Testlerde/CI'da broker gerekmez: `CELERY_TASK_ALWAYS_EAGER=True` ile görev senkron çalışır. Gerçek LLM
koşusu için `GROQ_API_KEY` `.env`'de tanımlı olmalıdır (repoya yazılmaz).

## API

`POST /api/analysis-runs/` gövde: `{"project": <id>, "method": "RULE_BASED|DIRECT_LLM|HYBRID",
"llm_provider": "GROQ", "llm_model": "openai/gpt-oss-120b", "fallback_enabled": true}`.
Yanıt 201: AnalysisRun detayı (asenkronda `QUEUED`, eager'da `GENERATED`). Kuyruğa alınamazsa 503 +
`error_code: QUEUE_ERROR` (çalıştırma `FAILED`). Örnekler: `examples/` (gerçek koşudan).
