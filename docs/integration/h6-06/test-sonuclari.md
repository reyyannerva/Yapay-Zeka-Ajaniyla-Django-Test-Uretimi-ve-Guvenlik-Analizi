# H6-06 — Testler, sonuçlar, H6-05 karşılaştırması ve devir notu (Issue #50)

Tarih: 2026-12-02. Ortam: Python 3.13, Django 5.2, PostgreSQL 16, Redis, Celery 5, Node 20, Chromium (Playwright).

## 1. Nihai regresyon (tek kapsamlı koşu)

| Kontrol | Komut | Sonuç | Tür |
|---|---|---|---|
| Backend (tümü) | `cd backend && python -m pytest -q` | **880 passed, 3 skipped** (847 + 33 H6-06) | gerçek PostgreSQL test DB; LLM yolları TD |
| Atlananlar | — | 3 canlı LLM testi: `GROQ_API_KEY` süreçte yok (anahtar yalnız proxy'de) | atlandı (gerçek Groq ayrıca provada) |
| H3-04 kural tabanlı paket (planlayıcı değişti) | `python -m pytest -q agent/test_generation/rule_based/tests` | 132 passed | birim |
| LLM + H6-04 doğrulama paketleri | `python -m pytest -q agent/test_generation/llm/tests agent/test_generation/validation/tests` | 61 passed | birim |
| Django check / migration / OpenAPI | `manage.py check`, `makemigrations --check --dry-run`, `spectacular --validate --fail-on-warn` | 0 sorun / değişiklik yok / geçerli | — |
| **H6-06 gerçek prova** | `python docs/integration/h6-06/scripts/real_integration.py --groq` | **16/16 PASS** (3 gerçek Groq çağrısı) | gerçek |
| **H6-02 provası (güncellendi)** | `python docs/integration/h6-02/scripts/real_integration.py --groq` | **14/14 PASS** (R-01c eklendi; 4 gerçek Groq isteği: 1 model-bulunamadı + 3 üretim) | gerçek |
| H6-07 provası (A-10 uyarlandı) | `python docs/integration/h6-07/scripts/real_integration.py` | 13/13 PASS, LLM 0 | gerçek |
| E2E (Chromium + Vite + Django + PostgreSQL + Redis + worker) | `bash e2e/h5-03/run.sh` | **30/30 PASS**, konsol sorunu 0 | gerçek |
| Frontend birim | `cd frontend && npx vitest run` | 261/261 (38 dosya) | birim |
| TypeScript / build | `npx tsc -b`, `npm run build` | 0 hata / başarılı | — |
| Gizli değer taraması | diff + yeni dosyalarda anahtar/JWT/özel anahtar desenleri | bulgu yok | — |

Geçici Redis/worker/runserver süreçleri betiklerce durduruldu; test kullanıcıları ve projeleri silindi.

## 2. H6-06 testleri (`backend/core/tests/test_h6_06_end_to_end.py`, 33)

| Grup | Test sayısı | Kapsam |
|---|---|---|
| İki proje / dört referans durumu (§5) | 17 | kütüphane projesi kendi referansıyla 5 metot; beklenen durum yalnız referanstan; rol → fixture kullanıcısı; desteklenmeyen uç; `Endpoint` bağı; `REFERENCE_MISSING`; geçersiz JSON 400; eşleşmeyen referans `REFERENCE_INVALID`; kısmi eşleşme raporu; `FIXTURE_DATA_MISSING`; sample_app ground truth; sample_app + proje referansı; değiştirilmiş sample_app; ZIP üst klasörü; API + eager Celery; anlık görüntü; kaynak/referans hash'i; `AST_PROJECT_MISMATCH` |
| Durum geçişleri | 1 | `ANALYZING → GENERATING → GENERATED` (post_save) |
| Yöntem/sağlayıcı (TD) | 5 | DIRECT_LLM kayıtları, HYBRID ikamesi, bağlantı hatası fallback metadata'sı, fallback kapalı timeout, Gemini yapılandırılmamış |
| Doğrulama/onarım | 3 | tek onarım + ilk kod ayrı; onarılamaz çıktı yürütmeye hazır değil; üretildi ≠ yürütüldü |
| Kalıcılık | 2 | yeniden teslimde çoğaltma yok; kalıcılık hatasında geri alma |
| Sahiplik/sızıntı | 2 | iki kullanıcı (404/400); sentetik gizli değerler API/DB/log/kodda yok |
| H5-06 demo | 2 | demo arşivi + referans → `GENERATED`; referanssız → `REFERENCE_MISSING` |

Mevcut 847 test, H6-07'nin 108 ve H6-02'nin 231 testi değiştirilmedi; hiçbir test silinmedi/atlanmadı/zayıflatılmadı.

## 3. Sayılar (ayrı raporlanır)

| Ölçü | Değer |
|---|---|
| Ürün backend testleri | 880 (+3 atlanan canlı LLM testi) |
| H6-06 yeni entegrasyon testi | 33 |
| H6-05 benzersiz değerlendirme senaryosu | **55** (H3-06 18 + H5-05 Katman A 20 + Katman B 17) |
| H6-05 senaryo×yöntem çifti | **147** (134 PASS / 13 FAIL — tümü bilinen kusur tespiti) |
| H6-02'de planlanan senaryo hedefi | **103** — karşılanmadı (eksik 48; Hafta 6 nihai denetimine devredildi, H6-06'da uygulanmadı) |
| H6-06 gerçek provada üretilen test | kütüphane 12 (RULE_BASED) + 3 (HYBRID/Groq); sample_app 38; demo 20 (H6-02 R-06) |

