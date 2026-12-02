# H6-06 — AI servis entegrasyonunun uçtan uca kontrolü (Issue #50)

Hafta 6 bileşenlerinin (H6-01 üretim, H6-02 API doğrulama/hata yönetimi, H6-03 kayıtlar, H6-04 doğrulama/onarım,
H6-07 AST) gerçek PostgreSQL + Redis + Celery üzerinde **birlikte** çalıştığının kanıtı. Yeni servis yazılmadı;
entegrasyonda bulunan tek kritik kusur (aşağıda §2) küçük bir bağdaştırıcıyla giderildi.

Belgeler: bu dosya (mimari, kurulum, akış, örnekler) · [`izlenebilirlik.md`](izlenebilirlik.md) (T01–T22,
AC01–AC15, 12 ister) · [`test-sonuclari.md`](test-sonuclari.md) (komutlar, sonuçlar, H6-05 karşılaştırması,
Hafta 6 denetimine devir notu). Kanıtlar: [`evidence/`](evidence/).

## 1. Akış

```
Frontend / API istemcisi
  │ POST /api/projects/ (ZIP)          → arşiv doğrulaması (H4)
  │ POST /api/reference-requirements/  → bağımsız referans (ACCESS_RULE / ROLE), sıkı şema (H6-02)
  │ POST /api/analysis-runs/           → yöntem/sağlayıcı/model doğrulaması, referans çakışması (H6-02)
  ▼
AnalysisRun QUEUED (+ requirements_snapshot dondurulur) ──delay()──► Redis ──► Celery worker
  ▼  (celery_task_id kayda yazılır; kuyruk hatası → 503 + FAILED/QUEUE_ERROR)
ANALYZING: gerçek AST (H6-07) → ast_results + Endpoint satırları
           → referans kaynağı seçimi (H6-06, §2) → H6-02 özet doğrulaması (AST_*)
GENERATING: H6-01 üretimi (RULE_BASED | DIRECT_LLM | HYBRID; LiteLLM: Groq/Gemini/Ollama; fallback)
           → H6-04 doğrulama (sözdizimi, Pytest yapısı, referans uyumu, ≤1 onarım)
           → H6-03 kayıtları (GeneratedTest, LlmCall, Endpoint bağı) — tek transaction
GENERATED (üretildi, ÇALIŞTIRILMADI; TestExecution yok)  |  FAILED (+ güvenli mesaj, error_code)
```

`GENERATING → GENERATED` aynı veritabanı işleminde yazıldığından API yoklamasıyla genellikle yalnızca son durum
görülür; ara durumlar `post_save` enstrümantasyonuyla doğrulandı (`test_state_transitions_are_observed_in_order`:
`ANALYZING → GENERATING → GENERATED`), zaman damgaları `created_at ≤ started_at ≤ finished_at` (E-05).

## 2. Kritik bulgu: `FIXTURE_DATA_MISSING` / yalnızca sample_app'e bağımlılık

**Kök neden.** H6-07 sonrasında AST gerçek projeden çıkarılıyordu, fakat beklenen sonuçlar her zaman
`benchmarks/reference_cases/ground_truth.json` + `scenarios.json` (yalnızca H3-01 `sample_app` için yazılmış) dosyalarından
okunuyordu; projenin kendi `ReferenceRequirement` kayıtları yalnızca çakışma kontrolü ve anlık görüntü için
kullanılıyordu. Sonuç: başka bir projede ya `FIXTURE_DATA_MISSING` (fixture yok) ya da hiçbir senaryo eşleşmediği için
`GENERATION_EMPTY` alınıyordu; ürün fiilen yalnızca `sample_app` ile test üretebiliyordu.

**Düzeltme (H6-06, küçük entegrasyon düzeltmesi).** `backend/core/generation/project_reference.py` +
`ast_input.py` referans kaynağı seçimi — sessiz fallback yoktur:

