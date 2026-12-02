# Hocanın test sayısı geri bildirimi — "38 test" ne anlama geliyor?

Sayılar depodaki kaynak dosyalardan ve test toplama sonuçlarından üretildi (2026-12-02, `main` + H6-02).
Varsayım yapılmadı; aşağıdaki üç kategori **birbirine eklenmez**.

## 1. "38" neyi temsil ediyor?

`benchmarks/drf_fixtures/scenarios/scenarios.json` dosyasındaki **38 benzersiz test üretim senaryosu** (H3-01):

| Bölüm | Senaryo | Metot dağılımı (38'in tamamı) |
|---|---|---|
| Geliştirme (dev) | 20 | GET 10 · POST 9 · PUT 8 · PATCH 4 · DELETE 7 |
| Mühürlü test (H3-03) | 18 | |

Her üretici senaryo başına **bir** Pytest fonksiyonu üretti:
- H3-04 kural tabanlı: 38 test fonksiyonu (`test_*_generated.py` içinde).
- H3-05 Groq LLM: 38 test fonksiyonu.
- H6-01 gerçek worker koşusu (R-06): 38 test.

Hocanın gördüğü "38 test", **38 senaryonun her biri için bir üretilmiş test**tir.

## 2. Üç ayrı sayı

| Kategori | Sayı | Kaynak |
|---|---|---|
| **Benzersiz üretim senaryosu** | **55** = 38 (H3-01) + 17 (H5-05 Katman B kontrollü ek küme) | `scenarios.json`, `experiments/h5_05_hybrid_experiment/layer_b/ground_truth.json` |
| AI ile üretilip gerçekten toplanan/yürütülen Pytest testi | H3-04: 38 · H3-05: 38 · H5-05: 112 test fonksiyonu (111 yöntem × senaryo değerlendirmesi; bir hibrit senaryoda iki test) · H6-01 gerçek worker: 38 (kural) + 3 (gerçek Groq, R-09) | Üretilen dosyalar, `execution_results.json`, gerçek entegrasyon kaydı |
| TestKalkan'ın kendi otomatik testleri | Backend 722 toplanan test (önce 497 = 494 + 3 atlanan; H6-02'de +225) · frontend 260 (önce 255 + 5) · agent/deney paketleri: H3-04 132, H3-05 26, H3-06 86, H6-04 34, H5-04 17, H5-05 44, H3-02 67 | `pytest --collect-only`, `vitest` |

Notlar:
- Aynı senaryonun üç yöntemle değerlendirilmesi üç benzersiz senaryo sayılmaz. 111 satır, 37 senaryonun × 3 yöntem değerlendirmesidir.
- Projenin kendi testleri üretim senaryosu sayısına **eklenmedi**.

## 3. 100 benzersiz üretim senaryosu hedefi

| | |
|---|---|
| Mevcut | 55 benzersiz senaryo |
| Hedef (Hafta 6 genel) | ≈ 100 |
| Eksik | ≈ 45 senaryo |
| Durum | **Karşılanmadı.** H6-02'nin sorumluluğu değildir; H5 deney verisi ve üretim motoru bu issue'da değiştirilmedi |

H6-05'e devredilecek öneriler (mevcut boşluklar):
- **PATCH ve DELETE** yetkilendirme senaryoları dev kümesinde zayıf (H5-04 dev: PATCH 0). Katman B bunu 6 PATCH ve 3 DELETE ile kısmen kapattı.
- **Girdi doğrulama:** alan türü, sınır değer, toplu atama (`owner` gibi korumalı alanlar). H6-02'nin API testleri bu riskleri kendi API'miz için kapsıyor; hedef uygulama senaryosu olarak da eklenmeli.
- **Kimlik doğrulama:** süresi dolmuş/geçersiz token, anonim yazma, rol yükseltme.
- **Bilinen kusurlar:** yalnızca 3 (Katman B) + 3 (mühürlü küme). F1'in anlamlı olması için daha çok etiketli kusur gerekir.
- **Ayrım kuralı:** yeni senaryolar geliştirme ve test kümelerine aile bazlı ayrılmalı; mühürlü küme geliştirmede kullanılmamalı.

## 4. H6-02 kapsamında eklenen testler (projenin kendi testleri)

| Test grubu | Dosya | Vaka |
|---|---|---|
| Serializer ve temel girdi doğrulama | `test_h6_02_request_validation.py` | 35 |
| Kullanıcı sahipliği ve permission (iki kullanıcı) | `test_h6_02_ownership.py` | 16 |
| Üretim yöntemi ve sağlayıcı/model | `test_h6_02_provider_model.py` | 20 |
| AST/endpoint özeti ve referans JSON (5 metot) | `test_h6_02_ast_reference.py` | 39 |
| LLM hata sınıflandırması ve fallback (mock sağlayıcı) | `test_h6_02_llm_errors.py` | 35 |
| Celery, tekrar/eş zamanlı istek, durum tutarlılığı | `test_h6_02_celery_state.py` | 23 |
| Hassas bilgi sızıntısı ve standart hata formatı | `test_h6_02_error_format_leakage.py` | 27 |
| Başarılı API ve OpenAPI uyumu | `test_h6_02_success_openapi.py` | 7 |
| Bağımsız kod incelemesi bulgularının regresyon testleri | `test_h6_02_review_fixes.py` | 23 |
| Frontend hata gövdesi uyumu | `frontend/src/lib/api/errors.test.ts` | 5 |
| **Toplam** | | **230** |

Ek olarak gerçek bileşenlerle 13 adımlık entegrasyon provası yapıldı (`real_integration.py`; pytest dışında, ayrıca raporlanır).

Parametrize vakalar farklı koşulları doğrular (ör. her biri ayrı bir yasak alan veya hatalı değer). Yalnızca durum kodu değil; hata kodu, alan ayrıntısı, veritabanında kayıt oluşmaması, görev çağrılmaması ve canary sızıntısı da doğrulanır.
