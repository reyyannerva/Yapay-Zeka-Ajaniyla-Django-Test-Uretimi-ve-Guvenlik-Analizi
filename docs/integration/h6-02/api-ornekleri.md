# H6-02 / #46 — API istek-yanıt örnekleri

Örnekler, otomatik testlerin gerçek isteklerle **birebir doğruladığı** gövdelerdir.
- Kaynak testler: `test_h6_02_*.py` ve `test_openapi.py`; bütün örnekler `docs/api/openapi.yaml` dosyasında da yer alır.
- 5xx örneklerindeki `request_id` ve kimlik değerleri örnektir.
- Token ve parola değerleri gösterilmez.

## Başarılı istekler

```http
POST /api/analysis-runs/
Authorization: Bearer <access>
Content-Type: application/json

{"project": 12, "method": "HYBRID", "llm_provider": "GROQ", "llm_model": "openai/gpt-oss-120b", "fallback_enabled": true}
```
`201 Created` · `X-Request-ID: 1f0c…` — görev kuyrukta. Gövde, H5-03 sözleşmesindeki analiz detayıdır; yeni alan eklenmedi.
```json
{"id": 41, "project": 12, "status": "QUEUED", "method": "HYBRID", "llm_provider": "GROQ",
 "llm_model": "openai/gpt-oss-120b", "fallback_enabled": true, "celery_task_id": "70047879-…",
 "error_code": "", "error_message": "", "generated_test_count": 0, "progress": {"percent": null, "…": "…"}, "…": "…"}
```
Sonraki `GET /api/analysis-runs/41/` çağrılarında durum gerçek worker ile `ANALYZING → GENERATING → GENERATED` olarak ilerler (gerçek entegrasyon R-04/R-06: 38 test üretildi).

`LiteLLM` öneki kabul edilir ve normalize edilir: `"llm_model": "groq/openai/gpt-oss-120b"` → kayıtta `openai/gpt-oss-120b`.

## Doğrulama hataları (400)

Bilinmeyen model:
```json
{"llm_model": ["'gizli-model' modeli GROQ için izinli değil. İzinli modeller: openai/gpt-oss-120b."],
 "code": "validation_error", "detail": "Gönderilen veriler doğrulanamadı.",
 "errors": {"llm_model": ["'gizli-model' modeli GROQ için izinli değil. İzinli modeller: openai/gpt-oss-120b."]}}
```
Kabul edilmeyen alan (`{"project": 12, "method": "RULE_BASED", "api_key": "x"}`):
```json
{"api_key": ["Bu alan kabul edilmez."], "code": "validation_error", "detail": "Gönderilen veriler doğrulanamadı.",
 "errors": {"api_key": ["Bu alan kabul edilmez."]}}
```
Bilinmeyen yöntem:
```json
{"method": ["\"MAGIC\" geçerli bir seçim değil."], "code": "validation_error",
 "detail": "Gönderilen veriler doğrulanamadı.", "errors": {"method": ["\"MAGIC\" geçerli bir seçim değil."]}}
```
Bozuk JSON (`{"project": 1, "method": `):
```json
{"code": "parse_error", "detail": "İstek gövdesi geçerli bir JSON değil."}
```
Başkasının projesi ve var olmayan proje aynı yanıtı alır (varlık ifşa edilmez):
```json
{"project": ["Geçersiz pk \"99999\" - obje bulunamadı."], "code": "validation_error",
 "detail": "Gönderilen veriler doğrulanamadı.", "errors": {"project": ["Geçersiz pk \"99999\" - obje bulunamadı."]}}
```
Çelişkili referans kuralı (`POST /api/reference-requirements/`):
```json
{"specification": ["GET /api/orders/ için 'user' rolünde çelişkili beklenen durum: ACC-B=403, ACC-A=200."],
 "code": "validation_error", "detail": "Gönderilen veriler doğrulanamadı.", "errors": {"specification": ["…"]}}
```

## Kimlik, yetki ve kaynak hataları

```json
// 401 — token yok
{"code": "not_authenticated", "detail": "Giriş bilgileri verilmedi."}
// 401 — geçersiz token (SimpleJWT kodu korunur; frontend token yenileme mantığı buna bağlı)
{"detail": "Verilen token hiçbir token tipi için geçerli değil", "code": "token_not_valid", "messages": ["…"]}
// 404 — başka kullanıcının analizi
{"detail": "No AnalysisRun matches the given query.", "code": "not_found"}
// 405 — PUT /api/analysis-runs/41/
{"detail": "\"PUT\" metoduna izin verilmiyor.", "code": "method_not_allowed"}
// 415 — text/plain gövde
{"detail": "İstekte desteklenmeyen medya tipi: \"text/plain\".", "code": "unsupported_media_type"}
```

## Çakışma, sınır ve servis hataları

```json
// 409 — projede aktif analiz var (eş zamanlı iki istekte de biri bunu alır)
{"code": "active_run_exists", "detail": "Bu proje için zaten aktif (sonlanmamış) bir analiz var."}
// 429 — analiz başlatma sınırı
{"detail": "Üst üste çok fazla istek yapıldı. 3599 saniye içinde erişilebilir olması bekleniyor.", "retry_after_seconds": 3599,
 "code": "throttled"}
// 503 — Redis/broker erişilemez (gerçek entegrasyon R-10; ~0,6 sn)
{"error_code": "QUEUE_ERROR", "analysis_run": {"id": 42, "status": "FAILED", "error_code": "QUEUE_ERROR",
 "error_message": "Test üretimi görevi kuyruğa alınamadı; lütfen daha sonra tekrar deneyin.", "…": "…"},
 "code": "queue_unavailable", "detail": "Test üretimi görevi kuyruğa alınamadı; lütfen daha sonra tekrar deneyin.",
 "request_id": "8b1e…"}
// 503 — sağlayıcı yapılandırılmamış ve fallback kapalı (kayıt oluşmaz)
{"code": "llm_provider_unavailable",
 "detail": "GEMINI sağlayıcısı sunucuda yapılandırılmamış ve fallback kapalı; test üretimi başlatılamaz.",
 "request_id": "…"}
// 500 — beklenmeyen hata (yığın izi, yol, istisna türü yok; ayrıntı maskelenmiş sunucu logunda)
{"code": "internal_error", "detail": "Beklenmeyen bir sunucu hatası oluştu.", "request_id": "iz-500-test-abc"}
```

## Arka plan görevi hatası (HTTP yanıtı değişmez; kayıttan izlenir)

Gerçek Groq, gerçek worker (R-08): sunucu yöneticisinin izin listesine eklediği (`GROQ_ALLOWED_MODELS`) ama sağlayıcıda bulunmayan model, `fallback_enabled=false`:
```json
GET /api/analysis-runs/43/  → 200
{"id": 43, "status": "FAILED", "method": "DIRECT_LLM", "llm_provider": "GROQ", "llm_model": "llama-3.3-70b-versatile",
 "error_code": "LLM_MODEL_NOT_FOUND", "error_message": "Seçilen model sağlayıcıda bulunamadı.", "…": "…"}
```
Ham sağlayıcı mesajı yalnızca API'de gösterilmeyen `processing_metadata["failure"]["technical"]` alanında ve maskelenmiş olarak saklanır.