| Durum | Davranış | Kod/sonuç |
|---|---|---|
| 1. Bağımsız referansı olmayan proje | Anlık görüntüde etkin `ACCESS_RULE` yok ve kaynak `sample_app` ile birebir aynı değil | `FAILED` / `REFERENCE_MISSING` (yeni kod), test yok |
| 2a. Geçersiz/eksik referans JSON'u | Yüklemede reddedilir (TRACE metodu, tanımsız alan, eksik alan) | `400 validation_error`, veritabanına yazılmaz |
| 2b. Geçerli ama projeyle eşleşmeyen referans | Hiçbir kural AST uçlarına çözülemez | `FAILED` / `REFERENCE_INVALID` + tanı (`UNRESOLVED_ROUTE`…) |
| 2c. Kısmen eşleşen referans | Eşleşenler üretilir; eşleşmeyen/bilinmeyen rol/şablon yol/desteklenmeyen uç **atlandı** olarak kaydedilir | `GENERATED`; `inputs.reference.entries[].status = SKIPPED` |
| 3. Geçerli referans, fixture verisi yok | AST çalışır, `Endpoint` kaydı oluşur | `FAILED` / `FIXTURE_DATA_MISSING` |
| 4. `sample_app` (referanssız) | Yalnızca AST'nin okuduğu dosyaların içerik özeti depodaki `sample_app` ile **birebir** aynıysa H3-03 ground truth | `GENERATED`, 38 test; değiştirilmiş kopya → `REFERENCE_MISSING` |
| — Referansı olan herhangi bir proje (sample_app dahil) | Beklenen sonuçlar yalnızca projenin referansından | `inputs.reference.source = project_reference` |

Kurallar: beklenen durum kodu yalnızca `expected_status_by_role`'dan gelir (AST'den türetilmez); rol adı
(`anonim/kullanici/sahip/yonetici` veya İngilizce karşılıkları) kanonik role eşlenir; kullanıcı projenin fixture'ından
`is_staff` ve sahip alanına göre deterministik seçilir; istek gövdesi uydurulmaz. Ayrıca H3-04 planlayıcısındaki
`fixture_ref.article` sabiti `fixture_ref.<model>` olarak genelleştirildi (sample_app davranışı aynı; 132 paket testi geçer).

## 3. Projeler, referanslar ve test verisi

