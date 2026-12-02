# H6-02 / #46 — Ön denetim (2026-12-02)

Başlangıç noktası: `main` = `46e37b4` (PR #101, H6-01 merge). Bütün bulgular kaynak kod, testler ve gerçek
çalıştırmayla doğrulandı; yalnızca issue durumuna güvenilmedi.

## Bağımlı görevlerin durumu

| Görev | GitHub durumu | Kod durumu (main) | H6-02'ye etkisi |
|---|---|---|---|
| H6-01 #45 (Merve) | Kapalı (completed), PR #101 merge `46e37b4` | `core/generation/*`, `core/tasks.py`, `AnalysisRunViewSet.create` → Celery; 0003 migration (`GENERATED`); testler geçiyor | Temel alındı. Aşağıdaki hatalar H6-02 kapsamında, sınırlı biçimde düzeltildi |
| H6-04 #48 (Merve) | Kapalı (completed), PR #100 | `agent/test_generation/validation` (34 test geçiyor); en fazla bir düzeltme | Değiştirilmedi; doğrulama sonucu fallback sınıflandırmasında kullanılıyor |
| H6-07 #76 (Reyyan) | **Açık** | Gerçek AST çıkarımı yok; üretim, H3-04 kontrollü fixture özetini (`manual_fixture_metadata`) kullanıyor | Engelleyici değil: H6-02 doğrulayıcısı ortak özet sözleşmesini (H3-04 şeması) doğrular ve #76 çıktısına aynı şekilde uygulanabilir. Gerçek kaynak kod analizi **yapılmış sayılmadı** |
| H6-03 #47 (Reyyan) | **Açık** | `GeneratedTest`/`TestExecution` modelleri H4'ten mevcut; kalıcı yürütme kaydı yok | Yeni model veya migration oluşturulmadı. Gerekli noktalar `devir-notlari.md` dosyasında |

## H6-01 (#45) karşılaştırması: 22 yapılacak / 15 kabul kriteri

H6-01'in kendi kriterleri bu issue'nun sorumluluğunda değildir. Aşağıdaki özet yalnızca H6-02'yi etkileyen
noktaları kanıtla gösterir.

| H6-01 maddesi | Gözlem |
|---|---|
| Ortak servis arayüzü (kural/LLM/hibrit), LiteLLM Groq/Gemini/Ollama | Var (`service.generate_tests`, `providers.build_client`); testler geçiyor |
| Groq Llama 3.3 70B varsayılan | Gerçek varsayılan `openai/gpt-oss-120b`; Groq listesinde Llama 3.3 70B yok (2026-12-02, `/models`) — H6-01 bunu belgelemiş |
| Fallback ve izlenebilirlik | Var. **Hata:** fallback kapalıyken LLM kullanılamazsa çalıştırma 0 testle `GENERATED` oluyordu → H6-02'de `FAILED` + `LLM_*` |
| Celery + Redis, 503 kuyruk hatası | Var. **Hata 1:** `requirements.txt` `redis>=5,<6`, kombu 5.7'nin `redis>=6.4` gereksinimiyle çakışıyor; temiz kurulumda gerçek broker'a hiç görev yayınlanamıyor (`VersionMismatch`, her istek 503). Testler eager/mock olduğu için yakalanmamıştı → `celery[redis]` ile düzeltildi. **Hata 2:** sonuç backend'ine abonelik, broker kapalıyken isteği ~19 sn bekletiyor → `ignore_result=True` |
| Tekrar eden görev kontrolü | Serializer kontrolü atomik değildi; eş zamanlı istekte DB kısıtı `IntegrityError` → 500 riski. DRF'nin otomatik benzersizlik doğrulayıcısı anlamsız bir 400 mesajı veriyordu ("H4-04 bilinen kusuru") → satır kilidi + 409 |
| Hata kayıtları | `error_message = str(exc)` (yalnızca `gsk_`/`AIza` maskeleniyordu) → güvenli katalog mesajı; teknik ayrıntı maskelenmiş ve API dışında |
| Hata sınıflandırması | `NotFound` → `auth` (yanlış), quota ile rate limit ayrımı yok, 5xx sınıfı yok → genişletildi (eski sözleşme korunarak) |
| Gerçek AST entegrasyonu (AC13) | #76 tamamlanmadığı için **karşılanmamış** (H6-01 bunu açıkça belgelemiş); H6-02'yi engellemiyor |
| Dağıtım | Geliştirme veritabanında H6-01'in `0003` migration'ı uygulanmamıştı; gerçek worker `GENERATED` yazamadı (`ck_analysis_runs_finished_iff_terminal`). `migrate` çalıştırıldı (kod değişikliği değil; dağıtım notu) |

## Başlangıç test durumu (değişiklik öncesi, aynı ortam)

| Paket | Sonuç |
|---|---|
| Backend (PostgreSQL 16) | 494 geçti, 3 atlandı (canlı Groq testleri; anahtar test ortamında tanımlı değil) |
| H6-04 doğrulama | 34 geçti |
| `manage.py check` / `makemigrations --check` | Temiz / değişiklik yok |
| Ortam | Python 3.13, Django 5.2, DRF, Celery 5.7, kombu 5.7, PostgreSQL 16, Redis 7 |

## Mimari gözlemler (kod yazmadan önce)

- Test üretimi API'si ayrı bir endpoint değildir: `POST /api/analysis-runs/` kaydı oluşturur ve görevi yayınlar.
- Merkezi bir DRF exception handler yoktu; hata gövdeleri yanıta göre farklıydı (`detail`, alan anahtarları, `error_code`).
- Frontend (`lib/api/errors.ts`) 400 gövdesinin üst düzey anahtarlarını alan hatası olarak okur; `code` alanını hesap kilidi ve token yenileme için kullanır. Bu nedenle yeni format yalnızca **ekleme** yapacak şekilde tasarlandı.
- `test_openapi.py`, belgelenen hata örneklerini gerçek yanıtlarla birebir karşılaştırır; standart gövde OpenAPI örneklerine de aynı fonksiyondan uygulandı.
