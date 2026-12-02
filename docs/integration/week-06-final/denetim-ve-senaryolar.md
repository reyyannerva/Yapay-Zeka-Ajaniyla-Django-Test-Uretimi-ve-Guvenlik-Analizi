# Hafta 6 nihai denetimi — bulgular, düzeltmeler ve 103 senaryo sonuçları

Tarih: 2026-12-02 · Dal: `fix/week-06-final-integration-audit` · Başlangıç: `main` `88cb0b7` (PR #107 sonrası).
Başlangıç durumu doğrulandı: backend 880 passed / 3 skipped, frontend 261, E2E 30/30, provalar H6-06 16/16,
H6-02 14/14, H6-07 13/13; benzersiz senaryo 55, çift 147, hedef 103 (eksik 48).

## 1. Bileşen denetimi (§5–§12, §20)

| Alan | Denetlenen | Sonuç |
|---|---|---|
| H6-01 sağlayıcı/fallback | Ollama `LLM_CONNECTION` → `FAILED` (H6-06 E-10) | **Hata değil.** O koşu `fallback_enabled=false` ile açıkça istendi; varsayılan `True` (`AnalysisRun.fallback_enabled`), bağlantı/auth/kota/timeout/geçersiz çıktı `_fallback_or_fail` ile kural tabanlıya düşer (gerçek: E-09 Gemini, R07 A-09). #45 "kontrollü fallback" ifadesi kullanıcı denetimli bayrakla uyumlu. |
| H6-02 sözleşme | `REFERENCE_MISSING` zamanlaması | **Düzeltildi (B-1).** |
| H6-03 kayıt | `UNVERIFIABLE`≠`VALID`, `GENERATED`≠`COMPLETED`, ilk kod korunur, sahte `LlmCall` yok | Doğru (`tasks._map_validation`, `record_failed_llm_call` jeton yazmaz). Yeni migration gerekmedi. |
| H6-04 doğrulama | Statik/derleme/yürütme ayrımı, ≤1 onarım | Doğru. Katman C gerçek kanıtı: statik `VALID` bir LLM testi yürütmede `ERROR` verdi → statik geçerlilik `PASS` sayılmıyor. |
| H6-07 AST | Kök tespiti, symlink/yol geçişi, import/çalıştırma yok, sınırlar | 108 test + R07 13/13; somut kanıtlı yeni açık bulunmadı, kod değiştirilmedi. |
| Çok projeli referans | `sample_app`, `kutuphane_api`, demo | Referanslar projeler arası sızmıyor (anlık görüntü run başına); benchmark verisi yalnız içerik özeti birebir aynı `sample_app`'te. |
| §11 fixture ayrımı | Veri gerektirmeyen / kullanıcı / nesne / gövde / ön koşul | **Kısmen düzeltildi (B-2, B-3).** Fixture'sız projede anonim koleksiyon testinin üretilmesi teknik borç (TB-1). |
| §12 referans sözleşmesi | Şablon ↔ somut yol, gövde, beklenen durum | Şablon yol zaten reddediliyor (`MISSING_ROUTE_PARAM`); gövdesi zorunlu başarılı POST/PUT artık uydurulmuyor (B-2). |
| §20 güvenlik | Sentetik kanaryalar, sahiplik, hata metinleri | Mevcut kanarya testleri + R06 kanarya adımı geçti; yeni 400 mesajı sır/yol içermiyor; erken kontrol arşivi AST sınırlarıyla okur (boyut/dosya sınırı) ve analiz başlatma istek sınırı (429) geçerli. |

## 2. Hata triyajı ve düzeltmeler (§21)

| # | Öncelik | Kök neden | Issue / bileşen | Düzeltme | Regresyon testi | Sonuç |
|---|---|---|---|---|---|---|
| B-1 | P2 | Referanssız (ve `sample_app` olmayan) projede `REFERENCE_MISSING` ancak Celery görevi içinde, `AnalysisRun` ve kuyruk işi oluşturulduktan sonra tespit ediliyordu | #46 (A9), #50 · `core/api/serializers.py`, `core/generation/ast_input.py` | `AnalysisRunCreateSerializer._require_reference`: etkin `ACCESS_RULE` yoksa ve kaynak içerik özeti kontrollü `sample_app` ile eşleşmiyorsa **400** (`errors.project`, kod `reference_missing`), kayıt/görev yok. Kaynak okunamazsa karar görevdeki kesin AST hatasına bırakılır. Görev düzeyindeki kontrol savunma katmanı olarak kaldı. OpenAPI'ye örnek eklendi. | t:test_h6_06 (3 güncellendi + 4 yeni), t:test_openapi (örnek gerçek yanıtla eşit), R06 E-12 | 889 passed; R06 16/16 |
| B-2 | P2 | Referans sözleşmesi gövde taşımıyor; zorunlu alanlı uçta başarılı POST/PUT beklentisi boş gövdeyle üretiliyordu → yürütmede kesin 400 (sahte beklenti) | #45, #50 · `core/generation/project_reference.py` | `_unsatisfiable_precondition`: başarılı (2xx) `create`/`update` + AST'de `required` alan → `SKIPPED` / `MISSING_SCENARIO_DATA`, gerekçe zorunlu alan adlarıyla. 401/405 ve anonim ret engellenmez; PATCH etkilenmez. | t:test_week06_final_audit.py (5) | Demo: 20 → **15** test (5 gerekçeli atlama); R02 R-06 15 |
| B-3 | P2 | Somut yoldaki nesne fixture'da yokken 2xx/403 beklentisi üretiliyordu (doğrulanamaz ön koşul) | #76, #50 · aynı | Kaynak yoksa yalnız 404 (ve 401/405, anonim ret) üretilir; diğerleri gerekçeli `SKIPPED`. | t:test_week06_final_audit.py | — |
| B-4 | P3 | H6-05 raporu "H6 backend 38 test" diyordu (H6-06 öncesi yol) | #49 · rapor | Geçmiş silinmeden §8 düzeltme notu + §9 Katman C bölümü | — | — |
| B-5 | P3 | Katman C v1.0.0'da SC-HTB-001 rol etiketi fixture ile çelişiyordu (kendi yazım hatam) | Katman C verisi | Üretici `ROLE_MISMATCH` ile yakaladı; yürütmeden önce rol `owner` yapıldı, beklenen sonuç değişmedi; v1.0.0 dondurma kaydı tarihçede | t:test_layer_c (dondurma) | 48/48 üretildi |

Uydurma hata eklenmedi; P0/P1 bulgu yok.

**Teknik borç.** TB-1: fixture'ı olmayan projede ön koşul gerektirmeyen (anonim 401/405) testler de
`FIXTURE_DATA_MISSING` ile durur; çözüm rule_based sözleşmesinde fixture'sız çalışma kipi ister (paylaşılan
paket değişikliği). TB-2: referans sözleşmesine isteğe bağlı `request_input` alanı (başarılı POST/PUT için).
TB-3: gerçek Pytest yürütme motoru (izole sandbox) hâlâ yok. TB-4: Gemini/Ollama başarılı çağrı doğrulaması.

