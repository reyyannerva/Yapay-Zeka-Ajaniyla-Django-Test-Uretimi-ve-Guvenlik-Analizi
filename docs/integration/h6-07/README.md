# H6-07 — Django/DRF AST Analiz Motoru ve AI Servis Entegrasyonu (Issue #76)

Bu klasör, yüklenen Django/DRF projelerini **import etmeden ve çalıştırmadan** Python `ast` modülüyle analiz
eden motoru ve bu motorun H6-01/H6-02/H6-03/H6-04 servisleriyle entegrasyonunu belgeler.

| Belge | İçerik |
|---|---|
| `README.md` (bu dosya) | Envanter ve eksiklik değerlendirmesi, mimari, desteklenen yapılar, veri sözleşmesi, örnekler, belirsizlik davranışı, entegrasyon, sınırlılıklar, H6-06 devri |
| `izlenebilirlik.md` | T01–T18, AC01–AC11 ve İST-02/03/04/06/10/14/16 izlenebilirlik tablosu |
| `test-sonuclari.md` | Testler, komutlar, regresyon sonuçları ve gerçek entegrasyon kanıtı |
| `evidence/sample_app_ast_report.json` | Gerçek worker'ın PostgreSQL'e kaydettiği AST raporu (kontrollü fixture) |
| `evidence/real_integration_results.json` | Gerçek Redis + Celery + PostgreSQL provası (13/13) |
| `scripts/real_integration.py` | Provayı yeniden üreten betik |

## 1. Envanter ve eksiklik değerlendirmesi (T01–T03, AC01)

Güncel `main` (`a21e2d9`, H6-03 ve H6-05 dahil) hedefli olarak tarandı:

| Bileşen | Durum (H6-07 öncesi) | Karar |
|---|---|---|
| Gerçek AST motoru | **Yoktu.** `ast.parse` kullanan tek kod `core/projects/structure.py` (yalnızca `INSTALLED_APPS` kontrolü) | Yeni paket: `backend/core/ast_analysis/` |
| H6-01 üretim girdisi | `experiments/h3_04_rule_based_baseline/endpoint_summary.json` — **elle hazırlanmış** (`source.kind = manual_fixture_metadata`) | Varsayılan görev yolunda gerçek AST; elle özet yalnızca açıkça ayrılmış test/deney modunda |
| H3-04 özet şeması | `source.kind` enum'unda `ast_analysis` zaten vardı | Yeniden kullanıldı; geriye uyumlu üç genişletme (§4.2) |
| `Endpoint` tablosu, `AnalysisRun.ast_results` | Vardı, **hiç doldurulmuyordu** | Dolduruluyor; yeni tablo yok |
| H6-02 `AST_*` hata kodları ve `validate_endpoint_summary` | Vardı; `AST_PROJECT_MISMATCH` yalnızca birim düzeyinde | Gerçek servis yolunda kullanılıyor |
| Hafta 1–5 AST diyagramları/deneyleri | Yalnızca sözleşme ve elle çıkarım | Sözleşme korunarak gerçek çıkarım yazıldı |

Sonuç: motor **sıfırdan geliştirildi**; mevcut doğrulama, hata kataloğu, şema, modeller ve üretim servisi yeniden kullanıldı.

## 2. Mimari

```
Project (ZIP | izinli dizin)
  └─ source.read_project ── güvenli okuma: bayt olarak, diske çıkarmadan, symlink/traversal yok, sınırlar
       └─ engine.Analyzer ── ast.parse → modül indeksi, import/göreli import/alias/star-import çözümü, MRO
            ├─ settings_scan ── DJANGO_SETTINGS_MODULE, ROOT_URLCONF, DEBUG, SECRET_KEY biçimi, REST_FRAMEWORK...
            └─ routes.RouteExtractor ── urlpatterns → include → router → view → metot → kimlik/izin → kaynak
                 └─ report.analyze_source ── ortak rapor (schema 1.0.0, deterministik)
                      └─ summary.to_endpoint_summary ── H3-04/H6-01 sözleşmesi (kind = ast_analysis)
Celery run_test_generation (ANALYZING)
  └─ generation.ast_input.prepare_ast_input
       ├─ AnalysisRun.ast_results (maskelenmiş) + Endpoint satırları (update_or_create, idempotent)
       ├─ H6-02 validate_endpoint_summary(expected_project_id, summary_project_id)
       └─ paket → generate_tests (H6-01) → H6-04 doğrulama → GeneratedTest(endpoint FK) (H6-03) → GENERATED
```