| Proje | Yol | Referans | Not |
|---|---|---|---|
| `sample_app` (H3-01) | `benchmarks/drf_fixtures/sample_app` | H3-03 ground truth (referanssız) veya `backend/core/tests/ast_projects/references/sample_app.json` (H3-03 değerlerinden aktarılmış) | değiştirilmedi |
| `kutuphane_api` (H6-06, yeni) | `backend/core/tests/ast_projects/kutuphane_api` | `backend/core/tests/ast_projects/references/kutuphane_api.json` (gereksinim olarak yazıldı; AST'den türetilmedi) | Farklı URL (`/api/kitaplar/`, `/api/istatistik/`), view (`KitapViewSet`, `IstatistikView`), model (`kutuphane.Kitap`, sahip alanı `sahip`), özel izin (`SahibiVeyaSaltOkunur`) |
| H5-06 demo | `docs/demo/h5-06/demo-verileri/ornek-proje.zip` | `docs/demo/h5-06/demo-verileri/referans-gereksinimler.json` | Fixture eklendi; referans arayüz biçimine getirildi (bkz. §7) |

`kutuphane_api` AST sonucu ([`evidence/kutuphane_ast_report.json`](evidence/kutuphane_ast_report.json)): 4 uç,
8 işlem (GET 4, POST/PUT/PATCH/DELETE 1'er); kimlik doğrulama gereksinimi `null`, nesne izni `unknown` (özel izin
gövdesi yorumlanmaz — kesin bilgi gibi sunulmaz); `/api/` (DRF kökü) ve `/api/istatistik/` (model yok) desteklenmeyen
uç olarak işaretlenir ve KTP-07 için test üretilmez.

## 4. Kurulum ve çalıştırma

Ön koşul: PostgreSQL ayakta, `backend/.env` hazır, `redis-server` kurulu (Python 3.13, Node 20+).

```bash
cd backend && python -m pytest -q core/tests/test_h6_06_end_to_end.py
```

```bash
python docs/integration/h6-06/scripts/real_integration.py --groq
```

```bash
python docs/integration/h6-02/scripts/real_integration.py --groq
```

```bash
bash e2e/h5-03/run.sh
```

`real_integration.py` gerçek Redis (6393), gerçek Celery worker ve `runserver` (8033) başlatır, sonda kullanıcı/
projeleri siler. `--groq` yalnızca 3 senaryoluk HYBRID çağrısı yapar; anahtar süreç ortamında yoksa ağ proxy'sinin
eklediği yer tutucu kullanılır, anahtar hiçbir çıktıya yazılmaz. Gemini anahtarsız bırakılır, Ollama kapalı bir porta
(`127.0.0.1:9`) yönlendirilir: kota tüketilerek hata üretilmez.

## 5. Örnek API istek/yanıtları ([`evidence/api_examples.json`](evidence/api_examples.json))

```http
POST /api/reference-requirements/   {"project": 12, "requirement_code": "KTP-04", "category": "ACCESS_RULE", ...}
→ 201

POST /api/reference-requirements/   {..., "specification": {"method": "TRACE", ...}}
→ 400 {"code": "validation_error", "detail": "Gönderilen veriler doğrulanamadı.",
       "errors": {"specification": {"method": ["\"TRACE\" geçerli bir seçim değil."]}}}

POST /api/analysis-runs/   {"project": 12, "method": "RULE_BASED"}
→ 201 {"status": "QUEUED", "celery_task_id": "eee7d442-…"}           (API = PostgreSQL)

GET /api/analysis-runs/67/
→ 200 {"status": "GENERATED", "error_code": "", "generated_test_count": 12, "started_at": "…", "finished_at": "…"}

GET /api/analysis-runs/<referanssız proje>/
→ 200 {"status": "FAILED", "error_code": "REFERENCE_MISSING",
       "error_message": "Projenin bağımsız referans gereksinimi (erişim kuralı) yok; beklenen sonuç uydurulmadan test üretilemez."}

POST /api/analysis-runs/ (OLLAMA, fallback kapalı, sağlayıcı erişilemez) → 201, ardından
GET → {"status": "FAILED", "error_code": "LLM_CONNECTION", "error_message": "LLM sağlayıcısına bağlanılamadı."}

POST /api/analysis-runs/ (B kullanıcısı, A'nın projesi) → 400 {"errors": {"project": ["Geçersiz pk …"]}}
GET  /api/analysis-runs/<A'nın kaydı>/ (B) → 404
```

## 6. Yöntemler, sağlayıcılar, doğrulama, fallback, sahiplik

| Konu | Gerçek kanıt | Test double / birim kanıt |
|---|---|---|
| RULE_BASED | E-05 (kütüphane, 12 test, 5 metot, hepsi `Endpoint`'e bağlı), E-07 (sample_app 38) | `test_second_project_generates…` |
| DIRECT_LLM (Groq) | H6-02 R-09: gerçek AST (demo) → Groq → 3 test `GENERATED`; R-08 `LLM_MODEL_NOT_FOUND` | `test_direct_llm_on_second_project…` (sahte istemci) |
| HYBRID (Groq) | E-08: gerçek AST (kütüphane) → Groq → 3 LLM testi `VALID`, 3 `LlmCall` SUCCESS (token ile), sağlayıcı/model kayıtlı | `test_hybrid_replaces_invalid_llm_output…` |
| Gemini | E-09: anahtar yok → `auth` sınıfı, kural tabanlı fallback; tek `LlmCall` ERROR; H6-02 R-12 canary maskeleme | `test_unconfigured_gemini_is_controlled_fallback` |
| Ollama | E-10: erişilemez → `FAILED/LLM_CONNECTION`, test yok | — |
| Kota/zaman aşımı/geçersiz çıktı | Gerçek kota tüketilmedi | `test_timeout_without_fallback…`, `test_unrepairable_llm_output…`, H6-02 `test_h6_02_llm_errors.py` |
| Onarım (≤1) | — (gerçek koşularda biçim hatası gözlenmedi) | `test_repaired_llm_output_keeps_original_separately`: `repair_count=1`, ilk kod `original_source_code`'ta |
| Fallback metadata | E-09: `method_requested=DIRECT_LLM`, `method_used=RULE_BASED`, `error_kind=auth` | `test_connection_error_falls_back_with_full_metadata` |
| Üretim ≠ yürütme | E-05/E-07: `TestExecution` 0, durum `GENERATED` (≠ `COMPLETED`) | `test_generated_is_not_executed_or_completed` |
| Yeniden teslim | E-11: aynı görev tekrar → satır sayıları değişmedi | `test_redelivery_does_not_duplicate_rows` |
| Geri alma | — | `test_persistence_failure_rolls_back_tests` (kısmi test kaydı kalmaz, `TASK_ERROR`) |
| Sahiplik | E-06: B → A'nın analiz/test/referans/projesi 404, üretim başlatma 400, kayıt yok | `test_second_user_cannot_reach…` |
| Sızıntı | E-13/E-14: proje ayarlarındaki sentetik gizli değerler ve parola/JWT API, PostgreSQL, loglarda yok | `test_secrets_in_second_project_never_leak` |

## 7. Demo uyumu (H5-06)

* `ornek-proje.zip` / `ornek-proje/`: `magaza/fixtures/{kullanicilar,makaleler}.json` eklendi (kod değişmedi).
* `referans-gereksinimler.json`: arayüzün kabul ettiği nesne dizisine dönüştürüldü (`aciklama`/`source:
  PROJECT_REQUIREMENT` gibi API'nin reddettiği alanlar çıkarıldı; `{id}` şablonu → `/api/articles/1/`); beklenen
  durum kodları değiştirilmedi.
* Sonuç: demo arşivi + referans → gerçek AST ile `GENERATED` (5 metot); referanssız → `REFERENCE_MISSING`
  (`test_h5_06_demo_*`, H6-02 R-06 = 20 test). H6-07 provasındaki "fixture yok" senaryosu fixture'lar bellekte
  çıkarılarak korunur. `docs/demo/h5-06/README.md` adım 5 güncellendi.
* E2E (`e2e/h5-03`): referans JSON örneği sample_app'in gerçek ucunu (`/api/articles/`, H3-03 değerleri) hedefleyecek
  biçimde güncellendi (önce `/api/siparisler/` idi; gerçek akışta `REFERENCE_INVALID` üretirdi).

## 8. Sınırlılıklar

1. Referans sözleşmesinde istek gövdesi yoktur; başarılı POST/PUT için gövde uydurulmaz (testler boş gövdeyle üretilir;
   bu tür beklentiler yürütmede 400 ile çelişebilir — yürütme motoru H6 kapsamı dışında).
2. Referans uç noktası somut yol olmalıdır (`/api/x/1/`); `{pk}` şablonu atlanır ve raporlanır.
3. LLM istem şablonu (H3-05) "makale fixture'ları" ifadesini içerir; proje bağımsız alanlar (url adı, pk, kullanıcı,
   beklenen durum) doğru aktarılır, istem metni değiştirilmedi (deney sürümüyle uyum).
4. `REFERENCE_MISSING` istek anında değil `ANALYZING` aşamasında belirlenir (sample_app kimliği AST okumasını gerektirir);
   kayıt `FAILED` olarak standart hata alanlarıyla sorgulanır.
5. Gerçek Pytest yürütmesi yoktur; hiçbir kayıt `COMPLETED` veya PASS olarak gösterilmez.
6. Gemini ve Ollama için gerçek başarılı çağrı yapılamadı (anahtar/servis yok); yalnızca kontrollü hata/fallback.