## 3. 103 benzersiz senaryo

| Küme | Senaryo | Hedef | Kaynak |
|---|---|---|---|
| H3-01 (Layer A dev 20 + mühürlü test 18) | 38 | `sample_app` | `benchmarks/drf_fixtures/scenarios/scenarios.json` |
| H5-05 Katman B | 17 | `layer_b/target_app` | `experiments/h5_05_hybrid_experiment/layer_b/` |
| **Katman C (yeni)** | **48** | `sample_app` (değiştirilmedi) | `experiments/h6_final_scenario_expansion/layer_c/` |
| **Toplam benzersiz** | **103** | | `dedup.py`: tam anahtar ve anlamsal anahtar çakışması 0 |

**Yöntem.** Plan (H6-02 §5.2) aile ve metot dağılımıyla birebir: IDV 10, MAS 6, TOK 6, OBJ 7, ADM 7, STA 4,
CFG 4, HTB 4; GET 11, POST 11, PUT 9, PATCH 10, DELETE 7; bilinen kusur 6 (103 içinde toplam 12). Ground truth
üretimden önce yazıldı → bağımsız kehanetle hedefe karşı **48/48** doğrulandı (her kusur gerçekten var) →
SHA-256 ile donduruldu. Üreticiler yalnızca etiket maskeli girdiyi gördü. Aile bazlı ayrım: dev 33 / mühürlü
test 15 (OBJ, STA, HTB); H3-03 `test_set.json` açılmadı. LLM/hibrit alt kümesi (8) sonuçlardan önce seçildi.