## 4. H6-05 hata analiziyle karşılaştırma (H6-05 sonuçları değiştirilmedi)

| Kategori | H6-05 gözlemi | H6-06 entegrasyon gözlemi | Fark / eksik kapsam |
|---|---|---|---|
| Sözdizimi | 147/147 geçerli | Gerçek Groq: E-08'de 3/3 LLM testi `VALID`; R-09'da 3 test `GENERATED`; bozuk çıktı yalnız TD | Uyumlu; gerçek bozuk çıktı örneği yok |
| Teknik doğrulama / onarım | 0 onarım | Gerçek koşularda 0 onarım; onarım yolu TD ile (`repair_count=1`, ilk kod ayrı) | Uyumlu |
| Referans uyumsuzluğu | Statik `REFERENCE_MISMATCH`/`UNVERIFIABLE` kategorisi | **Yeni sınıf:** girdi düzeyinde referans–proje uyumsuzluğu (`REFERENCE_MISSING`, `REFERENCE_INVALID`, `SKIPPED` girdileri) | H6-05'te yoktu (yalnız sample_app); rapora eklenmeli |
| Sağlayıcı | `LLM_MODEL_NOT_FOUND` (R-08) | R-08 yeniden doğrulandı; Gemini `auth`, Ollama `LLM_CONNECTION` gerçek | Gemini/Ollama başarılı çağrı hâlâ yok |
| Timeout / kota | Gözlenmedi | Yalnız TD (gerçek kota tüketilmedi) | Aynı |
| Fallback | Başarılı koşularda gerekmedi | Gerçek: Gemini → kural tabanlı (E-09); metadata tam | H6-05'te gerçek fallback örneği yoktu |
| AST belirsizliği | "gerçek-AST pending" (P1) | Gerçek AST: özel izin → `unknown`, kimlik `null`; modelsiz uç desteklenmiyor → test üretilmedi | P1 kapandı (#76 + bu düzeltme) |
| Sözleşme | — | Bulunan kusur: üretim referansı projeden değil benchmark'tan (§5) | Düzeltildi |
| Transaction | — | Geri alma ve yeniden teslim doğrulandı | — |
| Yürütme | H6 backend yürütme yapmıyor | Değişmedi: `TestExecution` 0, `GENERATED` ≠ `COMPLETED` | Yürütme motoru hâlâ yok (P2) |

**H6-05 rapor düzeltme ihtiyacı (değiştirilmedi, denetime not):** §1 ve §5 "H6 backend → GENERATED, 38 test (R-06)" der;
güncel H6-02 provasında R-06 demo projesi + bağımsız referansla **20 test** üretir (38 test yalnız referanssız sample_app
yolu, E-07). §6 P1 "Gerçek AST entegrasyonu" maddesi #76 + H6-06 ile kapanmıştır.

## 5. Bulunan ve düzeltilen sorunlar

| # | Sorun | Etki | Düzeltme | İlgili |
|---|---|---|---|---|
| 1 | Üretimin beklenen sonuçları her projede `sample_app` ground truth'undan okunuyordu | sample_app dışı projede `FIXTURE_DATA_MISSING`/`GENERATION_EMPTY`; ürün tek projeye bağımlı | `project_reference.py` + referans kaynağı seçimi + `REFERENCE_MISSING` | #45 (H6-01), #76 (H6-07) |
| 2 | Planlayıcıda `fixture_ref.article` sabiti | Başka model adında rota parametresi–fixture tutarlılığı denetlenmiyordu | `fixture_ref.<model>` genellemesi | #30 (H3-04) |
| 3 | H5-06 demo arşivinde fixture yok; demo referans JSON'u API/arayüz biçimine uymuyor | Demo gerçek AST akışında üretim yapamıyordu | Fixture eklendi; JSON nesne dizisi + somut yollar | #44 (H5-06) |
| 4 | E2E referans örneği sample_app'te olmayan `/api/siparisler/` ucunu hedefliyordu | Düzeltme sonrası `REFERENCE_INVALID` olurdu | H3-03 değerleriyle `/api/articles/` | #41 (H5-03) |
| 5 | H6-02 provası (R-06) H6-07 sonrası demo arşiviyle `FIXTURE_DATA_MISSING` alıyordu | Prova kırıktı | Demo referansı API ile yükleniyor (R-01c); ORM ile kurulan Groq kaydı anlık görüntü taşıyor | #46 (H6-02) |

## 6. Hafta 6 nihai denetimine devir notu

**Issue durumu.** H6-01 #45, H6-02 #46, H6-03 #47, H6-04 #48, H6-05 #49, H6-07 #76: GitHub'da `closed/completed`
(2026-12-02 REST ile doğrulandı). H6-06 #50: bu PR ile (`Closes #50`).

**Kalan riskler.**
1. Gerçek Pytest yürütme motoru yok; tüm sonuçlar "üretildi, çalıştırılmadı".
2. Referans sözleşmesinde istek gövdesi yok → başarılı POST/PUT beklentileri yürütmede 400 ile çelişebilir.
3. Gemini/Ollama için gerçek başarılı çağrı doğrulanmadı (erişim yok).
4. LLM istem şablonu sample_app'e özgü "makale" ifadesi içerir (deney sürümüyle uyum için değiştirilmedi).
5. API yoklamasında ara durumlar (ANALYZING/GENERATING) hızlı geçtiği için görülmez; ayrıntılı durum geçmişi tablosu yok.

**55 senaryo ve 48 senaryo planı.** H6-05: 55 benzersiz senaryo, 147 çift; H6-02 hedefi 103 → **48 eksik**. H6-06
kapsamında uygulanmadı; Hafta 6 nihai denetiminde `kutuphane_api` + proje referansı yolu (artık çok projeli) bu
genişleme için kullanılabilir.

**Yeniden çalıştırma komutları.** §1 tablosundaki komutlar (depo kökünden; PostgreSQL ayakta, `redis-server` kurulu).

**Güncel referans sayılar.** Backend 880 passed / 3 skipped; paketler 132 + 26 + 35; frontend 261; E2E 30/30;
provalar H6-06 16/16, H6-02 14/14, H6-07 13/13.

**PR/Projects sınırları.** GitHub GraphQL bu ortamda kapalı; PR/issue işlemleri REST ile yapılır. Projects (v2) panosu
REST ile güncellenemiyorsa durum elle kontrol edilmelidir. Platform PR gövdesine otomatik altbilgi ekleyebilir.
