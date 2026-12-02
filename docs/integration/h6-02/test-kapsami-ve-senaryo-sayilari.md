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
| TestKalkan'ın kendi otomatik testleri | Backend 728 toplanan test (önce 497 = 494 + 3 atlanan; H6-02'de +231) · frontend 261 (önce 255; +6) · agent/deney paketleri: H3-04 132, H3-05 26, H3-06 86, H6-04 34, H5-04 17, H5-05 44, H3-02 67 | `pytest --collect-only`, `vitest` |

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
| Nihai denetim: eş zamanlı yeniden teslim, proje başına kilit, üretim≠yürütme, görev hata kodları | `test_h6_02_final_audit.py` | 6 |
| Frontend hata gövdesi uyumu | `frontend/src/lib/api/errors.test.ts` | 5 |
| Frontend `GENERATED` durumu (rozet + aşama şeridi) | `StageStrip.test.tsx`, `StatusBadge.test.tsx` | 1 yeni (+1 genişletilen) |
| **Toplam** | | **237** (231 backend + 6 frontend) |

Ek olarak gerçek bileşenlerle 13 adımlık entegrasyon provası yapıldı (`real_integration.py`; pytest dışında, ayrıca raporlanır).

Parametrize vakalar farklı koşulları doğrular (ör. her biri ayrı bir yasak alan veya hatalı değer). Yalnızca durum kodu değil; hata kodu, alan ayrıntısı, veritabanında kayıt oluşmaması, görev çağrılmaması ve canary sızıntısı da doğrulanır.

## 5. ≥100 benzersiz senaryo için uygulanabilir genişletme planı (H6-05'e devir)

### 5.1 Mevcut envanterin doğrulanması

Kaynaklar `scenarios.json` (H3-01) ve Katman B `ground_truth.json`. Mühürlü H3-03 `test_set.json` açılmadı; yalnızca H3-01 kataloğundaki toplu alanlar sayıldı.

| | H3-01 | Katman B | Toplam |
|---|---|---|---|
| Benzersiz kimlik | 38 (tekrar yok) | 17 (tekrar yok) | **55** (kesişim 0) |
| Metot | GET 10 · POST 9 · PUT 8 · DELETE 7 · PATCH 4 | PATCH 6 · GET 3 · PUT 3 · DELETE 3 · POST 2 | GET 13 · POST 11 · PUT 11 · DELETE 10 · PATCH 10 |
| Rol | user 12 · owner 11 · anonymous 10 · admin 5 | user 9 · owner 5 · anonymous 2 · admin 1 | admin yalnızca 6 |
| Kategori (H3-01) | HTTP_BEHAVIOR 19 · AUTHORIZATION 9 · AUTHENTICATION 5 · INPUT_VALIDATION 4 · SECURITY_CONFIGURATION 1 | (kategori alanı yok; erişim kuralı ağırlıklı) | |
| Bilinen kusur | 3 | 3 | 6 |
| Uç nokta × metot | 19 kombinasyon, 9 uç nokta | — | |

**Tekrar denetimi:** kimlik düzeyinde tekrar yok. Katman B kayıtlarında uç nokta alanı bulunmadığı için anlamsal tekrar (aynı uç nokta + metot + rol + beklenen sonuç) kimlikten bağımsız olarak doğrulanamadı. Yeni senaryolarda bu dörtlü, tekil anahtar olarak zorunlu tutulmalıdır.

**Zayıf alanlar:**
- INPUT_VALIDATION yalnızca 4.
- SECURITY_CONFIGURATION yalnızca 1.
- admin rolü yalnızca 6.
- AUTHENTICATION'da token geçerliliği (süresi dolmuş/bozuk/kara listede) senaryosu yok.
- Toplu atama (mass assignment) ve nesne düzeyinde yetki (IDOR) az.
- Bilinen kusur sayısı (6), F1 gibi metrikler için yetersiz.

### 5.2 Önerilen 48 yeni senaryo (55 → 103)

| Aile (önek) | Kapsam | GET | POST | PUT | PATCH | DELETE | Toplam | Bilinen kusur |
|---|---|---|---|---|---|---|---|---|
| SC-IDV (girdi doğrulama) | Zorunlu alan, tür, sınır değer (uzunluk, negatif/0), bilinmeyen alan, boş gövde | — | 4 | 3 | 3 | — | 10 | 1 |
| SC-MAS (toplu atama) | `owner`, `id`, `is_published`, `created_at` gibi korumalı alanların istemciden değiştirilememesi | — | 2 | 2 | 2 | — | 6 | 1 |
| SC-TOK (kimlik doğrulama) | Süresi dolmuş, bozuk imzalı, kara listedeki refresh, `Bearer` öneki yok, token yok | 2 | 1 | 1 | 1 | 1 | 6 | — |
| SC-OBJ (nesne düzeyi yetki / IDOR) | Başka kullanıcının kaydını okuma/güncelleme/silme; liste sızıntısı | 2 | — | 1 | 2 | 2 | 7 | 1 |
| SC-ADM (yönetici rolü) | admin'in izinli/izinsiz işlemleri, rol yükseltme girişimi | 2 | 1 | 1 | 1 | 2 | 7 | — |
| SC-STA (durum geçişi) | `publish` eylemi: yayımlanmış kaydı tekrar yayımlama, yayımlanmamışı herkese gösterme | 1 | 2 | — | 1 | — | 4 | 1 |
| SC-CFG (güvenlik yapılandırması) | `insecure/` uç noktaları: kimliksiz erişim, aşırı veri ifşası, hata ayrıntısı sızıntısı | 2 | 1 | — | — | 1 | 4 | 2 |
| SC-HTB (HTTP davranışı) | 404/405, sayfalama sınırı, `HEAD`/`OPTIONS` beklentisi (desteklenmeyen metot) | 2 | — | 1 | — | 1 | 4 | — |
| **Toplam** | | 11 | 11 | 9 | 10 | 7 | **48** | 6 |

Sonuç: 103 benzersiz senaryo (hedef ≥100). Metot dağılımı GET 24 · POST 22 · PUT 20 · PATCH 20 · DELETE 17. Bilinen kusur 12.

### 5.3 Uygulama ve veri ayrımı kuralları

1. Her senaryo H3-01 şemasıyla (`scenarios.schema.json`) yazılır. Tekil anahtar: `(endpoint, http_method, user_role, expected_http_status, request_input özeti)`; kimlikten bağımsız bir tekrar denetimi betiği eklenir.
2. **Aile bazlı ayrım:** her ailenin senaryoları ya tamamen geliştirme ya tamamen test kümesine girer; aynı ailenin varyantları iki kümeye bölünmez. Yeni test kümesi ayrıca mühürlenir, H3-03 mühürlü kümesi açılmaz ve geliştirmede kullanılmaz.
3. Bilinen kusurlar hedef uygulamada gerçekten bulunmalı ve kusurlu/kusursuz davranış referans testle doğrulanmalıdır (Katman B yöntemi).
4. Üretilen Pytest senaryoları ile TestKalkan'ın kendi backend/frontend testleri **ayrı raporlanır**. Bu belgedeki 231/261 sayısı 103 hedefine eklenmez.
5. Değerlendirme: her senaryo üç yöntemle (kural, LLM, hibrit) üretilir ve yürütülür. Aynı senaryonun üç değerlendirmesi tek senaryo sayılır.

Bu aşamada H6-05 geliştirilmedi; yukarıdaki tablo uygulanabilir bir plan ve devir notudur.
