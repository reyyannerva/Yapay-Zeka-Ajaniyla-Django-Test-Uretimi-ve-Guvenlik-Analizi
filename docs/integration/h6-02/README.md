# H6-02 / Issue #46 — Girdi doğrulama ve API hata yönetimi

AI test üretimi API'sine (`POST /api/analysis-runs/`) ve ilişkili uç noktalara gelen istekler artık
güvenli ve tutarlı biçimde doğrulanıyor. Hatalar sınıflandırılıp standart, sızıntısız yanıtlara çevriliyor;
Celery/LLM hatalarında yanıltıcı başarı oluşmuyor.

## Belgeler

| Belge | İçerik |
|---|---|
| [on-denetim.md](on-denetim.md) | H6-01/H6-03/H6-04/H6-07 durumu, H6-01'de bulunan hatalar, başlangıç test durumu |
| [api-sozlesmesi.md](api-sozlesmesi.md) | Standart hata gövdesi, HTTP durum matrisi, doğrulama kuralları, sağlayıcı/model izin listesi, görev hata kodları, AST/referans doğrulaması, maskeleme, Celery |
| [api-ornekleri.md](api-ornekleri.md) | Başarılı ve başarısız istek-yanıt örnekleri (testlerle doğrulanmış gerçek gövdeler) |
| [test-sonuclari.md](test-sonuclari.md) | Yeni testler, gerçek entegrasyon (Redis/Celery/Groq), regresyon sonuçları |
| [izlenebilirlik.md](izlenebilirlik.md) | 17 yapılacak / 11 kabul kriteri / 8 ister ↔ kod ↔ test |
| [test-kapsami-ve-senaryo-sayilari.md](test-kapsami-ve-senaryo-sayilari.md) | Hocanın "38 test" geri bildirimi, 55 benzersiz senaryo, 100 senaryo hedefi |
| [devir-notlari.md](devir-notlari.md) | H6-03 (doğrulanmış model/metadata envanteri ve boşluklar), H6-05, H6-07 için arayüzler ve dağıtım notları |
| [nihai-denetim.md](nihai-denetim.md) | PR #102 sonrası nihai denetim: frontend `GENERATED` düzeltmesi, E2E 30/30, test kalite denetimi, Celery tutarlılığı, nihai regresyon |
| [scripts/real_integration.py](scripts/real_integration.py) · [evidence/](evidence/) | Gerçek bileşenlerle entegrasyon provası ve sonuç kaydı |

## Teknik yaklaşım (özet)

- **Tek kaynaklı hata biçimi.** `core/api/errors.py` içindeki `standardize_error_body`; bunu DRF exception handler, `/api/` middleware'i, JSON 404/500 işleyicileri ve OpenAPI örnekleri kullanır. Mevcut alanlar korunur (frontend uyumu); `code` her zaman, `errors` alan hatalarında, `request_id` 5xx'te.
- **İstek doğrulama.** Katı `AnalysisRunCreateSerializer`: bilinmeyen alan reddi, tür/null/boş kontrolü, yöntem↔sağlayıcı↔model tutarlılığı. Ayrıca `core/generation/policy.py`: sunucu tarafı model izin listesi ile model biçimi ve sağlayıcı uyumu.
- **Girdi doğrulama.** `core/generation/inputs.py` endpoint/AST özetini H3-04 şemasıyla yeniden kullanarak sınıflandırır; referans kuralları arasındaki çelişkileri bulur.
- **Hata sınıflandırması.** Sağlayıcı istisnaları 10 sınıfa ayrılır (`providers.classify_exception`). Görev hataları `core/generation/failures.py` kataloğundaki kod ve güvenli mesajla kaydedilir.
- **Celery tutarlılığı.** Proje satır kilidi + 409, commit sonrası yayın, 503 + `QUEUE_ERROR`, `ignore_result`, yeniden teslimde çoğaltma yok.
- **Maskeleme.** `core/security/redaction.py` (yapılandırılmış gizli değerler + desenler) ve `core/security/logging.py` (log filtresi, `request_id`).
- **Yeniden geliştirilmeyenler.** H6-01 üretim/fallback motoru, H6-04 doğrulama/düzeltme, H6-03 kayıt altyapısı, H6-07 AST. Yeni model veya migration yok; frontend tasarımı değişmedi.

## Davranış değişiklikleri (geriye dönük uyumluluk)