Paket dosyaları: `source.py` (güvenli kaynak), `engine.py` (indeks/çözümleme), `settings_scan.py`, `routes.py`,
`report.py`, `summary.py`, `__init__.py` (`analyze_files`, `analyze_project`, `to_endpoint_summary`).

**Güvenlik ilkeleri (T13, AC07).** Yalnızca `ast.parse` ve `ast.literal_eval`; `import`/`importlib`/`exec`/
`eval`/`compile`/`subprocess`/`manage.py`/`django.setup` yok (testle denetlenir). Hedef kod LLM'e gönderilmez;
bağımlılık kurulmaz. ZIP bellekte okunur; H4'ün `normalize_member_path` ve girdi türü denetimi yeniden kullanılır.

## 3. Desteklenen yapılar (T05–T08)

| Alan | Desteklenen | Kanıt düzeyi |
|---|---|---|
| URL | `path`, `re_path`, `url`; `include("mod")`, `include(("mod","app"), namespace=)`, `include(router.urls)`, `include([...])`, modül nesnesi; iç içe önekler; `app_name`/namespace; `urlpatterns +=`/`append`/`extend`; `format_suffix_patterns` | observed |
| Route parametresi | `<int:pk>`, `<slug:>`, `<uuid:>`, `<str:>`, `<path:>`; regex adlı grup (`\d+`, `[0-9]{4}` → int, `[-\w]+` → slug) | observed / inferred |
| Import | mutlak, göreli (`from . import views`, `from ..models`), alias (`as`), yeniden dışa aktarım, proje içi `*` | observed |
| FBV | `@api_view([...])`, `@api_view()` (GET), `require_http_methods`, `require_GET`/`require_POST`/`require_safe`, `request.method` dalları | observed / framework_rule / inferred |
| CBV | `as_view()`, `get/post/put/patch/delete`, `http_method_names` (sınıf ve `as_view(...)`), proje içi kalıtım, Django generic (`TemplateView`, `ListView`, `DeleteView`…) | observed / framework_rule |
| DRF | `APIView`, tüm generic view'lar ve kombinasyonları, `ViewSet`, `GenericViewSet` + mixin'ler, `ModelViewSet`, `ReadOnlyModelViewSet`, `SimpleRouter`/`DefaultRouter` (`trailing_slash`, `basename` türetme, API kökü), `register`, `as_view({...})` eşlemesi, `@action(detail, methods, url_path, url_name, permission_classes)` | framework_rule / observed |
| Kimlik doğrulama | `authentication_classes` (sınıf/MRO/dekoratör), `REST_FRAMEWORK.DEFAULT_AUTHENTICATION_CLASSES`, DRF varsayılanı; Django `login_required`, `LoginRequiredMixin` | observed / framework_rule |
| Yetkilendirme | `permission_classes` (action > dekoratör > sınıf > ayar > DRF varsayılanı), bileşik `|`/`&`, bilinen DRF izinleri, özel izin sınıfları, `has_object_permission`, `permission_required`, `PermissionRequiredMixin`, `staff_member_required`, `csrf_exempt` | framework_rule / unknown |
| Kaynak | `queryset` → serializer `Meta.model` → `get_object_or_404(Model, …)`; `lookup_field`; sahip alanı (`perform_create` `save(x=request.user)` veya kullanıcıya tek FK); yazılabilir alanlar (ModelSerializer + model alanları) | observed / inferred |
| settings.py | `DEBUG`, `ALLOWED_HOSTS`, `SECRET_KEY` (yalnız **tanım biçimi**), gizli adlı ayarlar, `SESSION/CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, güvenlik middleware'leri, `REST_FRAMEWORK`, `ROOT_URLCONF`, proje içi `from .base import *` | observed |

## 4. Veri sözleşmesi (T10, T11, AC08)

### 4.1 Ortak AST raporu (`schema_version 1.0.0`, `AnalysisRun.ast_results`)

Üst düzey: `schema_version`, `analyzer{name, version, mode="static_ast_no_import_no_execution"}`,
`context{project_id, analysis_run_id, source_type}`, `source{kind, sha256, python_files, fixture_files, skipped}`,
`project_root`, `settings_module(+_source)`, `root_urlconf(+_source)`, `status` (`complete|partial|failed`),
`stats{parsed_modules, endpoints, operations, methods{GET..DELETE}, unresolved, issues, settings_findings}`,
`endpoints[]`, `unresolved[]`, `settings`, `issues[]`.

Uç nokta: `endpoint_id`, `path` (`{param}` şablonu), `url_name` (namespace dahil), `route_params[{name,type,evidence}]`,
`route_source{file,line}` (göreli yol), `view{name, module, type, kind, file, line, action?}`,
`operations{METHOD: {action, action_evidence, handler{name,file,line}|null, method_evidence,
authentication{classes, classes_source, required_safe, required_unsafe, evidence}, authorization{permission_classes,
source, staff_only, object_level, django_permissions, evidence}, csrf_exempt, uncertainties}}`,
`resource{model, model_evidence, lookup_field, owner_field, owner_evidence, serializer, writable_fields,
queryset_model, uncertainties}`, `uncertainties`.

Kanıt düzeyleri: `observed`, `framework_rule`, `inferred`, `inferred_from_http_method`, `unknown`.
**Sayısal güven puanı üretilmez** (geçerli bir ölçüm yöntemi yoktur; testle denetlenir). Uç noktalar yola,
sorunlar (dosya, satır, kod) sırasına göre dizilir; zaman damgası yoktur → aynı kaynak, aynı JSON.

Örnek (gerçek çıktıdan kısaltılmış — `evidence/sample_app_ast_report.json`):

```json
{"endpoint_id": "EP-ARTICLE-PUBLISH", "path": "/api/articles/{pk}/publish/", "url_name": "article-publish",
 "route_params": [{"name": "pk", "type": "int", "evidence": "observed"}],
 "route_source": {"file": "sample_app/catalog/urls.py", "line": 21},
 "view": {"name": "ArticlePublishView", "module": "catalog.views", "type": "APIView", "kind": "drf_apiview"},
 "operations": {"POST": {"action": "custom_action", "method_evidence": "observed",
   "handler": {"name": "post", "file": "sample_app/catalog/views.py", "line": 51},
   "authentication": {"classes": ["BasicAuthentication", "SessionAuthentication"], "classes_source": "settings",
                      "required_safe": true, "required_unsafe": true, "evidence": "framework_rule"},
   "authorization": {"permission_classes": ["IsAuthenticated"], "source": "view_attribute",
                     "object_level": "none", "evidence": "framework_rule"}, "uncertainties": []}},
 "resource": {"model": "catalog.Article", "model_evidence": "inferred", "owner_field": "owner"}}
