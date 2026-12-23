# H9-02 / #65 — Frontend–Backend–AI entegrasyon ve uçtan uca testleri

## 1. Amaç ve kapsam

React frontend, Django/DRF backend, PostgreSQL, Celery + Redis, AI test üretimi servisi, Docker sandbox ve raporlama
altyapısının birlikte çalıştığını otomatik entegrasyon ve uçtan uca (E2E) testlerle doğrulamak. Önceki haftalarda
yazılan entegrasyon ve E2E testleri korunmuş, yeniden yazılmamıştır. Bu görevde yalnızca gerçek boşluklar
kapatılmış ve CI'da hiç koşmayan tarayıcı senaryoları mevcut CI işine bağlanmıştır.

Kapsam dışı (ilgili issue'larda): stres ve performans (H9-03 / #66), kapsamlı AI dayanıklılık deneyleri
(H9-04 / #67), uygulama ve Docker güvenlik denetimi (H9-05 / #68). Önceki model karşılaştırma deneyleri yeniden
koşulmadı; varsayılan model ve istem değiştirilmedi.

## 2. Başlangıç durumu

- `main` @ `a2ff38a` (H9-01 / #131 birleştirilmiş, #64 kapalı, merge sonrası CI dört işte başarılı).
- Mevcut gerçek E2E betikleri ve CI'daki durumları:

| Betik | Kapsam | Başlangıçta CI'da |
|---|---|---|
| `e2e/h5-03/run_e2e.cjs` | Giriş, JWT yenileme, kilit, SMTP şifre sıfırlama, proje CRUD, arşiv, referans JSON, sahiplik, bağlantı kesintisi | Evet (`integration` işi) |
| `e2e/h7-01/run_e2e.cjs` | Yöntem/model seçimi, kuyruk, polling, AST, üretilen test, fallback, başarısız analiz, sahiplik, JWT yarışı | Evet |
| `e2e/h7-02/run_e2e_sandbox.cjs` | Gerçek Docker yürütmesi, canlı ilerleme, güvenlik analizi, BOLA, sahiplik | Evet |
| `e2e/h7-02/run_e2e.cjs` | Sandbox kapalıyken sahte sonuç üretilmemesi | Evet |
| `e2e/h7-06/run_demo.cjs` | Canlı demo provası (gerçek Docker + tarayıcı) | Evet |
| `e2e/h8-01/verify_compose.py`, `e2e/h8-06/run.py` | Compose dağıtımında analiz, sonuç kategorileri, güvenlik bulguları | Evet, **arayüz adımı hariç** (`--skip-ui`) |
| `e2e/h8-06/ui.cjs` | Dağıtılan arayüzde canlı ilerleme/ETA, sonuç kategorileri, bulgular | **Hayır** |
| `e2e/pdq-report/` | PDF/JSON rapor oluşturma ve indirme, içerik, sahiplik | **Hayır** |
| — | Arayüzden LLM tabanlı / hibrit üretimin gerçek modelle başlatılması | **Yok** (yalnızca hata yolu, MVP-14) |

## 3. Bu görevde yapılanlar

| Değişiklik | Neden |
|---|---|
| Compose CI işine Playwright Chromium eklendi; H8-06 arayüz adımı (`UI-01`) artık CI'da koşuyor | Dağıtılan arayüzün canlı ilerleme, ETA, beş sonuç kategorisi ve bulgu gösterimi CI'da doğrulanmıyordu |
| `ui.cjs` canlı ETA kontrolü arayüz sözleşmesine çevrildi; sonuç ekranındaki her yürütme satırı API ile karşılaştırılıyor | Eski koşul (`en az bir ETA metni`) "Hesaplanamıyor" metniyle de geçiyordu; gerçek ETA'yı kanıtlamıyor, uydurma ETA'yı yakalamıyordu (§7) |
| `pdq-report/run.py --front`; rapor E2E'si dağıtılan arayüze karşı CI'da koşuyor | PDF/JSON raporlama tarayıcıda yalnızca yerelde doğrulanmıştı |
| Yeni `e2e/h9-02/` (gerçek Ollama, arayüzden başlatma) | LLM tabanlı ve hibrit yöntemin arayüzden başarılı başlatılması ve gerçek model sonucunun gösterimi CI'da yoktu |
| `test_h9_02_llm_failure_api_contract.py` (27 test) | LLM hata sınıflarının API sözleşmesine yansıması yalnızca `connection` için test ediliyordu |
| Frontend: istem sürümü gösterimi ve yürütülmüş test ayrıntısı düzeltmesi (+10 bileşen testi) | İki gerçek entegrasyon kusuru (§6) |

Yeni iş akışı oluşturulmadı; mevcut `mvp-integration.yml` içindeki `compose` işi genişletildi.

## 4. Gerçek entegrasyon ortamı ve fixture'lar

- **Ortam:** `e2e/h8-06/clean_install.sh` depoyu temiz klonlar, README'deki adımlarla Compose yığınını önbelleksiz
  kurar: nginx + production build frontend, gunicorn backend, PostgreSQL 16, Redis, Celery worker, Docker socket
  proxy, sandbox imajı, Ollama (`qwen2.5-coder:1.5b`, kurulumda indirilir) ve `mail` profilinde Mailpit. Geliştirme veritabanından ve
  gerçek kullanıcı verisinden tamamen ayrıdır; her koşu sıfırdan başlar.
- **Kullanıcılar:** her betik rastgele adlı sentetik kullanıcılar ve rastgele parolalar üretir; parolalar
  yalnızca 0600 izinli geçici dosyada tutulur, kanıta yazılmaz.
- **Fixture'lar:** `examples/destek_api` (beş HTTP metodu, bilinen erişim kuralları) + bağımsız referans JSON;
  `examples/sample_app` (bilinen BOLA); H8-06 OUT modülü (PASS/FAIL/ERROR/TIMEOUT/SKIPPED'ı kesin üreten, elle
  yazılmış kontrollü test modülü — AI üretimi değildir).
- **Bulut LLM ve SMTP:** CI'da Groq/Gemini anahtarı yoktur ve kullanılmaz; e-posta Compose'taki Mailpit veya
  `integration` işindeki yerel SMTP yakalayıcısına gider. Gerçek e-posta gönderilmez.

## 5. Sonuçlar

Kod ve testleri içeren son commit `7463f63` — `mvp-integration` koşusu [51322891617](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51322891617),
ilk denemede dört işin dördü başarılı (bu belgeyi ekleyen commit yalnızca dokümantasyon içerir ve aynı iş akışında ayrıca doğrulanır). Ham çıktılar `backend-junit`, `integration-evidence` ve `compose-evidence`
artefaktlarındadır.

### 5.1 Kategorilere göre

Bir test yalnızca bir kategoride sayılmıştır.

| # | Kategori | Kaynak | Test / adım | PASS | FAIL | ERROR | SKIP |
|---|---|---|---|---|---|---|---|
| 1 | Frontend birim ve bileşen testleri (sahte API, `test/fake-api.ts`) | Vitest | 429 (main: 419) | 429 | 0 | 0 | 0 |
| 2 | Backend regresyon testleri | pytest, PostgreSQL 16 + Redis 7 | 1523 (main: 1496) | 1511 | 0 | 0 | 12 |
| 3 | Gerçek API + PostgreSQL entegrasyonu (tarayıcısız) | H8-01 `analyze` (11), H8-06 FLOW/SECF/OUT (6) | 17 adım | 17 | 0 | 0 | 0 |
| 4 | Gerçek tarayıcı E2E (Chromium) | H5-03 (30), H7-01 (21), H7-02 sandbox kapalı (8), H7-02 gerçek Docker (13), H7-06 (13), H8-06 UI-01 (7 kontrol), PDQ-REPORT (12), H9-02 (7); `h7-01-real-llm` iş akışında H7-01 gerçek Ollama ile (22) | 133 adım | 133 | 0 | 0 | 0 |
| 5 | Gerçek Docker sandbox testleri (pytest, `TK_REAL_DOCKER=1`) | `test_h7_02_real_docker.py` | 6 | 6 | 0 | 0 | 0 |
| 6 | Gerçek yerel LLM çağrısı (Ollama `qwen2.5-coder:1.5b`) | H9-02 (LLM tabanlı + hibrit), H7-01 `LLM-OLLAMA` (hibrit) | 3 analiz, 49 çağrı | 49 başarılı | 0 | 0 | — |
| 7 | Gerçek bulut LLM çağrısı | — | 0 | — | — | — | koşulmadı |
| 8 | Mock tabanlı servis/hata senaryoları (backend) | `test_h9_02_llm_failure_api_contract.py` | 27 | 27 | 0 | 0 | 0 |

Notlar:

- **2:** 12 SKIP'in gerekçesi H9-01 raporundadır: 9 gerçek Docker testi `integration` işinde ve H7-03 iş akışında
  zorunlu koşar, 3 canlı Groq testi anahtar ister. Kategori 8'deki 27 test bu toplamın içindedir, ayrıca
  sayılmamıştır; kategori 2'nin geri kalanında başka mock kullanan testler de vardır (`ScriptedClient`, sahte SMTP).
- **3:** H6 entegrasyon betikleri (`e2e/h7-05/run_h6_scripts.py`, değiştirilmeden) de koşar: 41 kontrolün 39'u PASS.
  Kalan 2 (H6-06 E-12, H6-07 A-10) H7-05'te belgelenmiş bilinçli davranış değişikliğidir (D01) ve `main`'de de
  birebir aynıdır; sarmalayıcı bunları "beklenmeyen hata" saymaz. Bu kontroller tabloya katılmamıştır.
- **4 ve 6:** `h7-01-real-llm` iş akışı yalnızca üretim kodu, H7-01 betiği veya `GenerationPanel.tsx` değiştiğinde
  PR'da tetiklenir; bu PR `GenerationPanel.tsx`'i değiştirdiği için koştu ([51322891612](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51322891612)).
  Kategori 4'teki H7-01 (21) satırı `mvp-integration` koşusudur; LLM adımları orada yoktur.
- **7:** CI'da bulut anahtarı yoktur; H7-01 `LLM-REAL` (Groq) adımı koşmadı ve başarılı sayılmamıştır. Groq ve Gemini ile gerçek çağrı kanıtı H8-03 / #60'tadır
  (`docs/deployment/h8-03/`); bu görevde ücretli servise istek gönderilmedi.
- **Engellenen senaryo:** yok.

### 5.2 Gerçek ve mock ayrımı

| Senaryo | Gerçek | Mock |
|---|---|---|
| Giriş, JWT, kilit, şifre sıfırlama | Tarayıcı + backend + PostgreSQL + SMTP yakalayıcı (H5-03) | Bileşen testleri |
| Kilit süresinin dolması | Kilit sunucu tarafında sona erdirilir (`db_probe.py axes-expire`; gerçek 15 dk beklenmez); istemci saati ileri alınsa da kilit sürer (LOCK-3/4) | — |
| LLM üretimi | Ollama, arayüzden başlatılır (H9-02; H7-01 `LLM-OLLAMA`) | `ScriptedClient` (backend), sahte API (frontend) |
| Model hatası: bağlantı kesintisi, erişilemeyen sağlayıcı, yapılandırılmamış sağlayıcı | H7-01 MVP-05/13/14, H7-06 DEMO-11 (gerçek kapalı port) | Ayrıca API sözleşmesi |
| Kota, hız sınırı, geçersiz çıktı, model bulunamadı, sağlayıcı kullanılamıyor | — (ücretli servislerde güvenle tetiklenemez; H8-03'te zaman aşımı, olmayan model ve geçersiz anahtar gerçek tetiklenmiştir) | Kategori 8 + frontend fallback notu testleri |
| Sandbox yürütmesi | Docker (H7-02, H7-06, H8-06, PDQ-REPORT, H9-02) | — |

## 6. Bulunan kusurlar ve düzeltmeler

| # | Kusur | Etki | Düzeltme ve regresyon testi |
|---|---|---|---|
| 1 | Backend H8-06'dan beri `generation.protocol` (istem sürümü, güvenlik politikası) ve `llm_settings` döndürüyordu; frontend tipi bu alanları tanımlamıyordu, canlı analiz özeti istem sürümünü göstermiyordu | Üretim metadata'sı arayüzde eksikti (İST-13 tekrar edilebilirlik) | Tip sözleşmeye eşitlendi; "Üretim yöntemi ve model" kartına istem sürümü / güvenlik politikası satırı eklendi. Kural tabanlıda "İstem yok", eski kayıtta "Kayıtta yok" yazılır. Bileşen testleri + gerçek Ollama E2E'de `pytest_v2 · generated_code_policy_v2` arayüzde görüldü |
| 2 | Test ayrıntısındaki "Yürütmeye hazır" satırı yürütme denemelerine bakmadan "Evet (henüz çalıştırılmadı)" yazıyordu; aynı panel "#1 Geçti" denemesini gösterirken çelişki oluşuyordu (H9-02 ilk CI koşusunun gerçek ekran görüntüsünde fark edildi) | Kullanıcı yürütülmüş testi çalıştırılmamış sanabilirdi | Deneme varsa "Evet (yürütüldü; denemeler aşağıda)". Bileşen regresyon testi + `llm_ui.cjs` tarayıcı kontrolü |

Backend kaynaklı yeni kusur bulunmadı. Hibrit yöntemde LLM çıktısının tamamı geçersizse analiz "Hibrit" kalır ve
testler senaryo bazında kural tabanlı testle değiştirilir (H6-01 politikası; fallback değildir). Bu durumda test
bazındaki etiketlerin doğru kaldığı (`RULE_BASED`) yeni bir API testiyle sabitlendi; yöntemin bilimsel tanımı
değiştirilmedi.

## 7. Canlı ilerleme ve ETA

H9-01'de FLOW-04'ün kök nedeni (çok hızlı yürütmede ETA penceresinin örneklemeyle yakalanamaması) bulunmuş ve
deterministik sözleşme denetimiyle düzeltilmişti (`docs/testing/h9-01/README.md` §9); bu inceleme yinelenmedi.
Bu görevde aynı sözleşme arayüze taşındı:

- **Uydurma ETA yok:** sonuçlanan test 3'ten azken arayüz sayısal ETA gösteremez.
- **Geçerli biçim:** kalan test varken gösterilen tahmin `>= 1 sn`; kalan test yokken yalnızca `~0 sn` veya
  "Hesaplanamıyor".
- **Gerçek ETA gözlemi zorunlu ve deterministik:** kontrollü OUT modülündeki zaman aşımı testi tahmin penceresini
  en az `OVERRUN_GRACE_MS` (5 sn) açık tutar; arayüz 3 sn'de bir yokladığı için pencerede en az bir güncelleme düşer.
  Sayısal ETA görülmezse adım FAIL olur. Ürüne bekleme eklenmedi; ETA doldurulmadı.

Yeni koşul eskisinin bütün koşullarını (birden fazla sayaç değeri, ekran görüntüsü) içerir ve üstüne sözleşmeyi ve
sayısal ETA'yı zorunlu kılar; yani daha güçlüdür. CI'da gözlenen örnekler:

| Sonuçlanan test | Arayüzdeki ETA | Değerlendirme |
|---|---|---|
| 0 / 6 | Hesaplanamıyor | Yetersiz veri, doğru |
| 4 / 6 | ~1 sn | Gerçek tahmin |
| 4 / 6 | Hesaplanamıyor | Zaman aşımı testi 5 sn payı aştı; ürün sözleşmesi |

Yürütme günlüğü: sonuç ekranındaki 6 satırın her birinde durum etiketi, süre, hata türü ve kaynağı ile atlama
nedeni API'deki yürütme kaydıyla karşılaştırıldı. Meşru assertion FAIL (`Kaldı`) ve kurulum/çağrı ERROR'ı (`Hata`)
ayrı gösterildi.

## 8. Gerçek Ollama ile arayüzden LLM tabanlı ve hibrit üretim

`e2e/h9-02/run.py` + `llm_ui.cjs`. Kullanıcı proje sayfasındaki formda yöntemi, sağlayıcıyı (Ollama), sunucu izin
listesindeki modeli seçer ve **fallback'i kapatır**: model başarısız olsaydı sonuç kural tabanlı üretimle
maskelenmez, adım FAIL olurdu.

| | LLM tabanlı (DIRECT_LLM) | Hibrit |
|---|---|---|
| Arayüzün gönderdiği istek | `DIRECT_LLM`, `OLLAMA`, `qwen2.5-coder:1.5b`, fallback `false` | `HYBRID`, aynı |
| Kullanılan yöntem / model (API ve arayüz) | LLM tabanlı · Ollama · `qwen2.5-coder:1.5b` | Hibrit · aynı |
| Fallback | Uygulanmadı | Uygulanmadı |
| PostgreSQL `LlmCall` | 17 çağrı, tamamı `SUCCESS`, tamamı `OLLAMA` / `qwen2.5-coder:1.5b`, gecikmesi ölçülmüş | 17, aynı |
| Üretilen test | 17, tamamı `LLM` | 17 (13 `LLM`, 4 kural tabanlı yedek) |
| Doğrulama | 13 geçerli; geçersizler: 3 sözdizimi geçersiz, 1 statik olarak doğrulanamadı | 17 geçerli |
| Sandbox yürütmesi | 13 test: 12 PASS, 1 FAIL | 17 test: 16 PASS, 1 FAIL |

Tek FAIL bir altyapı hatası değil, meşru assertion sonucudur: kontrollü `destek_api` fixture'ında bilinen yetki açığı
vardır (DST-04-USER PATCH: beklenen 403, gözlenen 200). Aynı FAIL kural tabanlı analizde de görülür (16/17 PASS) ve
güvenlik ekranında doğrulanmış API1:2023 bulgusu olarak raporlanır (`ekran-goruntuleri/12-guvenlik-bulgulari.png`).
| İstem sürümü (API = arayüz) | `pytest_v2` · `generated_code_policy_v2` | aynı |

Doğrulanan kurallar: geçersiz hiçbir test sandbox'a gönderilmedi; yürütülen her test `VALID` (yalnızca
`VALID` + `execution_ready` testler yürütülür); düzeltme en fazla bir kez; doğrudan LLM'de kural tabanlı test yok;
test ayrıntısında LLM testi için Ollama modeli, kural tabanlı test için "dil modeli kullanılmadı" yazıyor.
Model çıktısı deterministik olmadığından belirli bir test sayısı değil, kayıtların kendi içinde ve arayüzle
tutarlılığı doğrulanır. Gözlenen dağılım H8-03'teki gerçek ölçümle aynıdır (13/17 ilk geçişte geçerli; hibritte
4 değiştirme).

## 9. Kabul kriterleri

| # | Kriter | Durum | Kanıt |
|---|---|---|---|
| 1 | Frontend–backend–veritabanı–AI servis entegrasyonu otomatik testlerle doğrulanmıştır | Karşılandı | §5.1 kategori 3–6; H8-01 `analyze`, H8-06 FLOW-01…04, H9-02 (arayüz → API → Celery/Redis → Ollama → PostgreSQL → Docker) |
| 2 | JWT oturum yönetimi, hesap kilitleme ve SMTP şifre sıfırlama akışları test edilmiştir | Karşılandı | H5-03 AUTH-1…3 (süresi dolan access → refresh, yenileme, iptal edilen refresh), LOCK-1…4, RESET-1…5 (SMTP bağlantısı, eski parola reddi, kullanılmış/geçersiz bağlantı), E2E-17-18 (çıkış), H7-01 JWT-RACE; backend `test_auth_api.py` (H9-01) |
| 3 | Proje CRUD, arşiv yükleme ve bağımsız referans JSON işlemleri gerçek API ve veritabanı üzerinden doğrulanmıştır | Karşılandı | H5-03 E2E-04/04b (geçerli ve bozuk ZIP), E2E-05…10 (liste, detay, güncelleme, PostgreSQL), E2E-14-16 (geçerli/geçersiz referans), E2E-11-13 (AnalysisRun), E2E-23-25 (silme, CASCADE); H8-01 H8-E2E-03/04/11 |
| 4 | AST analiz çıktıları ve beş HTTP metodunu kapsayan test üretimi akışı çalışmaktadır | Karşılandı | H7-01 MVP-09, H7-06 DEMO-05, H8-06 FLOW-03 ve UI `flow_endpoints_five_methods`; belirsizlikler "Belirsizlik" sütununda ve bilinmeyen izinler `null` olarak korunur (`test_ast_unknown_permission_stays_null_not_empty_list`) |
| 5 | Kural tabanlı, LLM tabanlı ve hibrit üretim yöntemleri ile model seçimi entegrasyonu doğrulanmıştır | Karşılandı | Arayüzden: kural tabanlı (H7-01 MVP-06, H7-06 DEMO-04), LLM tabanlı ve hibrit gerçek Ollama ile (§8; H7-01 `LLM-OLLAMA`: 15/15 başarılı çağrı, fallback yok), yapılandırılmamış/erişilemeyen sağlayıcı (MVP-05/13/14); izin listesi ve anahtar sızmaması (MVP-04, H9-02 LLM-00). Gemini/Groq seçimi API sözleşmesi ve izin listesiyle test edilir; gerçek çağrı bu görevde yapılmadı (§5.1 not 7) |
| 6 | AnalysisRun durumları, asenkron görev bilgileri, doğrulama sonuçları ve fallback bilgileri arayüze doğru yansımaktadır | Karşılandı | H8-06 FLOW-02 (QUEUED → … → EXECUTING → SCANNING → COMPLETED, Celery görev kimliği kayıt ve logda aynı), H7-01 MVP-06/08/14 (QUEUED, GENERATED, FAILED), `StatusBadge` 10 durum; doğrulama: §8 ve MVP-10; fallback: MVP-13, DEMO-11, kategori 8 ve 7 bileşen testi |
| 7 | Güvenli Docker sandbox yürütmesi kontrollü fixture üzerinde uçtan uca doğrulanmıştır | Karşılandı | H7-02 H702D-00…09 (izolasyon: ağ yok, root değil, salt okunur, socket bağlı değil, container silindi), H8-06 FLOW-04/OUT-01, gerçek Docker pytest (6), PDQ-REPORT R-01, H9-02 |
| 8 | Test sonuçları, test bazında canlı ilerleme, yürütme logları ve ETA bilgileri gerçek backend verileriyle görüntülenmektedir | Karşılandı | §7; H8-06 UI `live_progress_and_eta` ve `outcome_categories` (beş kategori, satır bazında API karşılaştırması), H7-02 H702D-02/05, H7-06 DEMO-04/09 (yenilemede korunur) |
| 9 | Güvenlik bulguları ve bulguya özel düzeltme önerileri doğru görüntülenmektedir | Karşılandı | H8-06 SECF-01 ve UI `findings_classes_owasp_recommendation` (VERIFIED/POSSIBLE/UNCERTAIN, OWASP API 2023, öneri sayısı API ile aynı); H7-02 H702D-04/05/06B (Bandit, `check --deploy`, BOLA: beklenen 403 ↔ gözlenen 200 → VERIFIED) |
| 10 | Hata, timeout, yetkisiz erişim ve bağlantı kesintisi durumları kontrollü biçimde yönetilmektedir | Karşılandı | H5-03 NET-1/2, AUTH-3, E2E-16; H7-01 MVP-02/05/07/14; sahiplik adımları (401/404); kategori 8 (9 hata sınıfı, fallback açık/kapalı, ham metin sızmaz); frontend `errors.test.ts`, `session-guard.test.tsx` |
| 11 | Kullanıcı sahipliği ve veri izolasyonu entegrasyon akışında korunmaktadır | Karşılandı | H5-03 E2E-19-22, H7-01 MVP-15, H7-02 H702D-08 ve H702-07, H7-06 DEMO-10, H8-01 H8-E2E-09, PDQ-REPORT R-05 (rapor: başka kullanıcı 404, anonim 401, silemez); yenileme ve yeniden giriş sonrası kalıcılık: H5-03 E2E-23-25, NET-2, H7-01 MVP-12, H7-06 DEMO-09 |
| 12 | Gerçek servis testleri ile mock kullanılan testler ayrı belgelenmiştir | Karşılandı | §5.1 ve §5.2 |
| 13 | Kritik kullanıcı akışlarına ilişkin entegrasyon testleri başarılıdır; başarısız, engellenmiş veya atlanan senaryolar gerekçeleriyle raporlanmıştır | Karşılandı | §5.1: FAIL/ERROR yok; SKIP ve koşulmayan bulut LLM senaryoları gerekçeli; H6 betiklerindeki 2 bilinçli değişiklik açıklandı |
| 14 | Entegrasyon testleri, regression testleri, çalıştırma yönergeleri ve ilgili commit/PR bağlantıları GitHub reposunda mevcuttur | Karşılandı | Bu belge, `e2e/` betikleri, §10, PR #132 |

PDF/JSON raporlama (issue maddesi): PDQ-REPORT R-01…R-06 — rapor sekmesi, dört bölüm, PDF ve JSON oluşturma ve
tarayıcı indirmesi, PDF metninin ve JSON içeriğinin API kayıtlarıyla tutarlılığı, yalnızca seçilen bölümler,
silme, sahiplik ve dosya izinleri. Bağımsız etiketi olmayan analizde değerlendirme metrikleri seçilemez (R-UI-02);
metrik uydurulmaz.

## 10. Çalıştırma

CI'da her PR'da `mvp-integration` iş akışı çalışır. Yerelde (Docker gerekir), depo kökünden:

```bash
# Temiz Compose kurulumu (README adımları) — 28000/28080 portları
bash e2e/h8-06/clean_install.sh /tmp/tk-clean "$(git branch --show-current)" /tmp/tk-evidence
cd /tmp/tk-clean
npm install --prefix /tmp/pw playwright@1.55.0 && /tmp/pw/node_modules/.bin/playwright install chromium
export NODE_PATH=/tmp/pw/node_modules
python e2e/h8-06/run.py --base http://127.0.0.1:28080 --out /tmp/tk-evidence/h8-06
python e2e/pdq-report/run.py --base http://127.0.0.1:28080 --front http://127.0.0.1:28080 --out /tmp/tk-evidence/pdq-report
python e2e/h9-02/run.py --base http://127.0.0.1:28080 --out /tmp/tk-evidence/h9-02
```

Hedefli testler:

```bash
cd backend && python -m pytest core/tests/test_h9_02_llm_failure_api_contract.py   # PostgreSQL gerekir
cd frontend && npx vitest run src/features/analysis/live/LiveAnalysis.test.tsx
```

H5-03, H7-01, H7-02 ve H7-06 betiklerinin yönergeleri kendi `README.md` dosyalarındadır.

## 11. Ekran görüntüleri

Hepsi son commit'in CI koşusunda gerçek ortamda alınmıştır; kullanıcı adları rastgele sentetiktir, parola, token
veya anahtar içermez.

| Dosya | Akış |
|---|---|
| `ekran-goruntuleri/01-hesap-kilidi.png` | Üç hatalı girişten sonra kilit; kalan süre sunucudan |
| `ekran-goruntuleri/02-sifre-sifirlama-basarili.png` | SMTP bağlantısıyla parola güncellendi |
| `ekran-goruntuleri/03-referans-json.png` | Bağımsız referans JSON kaydı |
| `ekran-goruntuleri/04-yetkisiz-erisim.png` | Başka kullanıcının projesi: backend 404, arayüz "bulunamadı" |
| `ekran-goruntuleri/05-baglanti-hatasi.png` | Backend durunca güvenli bağlantı hatası |
| `ekran-goruntuleri/06-ast-bes-metot.png` | Gerçek AST: beş HTTP metodu |
| `ekran-goruntuleri/07-llm-ozet-ollama.png` | LLM tabanlı: istenen = kullanılan Ollama modeli, fallback uygulanmadı, istem sürümü |
| `ekran-goruntuleri/08-hibrit-test-ayrintisi.png` | Hibrit: 13 LLM + 4 kural tabanlı; LLM testinin modeli ve yürütme denemesi |
| `ekran-goruntuleri/09-fallback.png` | Yapılandırılmamış sağlayıcıda (Groq) kural tabanlı fallback: güvenli neden, "Dil modeli kullanılmadı", "bu testler LLM çıktısı değildir" |
| `ekran-goruntuleri/10-canli-ilerleme-eta.png` | 4 / 6 test, gerçek ETA "~1 sn" |
| `ekran-goruntuleri/11-sonuc-kategorileri.png` | PASS, FAIL, ERROR, TIMEOUT, SKIPPED ayrı |
| `ekran-goruntuleri/12-guvenlik-bulgulari.png` | Sınıf, önem, OWASP API 2023, bulguya özel öneri |
| `ekran-goruntuleri/13-pdf-rapor.png` | PDF raporu oluşturuldu ve indirildi |

## 12. Sınırlılıklar ve bağlantılar

- Bulut LLM (Groq, Gemini) bu görevde çağrılmadı; gerçek çağrı kanıtı H8-03 / #60. Kota ve hız sınırı yalnızca
  mock ile doğrulanır.
- Gerçek Ollama testi küçük bir modelle (`qwen2.5-coder:1.5b`) koşar; model kalitesi değerlendirmesi değildir
  (H9-04 / #67).
- Kilit süresinin dolması sunucu tarafında zaman geriye çekilerek test edilir; gerçek 15 dakika beklenmez.
- Yerel geliştirme makinesinde Docker kurulu olmadığı için Compose ve tarayıcı senaryoları CI'da koşturuldu;
  hedefli backend ve frontend testleri yerelde de koşuldu.
- Sandbox sonuç protokolünün süreç dışı gözlemcisi (#114) ve kapsamlı güvenlik denetimi (H9-05 / #68) bu görevin
  dışındadır.
- Bağlantılar: PR #132, issue #65, H9-01 raporu `docs/testing/h9-01/README.md`.