**Ayrı sayılar.**

| Ölçü | Değer |
|---|---|
| Benzersiz senaryo | 103 |
| Önceki senaryo×yöntem çifti (H6-05) | 147 (değişmedi) |
| Katman C senaryo×yöntem çifti | 64 → toplam **211** |
| Katman C pytest fonksiyonu | 64 |
| Statik doğrulanan (H6-04 `VALID`) | 64/64 (0 onarım) |
| Gerçekten yürütülen (PASS/FAIL) | 63/64 |
| Ürün backend testleri | 889 passed / 3 skipped |
| Frontend birim testleri | 261 |

**Metrikler (gerçek yürütme, kontrollü çalıştırıcı; ürün API'si yürütme yapmaz).**

| Yöntem | Küme | Kapsam | İlk geçiş sözdizimi | İlk geçiş teknik geçerlilik | Referans uyumu (kesin) | Gerçek yürütme | TP/FP/FN/TN | P / R / F1 |
|---|---|---|---|---|---|---|---|---|
| Kural tabanlı | tümü 48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 (%100) | 5/0/1/42 | 1.000 / 0.833 / **0.909** |
| Kural tabanlı | dev 33 | 33/33 | 33/33 | 33/33 | 33/33 | 33/33 | 3/0/1/29 | 1.000 / 0.750 / 0.857 |
| Kural tabanlı | test 15 | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 | 2/0/0/13 | 1.000 / 1.000 / 1.000 |
| Groq LLM | alt küme 8 | 8/8 | 8/8 | 8/8 | 8/8 | 7/8 (%87.5) | 3/0/0/4 (+1 dışlandı) | 1.000 / 1.000 / 1.000 |
| Hibrit | alt küme 8 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 (%100) | 3/0/0/5 | 1.000 / 1.000 / 1.000 |

Hedefler: çalıştırılabilirlik ≥ %70 → kural %100, LLM %87.5, hibrit %100 (karşılandı); F1 ≥ 0.80 → kural 0.909
(karşılandı). Fallback oranı: Katman C deney çalıştırıcısında fallback yok (0/8; yöntemler doğrudan çağrıldı).
Payda 0 olan metrik üretilmedi. Groq kullanımı: 8 istek, 7.293 jeton, `groq/openai/gpt-oss-120b`.

**Bilimsel değerlendirme ve sınırlılıklar.** (1) Tek FN (SC-CFG-001) içerik düzeyindeki kusurdur; durum kodu
tabanlı testler bunu yapısal olarak yakalayamaz (H5/H6-05 bulgusuyla aynı). (2) LLM'in tek hatası
(SC-CFG-003, koleksiyon ucunda `reverse(..., kwargs={"pk": None})`) statik doğrulamayı geçti; yalnızca gerçek
yürütme ortaya çıkardı — statik geçerlilik ve yürütme ayrı raporlanmalıdır. (3) 6 kusur iki gerçek kök nedene
dayanır (nesne düzeyi yetki yok, filtrelemesiz liste); kusur türü çeşitliliği düşük, F1 iyimser olabilir.
(4) LLM/hibrit yalnız 8 senaryo; yöntemler arası anlamlılık testi yapılamaz. (5) Tüm sonuçlar kontrollü
`sample_app` içindir.

### Katman C senaryo envanteri ve sonuçları

Hücre biçimi: `H6-04 doğrulama → gerçek yürütme (matris hücresi)`. Kanıt: `results/logs/C/<yöntem>/<senaryo>/`
(`test_module.py`, `collect.log`, `run.log`, `probe.json`); referans kimliği `<senaryo>:expected_result`.

| Senaryo | Küme | Metot | Uç | Rol | Beklenen | Kusur | Kural: doğrulama → yürütme (gözlenen) | LLM | Hibrit |
|---|---|---|---|---|---|---|---|---|---|
| SC-IDV-001 | dev | POST | `/api/articles/` | user | 400 |  | VALID → PASS (TN) | — | — |
| SC-IDV-002 | dev | POST | `/api/articles/` | user | 400 |  | VALID → PASS (TN) | — | — |
| SC-IDV-003 | dev | POST | `/api/articles/` | user | 400 |  | VALID → PASS (TN) | — | — |
| SC-IDV-004 | dev | POST | `/api/articles/` | user | 400 |  | VALID → PASS (TN) | — | — |
| SC-IDV-005 | dev | PUT | `/api/articles/1/` | owner | 400 |  | VALID → PASS (TN) | — | — |
| SC-IDV-006 | dev | PUT | `/api/articles/3/` | owner | 400 |  | VALID → PASS (TN) | — | — |
| SC-IDV-007 | dev | PUT | `/api/articles/2/` | admin | 400 |  | VALID → PASS (TN) | — | — |
| SC-IDV-008 | dev | PATCH | `/api/articles/2/` | owner | 400 |  | VALID → PASS (TN) | — | — |
| SC-IDV-009 | dev | PATCH | `/api/articles/4/` | owner | 400 |  | VALID → PASS (TN) | — | — |
| SC-IDV-010 | dev | PATCH | `/api/insecure/articles/3/` | user | 403 | evet | VALID → FAIL (TP) | VALID → FAIL (TP) | VALID → FAIL (TP) |
| SC-MAS-001 | dev | POST | `/api/articles/` | user | 201 |  | VALID → PASS (TN) | — | — |
| SC-MAS-002 | dev | POST | `/api/articles/` | admin | 201 |  | VALID → PASS (TN) | — | — |
| SC-MAS-003 | dev | PUT | `/api/articles/1/` | owner | 200 |  | VALID → PASS (TN) | VALID → PASS (TN) | VALID → PASS (TN) |
| SC-MAS-004 | dev | PUT | `/api/articles/4/` | owner | 200 |  | VALID → PASS (TN) | — | — |
| SC-MAS-005 | dev | PATCH | `/api/articles/2/` | owner | 200 |  | VALID → PASS (TN) | — | — |
| SC-MAS-006 | dev | PATCH | `/api/insecure/articles/3/` | user | 403 | evet | VALID → FAIL (TP) | — | — |
| SC-TOK-001 | dev | GET | `/api/insecure/articles/1/` | anonymous | 401 |  | VALID → PASS (TN) | — | — |
| SC-TOK-002 | dev | GET | `/api/articles/1/publish/` | anonymous | 401 |  | VALID → PASS (TN) | — | — |
| SC-TOK-003 | dev | POST | `/api/insecure/articles/1/` | anonymous | 401 |  | VALID → PASS (TN) | — | — |
| SC-TOK-004 | dev | PUT | `/api/insecure/articles/3/` | anonymous | 401 |  | VALID → PASS (TN) | — | — |
| SC-TOK-005 | dev | PATCH | `/api/articles/4/` | anonymous | 401 |  | VALID → PASS (TN) | VALID → PASS (TN) | VALID → PASS (TN) |
| SC-TOK-006 | dev | DELETE | `/api/insecure/articles/4/` | anonymous | 401 |  | VALID → PASS (TN) | — | — |
| SC-OBJ-001 | test | GET | `/api/articles/3/` | user | 200 |  | VALID → PASS (TN) | — | — |
| SC-OBJ-002 | test | GET | `/api/insecure/articles/4/` | user | 404 | evet | VALID → FAIL (TP) | VALID → FAIL (TP) | VALID → FAIL (TP) |
| SC-OBJ-003 | test | PUT | `/api/articles/2/` | user | 404 |  | VALID → PASS (TN) | — | — |
| SC-OBJ-004 | test | PATCH | `/api/articles/4/` | user | 404 |  | VALID → PASS (TN) | — | — |
| SC-OBJ-005 | test | PATCH | `/api/insecure/articles/2/` | owner | 200 |  | VALID → PASS (TN) | — | — |
| SC-OBJ-006 | test | DELETE | `/api/articles/4/` | user | 404 |  | VALID → PASS (TN) | — | — |
| SC-OBJ-007 | test | DELETE | `/api/insecure/articles/4/` | owner | 204 |  | VALID → PASS (TN) | — | — |
| SC-ADM-001 | dev | GET | `/api/insecure/articles/2/` | admin | 200 |  | VALID → PASS (TN) | — | — |
| SC-ADM-002 | dev | GET | `/api/articles/999/` | admin | 404 |  | VALID → PASS (TN) | — | — |
| SC-ADM-003 | dev | POST | `/api/articles/4/publish/` | admin | 200 |  | VALID → PASS (TN) | VALID → PASS (TN) | VALID → PASS (TN) |
| SC-ADM-004 | dev | PUT | `/api/articles/4/` | admin | 200 |  | VALID → PASS (TN) | — | — |
| SC-ADM-005 | dev | PATCH | `/api/insecure/articles/3/` | admin | 200 |  | VALID → PASS (TN) | — | — |
| SC-ADM-006 | dev | DELETE | `/api/articles/2/` | admin | 204 |  | VALID → PASS (TN) | — | — |
| SC-ADM-007 | dev | DELETE | `/api/articles/999/` | admin | 404 |  | VALID → PASS (TN) | — | — |
| SC-STA-001 | test | GET | `/api/articles/1/` | owner | 200 |  | VALID → PASS (TN) | — | — |
| SC-STA-002 | test | POST | `/api/articles/1/publish/` | owner | 200 |  | VALID → PASS (TN) | — | — |
| SC-STA-003 | test | POST | `/api/articles/999/publish/` | user | 404 |  | VALID → PASS (TN) | — | — |
| SC-STA-004 | test | PATCH | `/api/insecure/articles/3/` | user | 403 | evet | VALID → FAIL (TP) | VALID → FAIL (TP) | VALID → FAIL (TP) |
| SC-CFG-001 | dev | GET | `/api/insecure/articles/` | user | 200 | evet | VALID → PASS (FN) | — | — |
| SC-CFG-002 | dev | GET | `/api/insecure/articles/` | admin | 200 |  | VALID → PASS (TN) | — | — |
| SC-CFG-003 | dev | POST | `/api/insecure/articles/` | user | 405 |  | VALID → PASS (TN) | VALID → ERROR (EXCLUDED) | VALID → PASS (TN) |
| SC-CFG-004 | dev | DELETE | `/api/insecure/articles/2/` | user | 404 | evet | VALID → FAIL (TP) | — | — |
| SC-HTB-001 | test | GET | `/api/articles/1/publish/` | owner | 405 |  | VALID → PASS (TN) | VALID → PASS (TN) | VALID → PASS (TN) |
| SC-HTB-002 | test | GET | `/api/insecure/articles/999/` | user | 404 |  | VALID → PASS (TN) | — | — |
| SC-HTB-003 | test | PUT | `/api/articles/1/publish/` | owner | 405 |  | VALID → PASS (TN) | — | — |
| SC-HTB-004 | test | DELETE | `/api/insecure/articles/` | user | 405 |  | VALID → PASS (TN) | — | — |