```

Kimlik/izin örnekleri (gerçek fixture'lardan, `test_h6_07_ast_engine.py` ile doğrulanır):

| Kaynak kod | Çıktı |
|---|---|
| `permission_classes = [AllowAny]` | `required_safe=false`, `required_unsafe=false`, `framework_rule` |
| `[IsAuthenticatedOrReadOnly, IsSellerOrReadOnly]` (özel sınıf yalnız `has_object_permission`) | güvenli `false`, güvensiz `true`, `object_level=custom_unverified`, `CUSTOM_PERMISSION` |
| `IsOwnerOrAdminOrReadOnly` (`has_permission` ezilmiş) | `required_*=null`, `evidence=unknown`, `CUSTOM_PERMISSION` |
| `def get_permissions(self)` | tüm metotlar `null`, `DYNAMIC_PERMISSIONS` |
| `@action(..., permission_classes=[IsAdminUser])` | `source=action`, `staff_only=true` |
| `authentication_classes = [TokenAuthentication]` | `classes=["TokenAuthentication"]`, `classes_source=view_attribute` |
| `@login_required` / `LoginRequiredMixin` | `required=true`, `source=django_decorator|django_mixin` |
| Erişim denetimi olmayan Django view | `required=null`, `NO_STATIC_ACCESS_CONTROL` (herkese açık **denmez**) |

Ayar örneği (`django_lab`, bilerek güvensiz): `DEBUG_ENABLED`, `SECRET_KEY_HARDCODED`, `ALLOWED_HOSTS_WILDCARD`,
`SESSION_COOKIE_SECURE_DISABLED`, `MIDDLEWARE_MISSING` … Her bulgu `verified_vulnerability=false` ve
"çalışma ortamı bilinmiyor" bağlamıyla verilir. `SECRET_KEY` için yalnızca `hardcoded_literal`,
`environment`, `environment_with_hardcoded_fallback`, `dynamic` türü yazılır; **değer hiçbir zaman yazılmaz**.

### 4.2 H6-01 girdi sözleşmesi (H3-04 `endpoint_summary.schema.json`)

`summary.to_endpoint_summary` raporu H3-04 özetine indirger: `source.kind="ast_analysis"`, `ast_integration=true`,
`derived_from` = gerçekten okunan dosyalar. Şemaya **geriye uyumlu** üç genişletme yapıldı (eski özetler aynen geçerlidir):

* `operations.*.authentication_required`: `boolean | null` (null = statik olarak belirlenemedi)
* `operations.*.object_permission`: enum'a `"unknown"` eklendi
* `resource.model`: `string | null` (yalnızca `supported=false` uçlarda; üretici desteklenmeyen ucu önce eler)

`intentionally_insecure` her zaman `false`'tur (bilinen kusur etiketi AST'den türetilmez/sızdırılmaz).
Metodu belirlenemeyen uç **varsayılan GET ile eklenmez**, `summary_excluded` listesine nedenle yazılır.

## 5. Belirsizlik ve hata davranışı (T12, AC06)

| Durum | Kayıt | Üretim sonucu (H6-02 kodu) |
|---|---|---|
| Sözdizimi hatalı modül | `PARSE_ERROR` (dosya/satır), `status=partial`, diğer uçlar korunur | Devam |
| Kodlama hatası | `ENCODING_ERROR` | Devam |
| Kök URLconf ayrıştırılamıyor | `ROOT_URLCONF_UNPARSEABLE`, `failed` | `AST_INVALID` |
| ROOT_URLCONF yok + birden çok aday | `ROOT_URLCONF_AMBIGUOUS` (tahmin yok) | `AST_NOT_AVAILABLE` |
| Arşiv/dizin yok, kök dışı yol, sınır aşımı | `SourceError(reason)` | `AST_NOT_AVAILABLE` |
| Hiç uç nokta yok | — | `AST_NO_ENDPOINTS` |
| Başka projenin çıktısı | `context.project_id` ≠ proje | `AST_PROJECT_MISMATCH` |
| Projede kullanıcı/kaynak fixture JSON'u yok | — | `FIXTURE_DATA_MISSING` (yeni katalog kodu) |
| Eksik include hedefi / dış URL kümesi / döngü / derinlik | `INCLUDE_TARGET_NOT_FOUND`, `EXTERNAL_INCLUDE`, `CIRCULAR_INCLUDE`, `INCLUDE_DEPTH_LIMIT` | Kısmi |
| Çözümlenemeyen view/import, desteklenmeyen taban | `UNRESOLVED_VIEW`, `UNSUPPORTED_VIEW`, `UNRESOLVED_BASE_CLASS` | Kısmi |
| Dinamik route (döngü, değişken desen, regex alternasyonu) | `DYNAMIC_ROUTE` (sahte yol üretilmez) | Kısmi |
| Gölgelenen aynı yol | `SHADOWED_ROUTE` (Django ilk eşleşmeyi kullanır) | İlk tanım |
| Dinamik izin/ayar, özel izin, özel `dispatch` | `DYNAMIC_PERMISSIONS`, `DYNAMIC_SETTINGS`, `CUSTOM_PERMISSION`, `CUSTOM_DISPATCH` | Değer `null`/`unknown` |

Hatalı her çalıştırmada `ast_results` (veya `{status: failed, error{code, reason}}`) yine kaydedilir; sahte veriye geri düşülmez.

## 6. Entegrasyon (T11, T14, T17)

* **ANALYZING**: `core/tasks.py` → `prepare_ast_input(run)`; ayar `GENERATION_INPUT_SOURCE="ast"` (varsayılan).
  `"controlled_fixture"` yalnızca açıkça ayrılmış test/deney modudur ve sonuçta `manual_fixture_metadata` olarak raporlanır.
* **Kaynak erişimi**: ZIP → `Project.source_archive` (özel depo); izinli dizin → yeni `PROJECT_SOURCE_DIRECTORY_ROOT`
  ayarı (boşsa kapalı). Sınırlar: `AST_ANALYSIS_LIMITS` (`AST_MAX_*` ortam değişkenleri).
* **Kayıtlar (H6-03)**: `AnalysisRun.ast_results` (maskelenmiş), `Endpoint` (yol × metot; `update_or_create`,
  yeniden teslimde çoğaltma yok, eski satırlar temizlenir), `GeneratedTest.endpoint` (yol+metot eşleşmesi;
  405 senaryolarında uçta o metot olmadığından bağ `NULL` kalır).
* **Migration**: `0006_endpoint_unsupported_reason_ast` yalnızca `Endpoint.unsupported_reason` seçeneklerini
  genişletir (`UNSUPPORTED_VIEW`, `UNRESOLVED_RESOURCE`, `FRAMEWORK_GENERATED`); geriye uyumlu, veri değişmez, API'de görünmez.
* **Ground truth (T11, AC09)**: `ground_truth.json` ve senaryolar yalnızca **okunur**; AST'den üretilmez. AST adaptörü
  bu dosyaları hiç açmaz. Mühürlü H3-03 `test_set.json` açılmadı. Hash değişmezliği testlerde ve provada doğrulandı.
* **E2E**: `e2e/h5-03/make_fixtures.py` artık gerçek `sample_app`'i ZIP'ler (eski küçük arşivde model ve test verisi yoktu).

Gerçek AST girdisiyle kural tabanlı üretim, elle hazırlanmış özetle **birebir aynı 38 test gövdesini** üretir
(yalnız başlıktaki girdi özetleri kaynağa göre farklıdır) — `test_ast_generation_equals_manual_baseline_test_bodies`.

## 7. Bilinen sınırlılıklar

1. Üretim için bağımsız referans (ground truth + senaryolar) yalnızca kontrollü `sample_app` için vardır. Başka bir
   proje AST ile analiz edilir ve `Endpoint`/`ast_results` kaydı oluşur, ancak uygun referans olmadan test üretilemez:
   fixture verisi yoksa `FIXTURE_DATA_MISSING`, varsa eşleşmeyen senaryolar nedeniyle `GENERATION_EMPTY`.
   H5-06 demo arşivi (`ornek-proje.zip`) bu nedenle artık `FIXTURE_DATA_MISSING` ile **dürüstçe** başarısız olur.
   **H6-06 (#50) güncellemesi:** üretim artık projenin kendi `ACCESS_RULE` referanslarını kullanır; referanssız
   proje `REFERENCE_MISSING`, eşleşmeyen referans `REFERENCE_INVALID` verir. Demo arşivine fixture eklendi ve demo
   referans JSON'u ile `GENERATED` üretir (bkz. `docs/integration/h6-06/README.md`).
2. Özel izin sınıflarının `has_permission` gövdesi yorumlanmaz (`unknown`); `get_permissions`, `get_queryset`,
   `get_serializer_class`, `dispatch` gibi çalışma zamanı mantığı çözülmez.
3. Kalıtım MRO'su yaklaşık hesaplanır (soldaki taban öncelikli); metasınıf/dekoratörle eklenen davranış görülmez.
4. Üçüncü parti URL kümeleri (`admin.site.urls`, `django.contrib.auth.urls`) ve özel path dönüştürücüleri analiz edilmez/`str` sayılır.
5. Router `lookup` değeri DRF'te `[^/.]+` (str) kabul eder; model otomatik birincil anahtarsa test verisi için `int` çıkarılır (`inferred`).
6. Django (DRF olmayan) view'lar raporlanır, fakat kural tabanlı üretici yalnızca DRF view'larını desteklediği için özette `supported=false`'tur.
7. `format_suffix_patterns` ek uçları, `HEAD/OPTIONS` ve `TRACE` raporlanmaz (üretim kapsamı beş metottur).
8. H6-02 provası (`docs/integration/h6-02/scripts/real_integration.py`) H5-06 demo arşivini kullanır; H6-07 sonrası
   bu arşivle `GENERATED` yerine `FIXTURE_DATA_MISSING` beklenir (betik yeniden çalıştırılmadı; H6-06'da güncellenmeli).

## 8. H6-06 devri

* Uçtan uca kontrolde sample_app ZIP'i kullanılmalı (`e2e/h5-03/make_fixtures.py` ve H6-07 provası örnek).
* `Endpoint` ve `ast_results` artık dolu; API'de henüz görüntüleme uç noktası/arayüzü yok (yeni kapsam).
* H6-05 gerçek sayıları: **55 benzersiz senaryo** (H3-06 test 18 + H5-05 dev 20 + Katman B 17) ve 147 senaryo×yöntem
  çifti. H6-02'de planlanan 48 ek senaryo (hedef 103) **henüz eklenmedi**.
* Gerçek Pytest yürütmesi (Docker sandbox) hâlâ kapsam dışıdır: durum `GENERATED`'dir, `COMPLETED` değildir.
* H6-02 provası betiği (§7.8) H6-06'da sample_app ZIP'ine geçirilmelidir.