| Önce | Sonra | Gerekçe |
|---|---|---|
| Projede aktif analiz varken ikinci istek **400** + "project alanları benzersiz bir set yapmak gerekir." (H4-04'te bilinen kusur) | **409** `active_run_exists` | Issue'nun 409 tanımı; eş zamanlı istekte 500 riskini de giderir |
| Herhangi bir `llm_model` dizesi kabul ediliyordu | Sunucu tarafı izin listesi (`GROQ_ALLOWED_MODELS`…; varsayılan Groq: `openai/gpt-oss-120b`) | Bilinmeyen/izinsiz model reddi (T04). Groq'ta artık bulunmayan `llama-3.3-70b-versatile` varsayılan listede değil; frontend örnek metni güncellendi |
| Tanımsız alanlar (`owner`, `api_key`, …) sessizce yok sayılıyordu | 400 "Bu alan kabul edilmez." | Manipülasyon girişimleri görünür olsun |
| Hata gövdelerinde `code` yalnızca bazı yanıtlardaydı | Her hata yanıtında `code`; 400'lerde `errors`; giriş istek sınırında `code: throttled` + `retry_after_seconds` | Standart biçim (T10) |
| Fallback kapalıyken LLM hatası → 0 testle `GENERATED` | `FAILED` + `LLM_*` | Yanıltıcı başarı yok (İST-14) |
| `error_message = str(exc)` | Katalog mesajı; teknik ayrıntı maskeli ve API dışında | Sızıntı önleme (T12) |
| `requirements.txt`: `redis>=5,<6` | `celery[redis]>=5.4,<6` | kombu 5.7 ile çakışma gerçek broker'ı devre dışı bırakıyordu |
| Takılı aktif kayıt (worker çökmesi, hard limit) projeyi kalıcı 409'a kilitleyebiliyordu | `ANALYSIS_STALE_AFTER_SECONDS` sonrası yeni istek geldiğinde `FAILED`/`TASK_LOST` | Durum tutarlılığı (T14) |
| Celery worker kök logger'ı devralıp maskeleme filtresini düşürüyordu | `CELERY_WORKER_HIJACK_ROOT_LOGGER = False` | Worker loglarında da maskeleme (T13) |

Değiştirilen mevcut testler (4 satır, hepsi yukarıdaki kasıtlı değişikliklerden):
- `test_analysis_api.py`: 400 → 409; `"llama"` → izinli model.
- `conftest.py`: testler arası istek sınırı önbelleği temizleniyor (yeni autouse fixture; mevcut testlerin davranışı değişmedi).
- `e2e/h5-03/run_e2e.cjs`: model örneği `llama-3.3-70b-versatile` → `openai/gpt-oss-120b`.
- `test_h5_03_integration.py`: `"ornek-model"` → izinli model.
- `test_openapi.py`: "Projede aktif analiz var" 400 → 409; 413 gövdesinde `{"code", "detail"}`.

## Çalıştırma

```bash
cd backend && python -m pytest -q -p no:cacheprovider core/tests/test_h6_02_*.py
```
```bash
cd backend && python -m pytest -q -p no:cacheprovider
```
```bash
python docs/integration/h6-02/scripts/real_integration.py [--groq]
```
Gerçek entegrasyon betiği için ön koşullar: PostgreSQL, `redis-server`, `backend/.env`. `--groq` için `GROQ_API_KEY` gerekir.

## Sınırlılıklar

- **Gerçek AST analizi (#76) açık.** Endpoint özeti kontrollü fixture'dan gelir (`manual_fixture_metadata`). Doğrulayıcı sözleşme düzeyinde hazırdır, ancak yüklenen projenin kaynak kodundan çıkarım henüz yoktur.
- **Üretim girdisi = kontrollü fixture.** H6-01 üretimi projenin kendi referans kayıtlarını (`requirements_snapshot`) henüz kullanmıyor ve endpoint özeti proje kimliği taşımıyor. Bu yüzden `AST_PROJECT_MISMATCH` üretimde tetiklenemez (birim testle sınandı). Kullanıcının referans JSON'u API düzeyinde doğrulanır.
- **Frontend 5xx gövdelerini genel mesaja çevirir** (`client.ts`). `queue_unavailable` / `llm_provider_unavailable` ayrıntısı kullanıcıya gösterilmez, durum kodu ve kayıt durumu doğru kalır. Fallback'in uygulandığı bilgisi (`processing_metadata`) API'de yoktur; H6-03'e devredildi.
- **Eager/geliştirme modunda** görev isteğin içinde çalışır. Görev, hata kodu yazmadan önce bir istisna verirse kayıt `QUEUE_ERROR` olarak işaretlenebilir. Gerçek broker modunda bu yol yoktur.
- **R-12** (worker log maskelemesi, gerçek koşu): Gemini'nin gerçek hata metni anahtarı içermediğinden bu koşuda maskeleme fiilen tetiklenmedi; sızıntı olmadığı doğrulandı. Maskeleme davranışı birim testleriyle (log filtresi + worker kök logger ayarı) doğrulanır.
- **Gemini ve Ollama** için başarılı gerçek üretim yapılmadı (geçerli anahtar/yerel servis yok; Gemini'ye sahte anahtarla yapılan gerçek çağrı `LLM_AUTH` olarak sınıflandı, R-12). Bunların doğrulama ve hata yolları mock ile test edildi. Groq gerçek olarak test edildi.
- **Benzersiz üretim senaryosu 55**; ≥100 hedefi karşılanmadı. 48 yeni senaryoluk uygulanabilir plan H6-05'e devredildi (`test-kapsami-ve-senaryo-sayilari.md` §5).
- **H5-03 tarayıcı E2E** nihai denetimde gerçek Redis + Celery worker ile çalışır hâle getirildi: **30/30** (`nihai-denetim.md`).
