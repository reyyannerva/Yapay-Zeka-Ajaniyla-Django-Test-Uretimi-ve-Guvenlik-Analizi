# H9-05 — Güvenlik Testleri ve Sandbox İzolasyon Doğrulaması (#68)

**Kapsam:** TestKalkan'ın kendi güvenliği, güvenilmeyen kodun sandbox'ta çalıştırılması ve hedef Django/DRF
projelerindeki zafiyetlerin tespiti. Bu rapor önceki haftaların kanıtlarını yeniden kullanır, kanıtı eksik olan
noktaları yeni testlerle kapatır ve kalan riskleri açıkça yazar.

**Temel commit:** H9-04 birleşmesi sonrası `main`. Taramalar `8d495be` çalışma ağacında yapıldı. H9-05 dalı ürün
kodunda yalnızca hedef proje bulgularının öneri kataloğunu genişletir (G-17, §8.3). Python 3.12, Django 5.2.20.

## 1. Üç ayrı güvenlik katmanı

Bu üç katman birbirine karıştırılmamalıdır. Birinin güvenli olması ötekilerin güvenli olduğunu göstermez.

| Katman | Soru | Tehdit modeli | Ana kanıt |
|---|---|---|---|
| **A — Uygulama güvenliği** | TestKalkan'ın API'si, kimlik doğrulaması, verisi ve dağıtımı güvenli mi? | İnternetten gelen kimliği doğrulanmış veya doğrulanmamış saldırgan, başka kullanıcının verisini hedefleyen kullanıcı | §3–§6 |
| **B — Güvenilmeyen kodun güvenli yürütülmesi** | Yüklenen proje ve üretilen testler çalışırken ana servislere, sırlara ve host'a ulaşabilir mi? | Yüklenen proje kodu saldırgandır. Sandbox içinde istediği kodu çalıştırabileceği **varsayılır** | §7 |
| **C — Hedef projede zafiyet tespiti** | TestKalkan, analiz ettiği projedeki güvenlik sorunlarını doğru sınıflandırıp önerebiliyor mu? | Ürün işlevinin doğruluğu (yanlış pozitif/negatif) | §8 |

## 2. Kabul kriteri → kanıt → boşluk matrisi

"Önceki kanıt" sütunu bu haftadan önce var olan ve CI'da sürekli çalışan testleri gösterir. "H9-05" sütunu bu
issue'da eklenen kanıtı gösterir. Test sayıları fonksiyon sayısıdır (parametrize vakalar daha fazladır).

| # | Kabul kriteri | Önceki kanıt | Boşluk | H9-05 | Durum |
|---|---|---|---|---|---|
| 1 | Bandit ve `check --deploy` yapılmış ve değerlendirilmiş | H8-05 §4.3 (`check --deploy`), H7-02 Bandit **hedef proje** taraması | Ürün kodunun kendi Bandit taraması yoktu. `check --deploy` profilleri regresyon testiyle korunmuyordu | Bandit 1.8.6 ürün + test kodu (§4.1), 4 profilde `check --deploy` (§4.2), 4 regresyon testi | ✅ |
| 2 | OWASP Top 10 ve Django checklist kapsamında senaryolar | H8-05 DEP-01..03, `test_h8_05_deploy_hygiene` (7) | Web Top 10 ile API Top 10 ayrımı belgelenmemişti | §5 iki ayrı liste, sürümleriyle | ✅ |
| 3 | Kimlik doğrulama, yetki, sahiplik, kilitleme, şifre sıfırlama | `test_auth_api` (19), `test_auth_lockout` (7), `test_h5_03_lockout_info` (6), `test_h8_06_logout_rotation` (4), `test_pdq_refresh_concurrency`, `test_h6_02_ownership` (11) | Bütün nesne türleri × bütün yöntemler için iki kullanıcılı matris yoktu. JWT uç durumları, admin girişi üzerinden kilit atlatma ve sıfırlama uç noktalarının hız sınırı test edilmemişti | `test_h9_05_security_gaps.py` (§6.1–§6.4) | ✅ |
| 4 | Güvenli arşiv yükleme, olumsuz girdiler | `test_project_api` (56): zip slip, sembolik bağ, sıkıştırma bombası, boyut aşımı 413, yanlış tür, içerik import/yürütme yok, hız sınırı | Yok | Yeniden kullanıldı (§6.5) | ✅ |
| 5 | Hassas bilgi API'ye, loglara, frontend'e sızmıyor | `test_h6_02_error_format_leakage` (19), `test_h8_04_logging`, `test_h6_06_end_to_end::test_secrets_in_second_project_never_leak`, H7-02 kanıt redaksiyonu | Sıfırlama belirteci ve parolaların loglara düşmediği; bozuk `Authorization` başlıklarının yanıtta yankılanmadığı | 2 yeni test (§6.6) | ✅ |
| 6 | Sandbox'ın ana servislerden izolasyonu | H8-05 canlı 26/26 (NET, GATE, SBX, HOST), `test_h7_02_real_docker` (29), `test_h8_05_sandbox_gate` (24) | Belgedeki sınırlar ile çalışan yapılandırmanın karşılaştırması | §7.1 | ✅ |
| 7 | Ağ, dosya sistemi, yetki, CPU, bellek, zaman aşımı | `test_h7_02_real_docker` (CI'da gerçek Docker), H8-05 SBX-01..07 | Yok | Son `main` CI kanıtı okundu (§7.2) | ✅ |
| 8 | Yetkisiz kaynak erişimi engelli, başarısız yürütmede temizlik | GATE-01 (15 politika dışı istek reddi), SBX-07, `cleanup.json` | Yok | §7.3 | ✅ |
| 9 | Hedef proje analizi kontrollü senaryolarda doğrulanmış | `test_h7_02_security` (21), `test_h7_05_regressions` (17), H7-03 sürpriz değerlendirme, PyGoat dev bölümü | Yok | §8 | ✅ |
| 10 | Bulgular doğrulanmış / olası / belirsiz sınıflandırılıyor | `core/security_analysis.py` kuralları, `test_h7_05_regressions` (d02), `test_security_finding` (7) | Yok | §8.2 | ✅ |
| 11 | OWASP eşleştirmeleri ve bulguya özel öneriler | `test_owasp_mapping_is_2023_only_and_null_without_match`, `test_recommendation_catalogue_covers_every_mapped_rule` | **G-17:** Katalog dışındaki Bandit kuralları (`BANDIT_GENERIC`) ve çoğu `check --deploy` uyarısı (`CHECK_DEPLOY`) genel öneri alıyordu | 75 Bandit kuralı ve Django'nun bütün `security.*` denetimleri için kurala özgü öneri; 2 test (§8.3) | ✅ |
| 12 | Sorunlar belgelenmiş, giderilenler regresyon testli | H8-05 B1–B11 | — | §9 hata kaydı | ✅ |
| 13 | Çözülemeyen kritik sorunlar teslim engeli olarak belirtilmiş | H8-05 §7 | H8-05'in #68'e devrettiği R1, R2, R5 yeniden değerlendirilmeliydi | §10 | ✅ |
| 14 | Testler, çıktılar, kontrol listesi, rapor ve bağlantılar repoda | — | — | Bu klasör ve PR | ✅ |

## 3. Yeni testler

[`backend/core/tests/test_h9_05_security_gaps.py`](../../../backend/core/tests/test_h9_05_security_gaps.py):
16 test fonksiyonu, 26 test vakası. Yerelde PostgreSQL 16 ile 26/26 PASS. CI'da `mvp-integration` backend işinde
çalışır.

| Bölüm | Test | Ne doğrular |
|---|---|---|
| Sahiplik | `test_other_user_cannot_reach_any_owned_object_with_any_method` | 19 istek: proje ve gereksinim için GET/PUT/PATCH/DELETE; analiz detayı, AST, yürütmeler, bulgular, raporlar (GET+POST), yürütme başlatma; üretilen test; rapor GET/indir/DELETE. Hepsi 404, yanıtta `Traceback` yok, nesneler değişmedi |
| Sahiplik | `test_other_user_lists_and_filters_never_contain_owned_ids` | Liste ve filtre yanıtlarında sahibin kimlikleri yok |
| Sahiplik | `test_other_user_cannot_create_into_owned_project` | Başkasının projesine analiz veya gereksinim eklenemez (400) |
| JWT | `test_refresh_token_is_not_accepted_as_access_token` | Refresh belirteci API'de 401 |
| JWT | `test_access_token_is_not_accepted_by_refresh_endpoint` | Access belirteci refresh uç noktasında 401 |
| JWT | `test_token_signed_with_another_key_is_rejected` | Başka anahtarla imzalanmış, `exp` değeri değiştirilmiş veya imzasız (`alg: none`) belirteç 401 |
| JWT | `test_malformed_authorization_headers_are_401_without_details` | 10 bozuk başlık: 401, iz yığını yok, belirteç yanıtta yankılanmıyor |
| Kilit | `test_lockout_cannot_be_bypassed_through_admin_login` | API'de 3 hata → kilit. Doğru parola `/admin/login/` üzerinden de oturum açmıyor; API kilidi sürüyor |
| Sıfırlama | `test_password_reset_endpoints_are_rate_limited` | Sıfırlama isteği ve onayı: 11. istek 429 |
| Sızıntı | `test_reset_token_and_passwords_never_reach_logs` | Sıfırlama belirteci, eski ve yeni parola hiçbir log kaydında yok |
| Dağıtım | `test_production_defaults_pass_check_deploy` | Üretim varsayılanları: `check --deploy` temiz, çıkış 0 |
| Dağıtım | `test_local_http_profile_only_relaxes_transport_settings` | Yerel HTTP profili yalnızca W004, W008, W012, W016 verir |
| Dağıtım | `test_production_without_shared_cache_or_secret_key_refuses_to_start` | Paylaşılan önbellek yoksa `core.E001`; boş `DJANGO_SECRET_KEY` ile başlamaz |
| Dağıtım | `test_debug_profile_is_flagged_by_check_deploy` | `DEBUG=true` → W018 |
| Öneri (G-17) | `test_every_bandit_rule_gets_a_rule_specific_recommendation` | Bandit 1.8.6'nın 75 kuralının her biri kurala özgü öneri anahtarı alır. Kural listesi CI'da kurulu Bandit'in kendi listesiyle de karşılaştırılır. Genel metin yalnızca bilinmeyen kimlik için kalır |
| Öneri (G-17) | `test_every_django_security_check_gets_a_specific_recommendation` | Kurulu Django kaynağındaki her `security.*` denetimi özel öneri alır. Checklist ile birleşenler o anahtarı korur (ör. W018 → `DEBUG_ENABLED`) |

`check --deploy` testleri ayrı süreçte çalışır. Ortamdaki `DJANGO_`, `SECURE_`, `SESSION_`, `CSRF_` ve `CACHE_URL`
değişkenlerini temizler ve her seferinde sentetik bir anahtar üretir. Gerçek gizli değer kullanılmaz ve yazılmaz.

## 4. Statik analiz ve dağıtım kontrolleri

### 4.1 Bandit (ürün kodu)

- **Araç:** Bandit 1.8.6 (`backend/requirements-runtime.txt` ile aynı sürüm).
- **Kapsam:** `backend/config`, `backend/core`, `backend/docker`, `agent`. Testler ve migration'lar hariç.
- **Boyut:** 152 dosya, 16.587 satır.
- **Ham çıktı:** [`ham/bandit-urun.json`](ham/bandit-urun.json).
- **Sonuç:** 24 bulgu. **HIGH önem: 0.** Tarama hatası yok.
- **Yaklaşım:** Hiçbir kural kapatılmadı ve yeni `nosec` eklenmedi.

| Kural | Önem / güven | Adet | Konum | Değerlendirme |
|---|---|---|---|---|
| B103 | Orta / orta | 1 | `core/sandbox/workspace.py:215` `os.chmod(root, 0o755)` | **Kabul.** Sandbox kullanıcısı (uid 10001) salt okunur bağlanan çalışma alanını okuyabilmeli. Dizinde gizli değer yok. Yazma izni yalnızca sahibinde |
| B104 | Orta / orta | 1 | `core/sandbox/gate.py:561` `0.0.0.0` | **Kabul.** Kapı yalnızca iç `sandbox-control` ağında dinler. `ALLOW_FROM=worker` ile kaynak adres denetlenir (H8-05 GATE-02) |
| B108 | Orta / orta | 3 | `/sandbox/work`, `/tmp` sabitleri; DockerExecutor `HOME=/tmp`; gunicorn `worker_tmp_dir=/dev/shm` | **Yanlış pozitif.** Container içindeki yollardır, host'taki paylaşılan `/tmp` kullanılmaz. Container'da `/tmp` `noexec` tmpfs'tir |
| B314 | Orta / yüksek | 2 | `agent/test_generation/{llm,rule_based}/runner.py` `xml.etree` | **Düşük risk, düzeltilmedi.** Deney komut satırı araçlarıdır, backend ürün yolundan import edilmez. Okunan XML, aynı süreçte üretilen JUnit çıktısıdır. expat 2.6.0 dış varlık açılımını varsayılan olarak yapmaz |
| B406 | Düşük / yüksek | 1 | `core/reporting/pdf.py` | **Yanlış pozitif.** Yalnızca `xml.sax.saxutils.escape` import edilir, ayrıştırma yapılmaz |
| B106 | Düşük / orta | 1 | `generate_query_samples.py` | **Yanlış pozitif.** Örnek veri betiğinde sentetik parola |
| B404 / B603 | Düşük / yüksek | 5 / 8 | sandbox runner, Bandit çağrısı, agent runner'ları | **Kabul.** Sabit argv, `shell=False`. Kullanıcı girdisi komut olarak yorumlanmaz. Bandit hedef projeye `-I` ve güvenilir yapılandırmayla çalışır (`test_bandit_runs_with_trusted_config_and_ignores_project_config`) |
| B405 | Düşük / yüksek | 2 | `xml.etree` import'ları | B314 ile aynı değerlendirme |

**Sonuç:** Ürün kodunda düzeltme gerektiren Bandit bulgusu yok.

**Test kodu ayrıca tarandı** ([`ham/bandit-testler-ozet.json`](ham/bandit-testler-ozet.json)). HIGH önem 0,
MEDIUM 8. Bunların 7'si B108 (container yolu iddiaları). 1'i B102 `exec`: `test_h7_05_regressions.py:257`
sunucu tarafı sabit bir dizgeyi çalıştırır, kullanıcı girdisi değildir. LOW bulguların 2.330'u B101 (`assert`)
ve pytest için beklenen davranıştır. Test kodu ürün imajında yürütülmez.

### 4.2 `manage.py check --deploy`

Ham çıktı: [`ham/check-deploy.txt`](ham/check-deploy.txt). Gizli anahtar her koşuda sentetik ve rastgeledir, dosyaya
yazılmadı.

| Profil | Ayarlar | Sonuç | Çıkış |
|---|---|---|---|
| Üretim varsayılanı | `DEBUG=false`, SECURE_* varsayılan, `CACHE_URL` tanımlı | "no issues (1 silenced)" | 0 |
| Yerel Docker demosu | `.env.docker.example` HTTP değerleri | W004, W008, W012, W016 | 0 |
| Paylaşılan önbellek yok | `DEBUG=false`, `CACHE_URL` yok | `core.E001` (ürünün kendi kontrolü) | 1 |
| Geliştirme | `DEBUG=true` | W004, W008, W012, W016, **W018** | 0 |

- **Susturulan kontrol:** `axes.W006`. django-axes uyarısıdır. Kilit kullanıcı adına göre uygulanır ve bilinçli
  olarak susturulmuştur (H4-02). Güvenlik uyarısı (`security.W***`) susturulmamıştır.
- **Yerel HTTP profili:** Yalnızca TLS gerektiren ayarları gevşetir; bu yalnızca yerel demo içindir.
- **Üretim:** HTTPS dış vekil arkasında varsayılan ayarlar kullanılır (H8-05 DEP-03).
- **Regresyon:** Her dört profil §3'teki testlerle korunur.

### 4.3 Bağımlılık taraması

Bu tarama **bütün bağımlılıkların güvenli olduğunu iddia etmez**. Bilinen ve yayımlanmış zafiyetleri, tarama anındaki
veritabanına göre listeler. İmaj taraması (Trivy) H8-05 §6'dadır ve bu hafta yeniden çalıştırılmadı.

| Kapsam | Araç | Bulgu | Değerlendirme |
|---|---|---|---|
| Python çalışma zamanı kilidi (`requirements-runtime.lock.txt`, 96 paket) | pip-audit 2.10.1 ([ham](ham/pip-audit-runtime.json)) | 1: `pillow 13.0.0` CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9), düzeltme sürümü yok | **Erişilemez.** `ImageMath` bölme/mod taşmasıyla çökme. Pillow yalnızca reportlab bağımlılığı olarak gelir. Ürün kodu PIL'i import etmez ve `ImageMath` kullanmaz. Kullanıcı görüntü yüklemez. Düzeltme yayımlanınca kilit güncellenmeli |
| npm üretim bağımlılıkları | npm audit, `--omit=dev` ([ham](ham/npm-audit-uretim.json)) | `react-router` HIGH (4 bulgu), `react-router-dom` orta, `zod` HIGH | §4.4 |
| npm geliştirme bağımlılıkları | npm audit ([ham](ham/npm-audit-tumu.json)) | Ek olarak `vitest`/`tinypool` CRITICAL, `jsdom`/`parse5` HIGH, `@vitest/mocker` orta | **Üretime gitmez.** Yalnızca CI ve yerel birim testlerinde çalışırlar. Frontend imajı yalnızca derlenmiş statik dosyaları sunar. Büyük sürüm geçişiyle düzeltilir (Hafta 10) |

### 4.4 Frontend üretim bağımlılıklarının erişilebilirlik analizi (H8-05 R5)

| Bulgu | Uygulamada erişilebilir mi? | Gerekçe |
|---|---|---|
| GHSA-wrjc-x8rr-h8h6, GHSA-7m2v-44vx-v55w: `<Link>`/`navigate`/`redirect()` açık yönlendirme (ters eğik çizgi, sekme) | **Hayır** | Saldırganın etkileyebildiği tek hedef girişten sonraki dönüş yoludur. [`safeReturnPath`](../../../frontend/src/features/auth/returnPath.ts) yalnızca kökten başlayan, tek eğik çizgili ve izinli karakterli yolları kabul eder (sekme ve `\` reddedilir; kodlanmış hâli de denetlenir). `returnPath.test.ts` ile korunur. Diğer `navigate` hedefleri sabit veya sunucunun döndürdüğü sayısal kimliktir |
| GHSA-337j-9hxr-rhxg: `deserializeErrors()` | **Hayır** | Yalnızca veri yönlendiricisi ve SSR hidrasyonunda çalışır. Uygulama `createBrowserRouter`/loader/SSR kullanmaz |
| GHSA-x8j4-g9rr-8j87: `matchPath` ReDoS | **Düşük** | Saldırgan çok sayıda eğik çizgili bir bağlantıyla yalnızca kurbanın kendi sekmesini yavaşlatabilir. Sunucu etkisi yok |
| GHSA-mrhx-c7xc-m3w5: `zod` büyük koleksiyonda bellek | **Hayır** | Zod yalnızca tarayıcıdaki form doğrulamasında, kullanıcının kendi girdisiyle çalışır. Şemalarda koleksiyon kısıtı yok |

Düzeltmeler büyük sürüm geçişi gerektirir: `react-router` v7 ve `zod` v4. Bu H9-05 kapsamında yapılmadı. Takip §10'da.

## 5. OWASP kontrol listeleri

İki liste farklı şeyleri sınıflandırır, bu yüzden ayrı tutuldu.
- **TestKalkan'ın kendisi** (katman A) bir web uygulaması ve API'dir. İki listeye birden karşı değerlendirildi.
- **Hedef proje bulguları** (katman C) yalnızca **OWASP API Security Top 10 2023** ile eşlenir
  (`core/security_analysis.py`). Uygun kategori yoksa `null` kalır, zorla eşlenmez.

### 5.1 OWASP Top 10 2021 (web) — TestKalkan

| Kategori | Kontrol | Kanıt |
|---|---|---|
| A01 Broken Access Control | Nesne sahipliği, liste filtreleme, admin yalnızca personel | §6.1, `test_h6_02_ownership`, `test_pdq_reports` |
| A02 Cryptographic Failures | HTTPS yönlendirme, HSTS 1 yıl, `Secure` çerezler, JWT HS256 ve ortamdan gizli anahtar | §4.2, H8-05 DEP-03 |
| A03 Injection | ORM parametreli sorgular; subprocess sabit argv; hedef kod yalnızca sandbox'ta; prompt injection | §4.1, H9-04 §2 |
| A04 Insecure Design | Güvenilmeyen kod tehdit modeli, kapı (gate), en az yetki | §7, H8-05 §3.1 |
| A05 Security Misconfiguration | `check --deploy`, `DEBUG` kapalı varsayılan, CSP ve güvenlik başlıkları, CORS | §4.2, H8-05 DEP-01 |
| A06 Vulnerable Components | pip-audit, npm audit, Trivy | §4.3, H8-05 §6 |
| A07 Identification & Auth Failures | Kilit (3 hata → 15 dk), hız sınırı, JWT rotasyonu ve kara liste, sıfırlama | §6.2–§6.4 |
| A08 Software & Data Integrity | Kilit dosyasında hash'ler (`--require-hashes`), imaj etiketleri sabit, proje yapılandırma dosyaları sandbox'a kopyalanmaz | `requirements-runtime.lock.txt`, H7-02 kuralları |
| A09 Logging & Monitoring | Yapılandırılmış log, giriş/kilit olayları, gizli değer redaksiyonu | `test_h8_04_logging`, §6.6 |
| A10 SSRF | Backend kullanıcı URL'si çağırmaz. LLM uç noktası yalnızca ortamdan gelir. Sandbox ağı `none` | §7.1 |

### 5.2 OWASP API Security Top 10 2023 — TestKalkan

| Kategori | Kontrol | Kanıt |
|---|---|---|
| API1 BOLA | İki kullanıcılı nesne × yöntem matrisi, 404 | §6.1 |
| API2 Broken Authentication | JWT türü, imza, süre, bozuk başlık; kilit; sıfırlama | §6.2–§6.4 |
| API3 Broken Object Property Level Auth | Sahip alanı ve sunucu tarafından atanan alanlar salt okunur; yanıtlarda parola, belirteç veya iç yol yok | `test_h6_02_error_format_leakage`, `test_h7_02_security::test_persist_never_stores_absolute_or_traversal_paths` |
| API4 Unrestricted Resource Consumption | Hız sınırları (giriş 10/dk, yükleme 30/sa, analiz 60/sa, rapor 30/sa), arşiv sınırları, sandbox CPU/bellek/PID/süre | §6.5, §7.2 |
| API5 Broken Function Level Auth | Admin yalnızca personel; yürütme gövdesi kabul edilmez (image/komut verilemez) | H7-02 kuralları, `test_h7_02_execution` |
| API6 Sensitive Business Flows | Sıfırlama ve giriş hız sınırı, kullanıcı varlığını sızdırmayan genel yanıt | §6.4, `test_password_reset_request_unknown_email_generic_no_email` |
| API7 SSRF | §5.1 A10 | §7.1 |
| API8 Security Misconfiguration | §4.2 | §4.2 |
| API9 Improper Inventory Management | OpenAPI şeması ve Swagger anonim kullanıcıya 401; sürümsüz eski uç nokta yok | H8-05 DEP-01 |
| API10 Unsafe Consumption of APIs | LLM çıktısı güvenilmez kabul edilir: güvenlik politikası, referans doğrulaması, yalnızca VALID testler sandbox'ta | H9-04 §2 |

## 6. Uygulama güvenliği ayrıntıları (katman A)

### 6.1 Sahiplik matrisi

İki kullanıcıyla test edildi:
- **Sahip:** Proje, referans gereksinimi, tamamlanmış analiz, yürütme, bulgu, üretilen test ve JSON rapor oluşturur.
- **Saldırgan:** Bunların her birine okuma, değiştirme, silme ve tetikleme yöntemleriyle erişmeye çalışır.

| Nesne | GET | PUT | PATCH | DELETE | POST (eylem) |
|---|---|---|---|---|---|
| Proje | 404 | 404 | 404 | 404 | — |
| Referans gereksinimi | 404 | 404 | 404 | 404 | başkasının projesine oluşturma: 400 |
| Analiz (detay, AST, yürütmeler, bulgular) | 404 | — | — | — | yürütme başlatma 404; başkasının projesine analiz: 400 |
| Rapor | 404 (liste/detay/indir) | — | — | 404 | rapor üretme 404 |
| Üretilen test | 404 | — | — | — | — |

- **Neden 403 değil 404:** Nesnenin varlığı da sızdırılmaz.
- **Ek kontrol:** Her istekten sonra nesnelerin değişmediği veritabanından doğrulanır.
- **Liste ve filtreler:** Saldırganın liste ve filtre yanıtlarında sahibin kimlikleri hiç görünmez.

### 6.2 JWT

| Durum | Sonuç | Kanıt |
|---|---|---|
| Access belirteci 15 dk, refresh 7 gün; rotasyon ve kara liste | Çıkışta refresh kara listeye alınır, eski refresh reddedilir | `test_h8_06_logout_rotation`, `test_pdq_refresh_concurrency` |
| Refresh belirteci access olarak | 401 | yeni |
| Access belirteci refresh olarak | 401 | yeni |
| Başka anahtarla imza / değiştirilmiş `exp` / `alg: none` | 401 | yeni |
| 10 bozuk `Authorization` başlığı (yok, boş, yalnız şema, boşluk, fazla parça, `Token`/`Basic` şeması, ayıracısız, bozuk JWT, 5.000 karakter) | 401, iz yığını yok, belirteç yankılanmıyor | yeni |

### 6.3 Hesap kilitleme

- **Politika:** 3 başarısız deneme → 15 dakika kilit, kullanıcı adına göre (django-axes).
- **Kilit doğru parolayla aşılamaz:** Kilit sırasında doğru parola reddedilir. Kalan süre değişmez.
- **Kilit süresi ve kapsam:** Süre dolunca giriş açılır. Kilit kullanıcıya özeldir; başka kullanıcıyı etkilemez.
  Kanıt: `test_auth_lockout`, `test_h5_03_lockout_info`.
- **Alternatif yol:** Django admin giriş formu da aynı kilidi uygular. API'de kilitlenen hesap `/admin/login/`
  üzerinden de oturum açamaz (yeni test).
- **Belirteç yenileme:** Parola gerektirmez. Kilit yalnızca yeni oturum açılmasını engeller; var olan oturumu
  sonlandırmaz. Bu, Django-axes'in tasarımıdır ve bilinçli olarak kabul edildi.

### 6.4 Şifre sıfırlama (SMTP)

- Bilinmeyen e-posta için genel yanıt verilir ve e-posta gönderilmez. Kullanıcı varlığı sızmaz.
- Bağlantı bir kez kullanılabilir. Süresi dolmuş, geçersiz veya yeniden kullanılan belirteç 400 alır. Sıfırlamadan
  sonra eski parola çalışmaz. Kanıt: `test_auth_api`, 8 test.
- **Yeni:**
  - İstek ve onay uç noktaları giriş hız sınırını paylaşır; 11. istek 429 alır.
  - Belirteç ve parolalar log kayıtlarına düşmez.
- Testlerde e-posta Django'nun `locmem` arka ucuna gider. Gerçek bir kullanıcıya e-posta gönderilmedi.

### 6.5 Arşiv yükleme

`test_project_api` (56 test) şu olumsuz girdileri kapsar:
- yol aşımı (`../`, mutlak yol);
- sembolik bağ;
- sıkıştırma bombası (oran ve toplam açılmış boyut sınırı);
- dosya sayısı sınırı;
- 413 boyut aşımı;
- ZIP olmayan veya bozuk arşiv;
- yükleme hız sınırı.

Ayrıca yüklenen hiçbir dosyanın ana süreçte import edilmediği veya çalıştırılmadığı da doğrulanır.

Bombalar küçük sentetik arşivlerdir. Sınır, açma sırasında sayılan baytlarla erken kesilir; gerçek disk veya bellek
tüketilmez.

### 6.6 Hassas veri sızıntısı

| Kanal | Kanıt |
|---|---|
| API yanıtları | `test_h6_02_error_format_leakage` (19): iz yığını, SQL, dosya yolu, ayar değeri yok. Bozuk JWT başlığı yankılanmıyor (yeni) |
| Loglar | `test_h8_04_logging`: giriş/kilit olaylarında kimlik bilgisi yok. Sıfırlama belirteci ve parolalar loglara düşmüyor (yeni). H7-02 kanıt redaksiyonu (`test_secret_like_text_in_evidence_is_redacted`) |
| Kullanıcılar arası | `test_h6_06_end_to_end::test_secrets_in_second_project_never_leak`: kanarya gizli değerleri başka projenin rapor, bulgu ve testlerinde görünmez |
| Sandbox | Backend ortamı, `SECRET_KEY`, DB, SMTP ve LLM anahtarları sandbox'a aktarılmaz (izinli liste). H8-05 SBX-02 canlı doğrulama |
| Frontend | Refresh belirteci `sessionStorage`'da tutulur, access belirteci yalnızca bellekte. Sıkı CSP (`script-src 'self'`) XSS ile çalınma riskini azaltır ama ortadan kaldırmaz (§10 R11) |

## 7. Güvenilmeyen kodun yürütülmesi (katman B)

### 7.1 İzolasyon: belge ve çalışan yapılandırma karşılaştırması

Ürün varsayılanları `backend/core/sandbox/config.py` ve `docker-compose.yml` içinde tanımlıdır. CI'daki gerçek
Docker testi **bilerek daha düşük** sınırlar kullanır. Bunlar ürün değeri değildir.

| Ayar | Ürün (config + compose) | Üst sınır (HARD_CAPS) | CI gerçek Docker testi | Gözlenen (`isolation.json`) |
|---|---|---|---|---|
| CPU | 1.0 | 2 | 1 | 1 CPU |
| Bellek (swap eşit) | 768 MB | 2048 MB | 256 MiB | 256 MiB |
| PID | 256 | 512 | 64 | 64 |
| Toplam süre | 300 s | 1800 s | test başına ayarlanır | `total_timeout.json`: 10,1 s'de 137 |
| Test başına süre | 30 s | — | test başına ayarlanır | `TIMEOUT` sonucu |
| Çıktı | 2 MiB | — | — | — |
| Kullanıcı | 10001:10001 | — | aynı | 10001:10001 |
| Ağ | `none` | — | aynı | `none` |
| Kök dosya sistemi | salt okunur | — | aynı | salt okunur |
| Çalışma alanı | salt okunur bind | — | aynı | ro bind |
| Yazılabilir alan | `/tmp`, `/sandbox/home` tmpfs `noexec` | — | aynı | tmpfs |
| Yetkiler | `cap_drop ALL`, `no-new-privileges`, ayrıcalıksız | — | aynı | aynı |
| PID/IPC ad alanı | özel | — | aynı | özel |
| Docker socket | bağlanmaz | — | aynı | yok |
| Sonrası | container silinir | — | aynı | silindi |

- **Gözlem kaynağı:** H9-03 birleşmesinden sonraki `main` CI koşusu 51383096567, `integration-evidence` artefaktı.
  Aynı yapılandırma PR #134 CI'ında (51389317438) da gerçek Docker işini geçti.
- **Ürün sınırları:** 768 MB / 256 PID / 1 CPU, H8-05 SBX-04'te canlı compose ile doğrulandı.

### 7.2 Kaynak sınırları ve zaman aşımı (CI gerçek Docker)

| Senaryo | Beklenen | Gözlenen |
|---|---|---|
| 12 izolasyon sondası (ağ, dosya yazma, setuid, yetki, ortam, socket …) | Hepsi engelli | 12/12 PASS; ihlal listesi boş |
| Bellek aşımı | Çekirdek öldürür | çıkış 137, `oom_killed=true` |
| Toplam süre aşımı | Host zamanlayıcı öldürür | çıkış 137, 10,1 s |
| Test başına süre | `TIMEOUT` | `TIMEOUT` |
| Süreç seli | PID sınırında durur | `test_pid_limit_blocks_process_flood` PASS |
| Sonuç türleri | PASS/FAIL/ERROR (setup/call/teardown) | doğru ayrıştı |

### 7.3 Yetkisiz kaynak erişimi ve temizlik

- **Docker API erişimi:** Worker Docker API'ye doğrudan erişmez; `sandbox-gate` politika kapısından geçer.
  - Kapı yalnızca izinli `create` gövdesini kabul eder.
  - Socket'i yalnızca okuma ve izinli bind kaynağıyla sınırlı `socket-proxy` görür.
  - H8-05 GATE-01'de politika dışı 15 istek reddedildi: ayrıcalık, host ağı, socket bind'ı, ek yetki vb.
  - `test_h8_05_sandbox_gate` (24) bu kuralları korur.
- **Temizlik:** Container her durumda `inspect` ve `rm -f` ile silinir. Çalışma alanı `finally` bloğunda kaldırılır.
  `cleanup.json`'da kalan sandbox container'ı 0. Başarısız yürütme sonrası temizlik H8-05 SBX-07'de doğrulandı.
- **Toplu silme yok:** `sandbox_cleanup` komutu yalnızca kendi adlarına (`testkalkan-run-<id>-*`, `tk-run-*`)
  dokunur. Genel `docker prune` kullanılmaz. Bu doğrulamada da kullanılmadı.

### 7.4 Güvenilmeyen kod ana süreçlerde çalışmıyor

- **Statik analiz:** Hedef projeyi import etmez. AST ayrıştırma çalıştırmaz. Bandit ayrı süreçte, hedefin
  yapılandırması yok sayılarak çalışır (`test_bandit_never_imports_or_executes_target_code`).
- **Yükleme ve analiz:** Hiçbir proje dosyası import edilmez (`test_project_api`).
- **`check --deploy`:** Hedef proje için yalnızca sandbox'ta çalışır (`check_deploy_sample_app.json`).
- **Canlı kanıt:** H8-05 HOST-01'de zararlı `settings.py` import'u yalnızca sandbox'ta çalıştı. Backend ve worker
  süreçleri etkilenmedi.

### 7.5 #114: protokol güveni (artık risk)

- **Sorun:** Test sonuçları container'daki pytest eklentisinin `@@TK1 <nonce>` olaylarıyla iletilir. Nonce stdin ile
  verilir; ortamda ve `/proc` altında yoktur. Ancak hedef kod aynı Python sürecinde çalıştığı için nonce'u süreç
  belleğinden okuyabilir. Kötü niyetli bir proje kendi başarısız testini **PASS** gösterebilir.
- **Mevcut önlemler, sorunu tamamen çözmez:**
  - Çakışan veya sırası bozuk olaylar `conflicted` / `tamper_suspected` olarak işaretlenir.
  - Çıkış kodu ile olay sonuçlarının tutarlılığı denetlenir.
  - Sahte stdout satırları sonucu değiştiremez (`test_forged_stdout_event_cannot_change_results`).
  - Davranışsal güvenlik bulgusu yalnızca gözlenen yetkisiz erişimden üretilir (d02).
  - Nonce kendi başına bu sorunu çözmez.
- **Etki:** Yalnızca bütünlük, yani kötü niyetli projenin kendi raporunu güzelleştirmesi. Kullanıcı yalnızca kendi
  yüklediği projenin sonucunu yanlış görür. Başka kullanıcıya, sırlara veya host'a erişim **sağlamaz**.
- **Karar:** #114 orta önemdedir ve **teslim engeli değildir**. Kalıcı çözüm, sonuçları süreç dışı bir gözlemciyle
  (ayrı süreçte JUnit/sonuç toplama) almaktır. Bu bir mimari değişikliktir; H9-05'te başlatılmadı, Hafta 10'a
  devredildi. Rapor ve arayüzde sonuçların hedef kodun etkileyebileceği bir kanaldan geldiği belirtilmelidir.

### 7.6 Yapay zekâ katmanı (H9-04 kanıtı)

H9-04 (#67, PR #134) yapay zekâ katmanını test etti:
- **Prompt injection:** Hedef kaynaktaki talimatlar prompt'a ulaşmaz (5 prompt sürümü).
- **Güvenli olmayan çıktılar:** Model çıktısındaki 8 tür güvensiz test güvenlik politikasıyla `INVALID` olur ve
  onarılmaz.
- **Talimata uyan çıktılar:** Doğrulanmış sayılmaz; yalnızca VALID testler sandbox'ta çalışır.

Ayrıntı: [`docs/testing/h9-04/README.md`](../h9-04/README.md) §2–§3. Gerçek modelle prompt injection ölçümü
yapılmadı; bu, H9-04 §7'deki sınırlılıktır.

## 8. Hedef projelerde zafiyet tespiti (katman C)

### 8.1 Kontrollü senaryolar

| Senaryo | Kaynak | Sonuç |
|---|---|---|
| Örnek uygulama ayarları, checklist ve `check --deploy` | `test_h7_02_security::test_checklist_from_sample_app_settings`, `test_static_scan_on_real_sample_app_run`, CI `check_deploy_sample_app.json` | DEBUG, ALLOW_ANY, gizli anahtar, çerez bulguları beklenen kural ve sınıflarla |
| Bandit hedef taraması | `test_bandit_*` (5 test) | Güvenilir yapılandırma, hedefin `.bandit` dosyası yok sayılır, araç hatası "temiz" raporlanmaz, zaman aşımı raporlanır |
| Davranışsal (BOLA/BFLA/kimliksiz erişim) | `test_h7_05_regressions` (d02), H7-03 sürpriz değerlendirme | VERIFIED yalnızca gerçek yürütmede beklenen 401/403/404 yerine 2xx gözlenince üretilir |
| Bulgu birleştirme | `test_persist_deduplicates_and_merges_evidence_across_sources`, `test_bandit_hardcoded_secret_on_same_line_merges_with_checklist_finding`, `test_check_deploy_weak_key_does_not_verify_hardcoded_key_finding` | Aynı sorun tek bulgu. Checklist kanıtı yanlışlıkla VERIFIED'a yükselmez |
| Gerçek dünya projesi | PyGoat `2aa4cc14`, yalnızca **dev** bölümü (`experiments/pygoat_eval`) | Koşu 49752389995 ve 49767461227 (`docs/audit/week-01-07/final-rapor.md` §E): kural tabanlı 23/23 PASS; yanlış güvenlik bulgusu üretilmedi. **Nihai bölüm açılmadı** |

### 8.2 Sınıflandırma

`core/security_analysis.py`:

| Sınıf | Koşul |
|---|---|
| **VERIFIED** | Davranışsal kanıt (gerçek yürütmede yetkisiz erişim gözlendi) veya sandbox'ta çalışan `check --deploy` sonucu |
| **POSSIBLE** | Somut statik kanıt (literal değer, Bandit yüksek/orta güven) ama çalışma ortamında doğrulanmadı |
| **UNCERTAIN** | Çalışma zamanına bağlı veya düşük güvenli statik sinyal (ör. ortam değişkenine bağlı DEBUG) |

Bir statik bulgu, davranışsal kanıtla birleşince VERIFIED olur. Statik açıklama VERIFIED kayıtta kalmaz; önceki
kanıt `details.evidence` içinde korunur.

### 8.3 OWASP eşlemesi ve öneriler

- **Eşleme:** Yalnızca API Top 10 2023 kullanılır. Örnekler:
  - BOLA → API1;
  - kimliksiz erişim → API2;
  - işlev düzeyi yetki → API5;
  - yapılandırma ve gizli değer → API8;
  - zaman aşımsız istek → API4;
  - `urlopen` → API7.
- **Eşleşme yoksa:** `null` kalır (`test_owasp_mapping_is_2023_only_and_null_without_match`).
- **Öneriler:** Kurala özgü ve uygulanabilir metinlerdir (ör. "get_queryset'i request.user'a göre filtreleyin").
  "Güvenliği artırın" gibi genel metin yoktur. Eşlenen her kuralın bir önerisi vardır
  (`test_recommendation_catalogue_covers_every_mapped_rule`).
- **G-17 (bu PR):** Önceden katalog yalnızca 15 Bandit kuralını ve 8 `check --deploy` kimliğini kapsıyordu.
  Diğerleri genel metin alıyordu: "Bandit kuralının açıklamasındaki riskli kullanımı gözden geçirin" veya
  "dağıtım denetimi uyarısını giderin". Şimdi:
  - Bandit 1.8.6'nın 75 kuralının hepsi kurala özgü öneri alır. Örnekler:
    - B113: `timeout` verin;
    - B324: SHA-256 veya `usedforsecurity=False` kullanın;
    - B202: `filter='data'` kullanın;
    - B701: `autoescape=True` verin.
  - Django'nun bütün `security.*` denetimleri ayara özgü öneri alır. Örnekler:
    - W004: HSTS süresi;
    - W020: gerçek `ALLOWED_HOSTS` değerleri;
    - W022: `Referrer-Policy`.
  - Genel metin yalnızca araçların ileride ekleyeceği bilinmeyen kimlikler için yedektir.
  - Değişiklik `core/security_analysis.py` içinde yalnızca öneri kataloğunu kapsar. Sınıflandırma, önem ve OWASP
    eşlemesi değişmedi.

## 9. Hata kaydı

| # | Bulgu | Önem | Durum | Regresyon |
|---|---|---|---|---|
| H905-1 | Ürün kodu Bandit: 0 HIGH. Orta bulgular kabul veya yanlış pozitif (§4.1) | Bilgi | Değişiklik gerekmedi | Ham çıktı arşivlendi |
| H905-2 | `pillow` CVE-2026-137940, düzeltme yok, erişilemez (§4.3) | Düşük | Kabul, izleniyor | — |
| H905-3 | `react-router` v6 / `zod` v3 npm bulguları (§4.4) | Orta (erişilemez) | Kabul; büyük sürüm geçişi Hafta 10 | `returnPath.test.ts` |
| H905-4 | npm geliştirme bağımlılıkları CRITICAL/HIGH (`vitest`, `tinypool`, `jsdom`) | Düşük (üretime gitmez) | Hafta 10 | — |
| H905-5 | Sahiplik, JWT, kilit, sıfırlama ve `check --deploy` için eksik regresyon kanıtı | Kanıt boşluğu | Giderildi | `test_h9_05_security_gaps.py` |
| G-17 | Hedef proje bulgularında katalog dışı Bandit ve `check --deploy` kimliklerine genel öneri veriliyordu (H7-04 eksiklik listesinde #68'e atanmış) | Düşük | Giderildi | `test_every_bandit_rule_*`, `test_every_django_security_check_*` |
| G-11 | BOLA/BFLA ayrımı: sahip olmayan kullanıcı her zaman BOLA sayılıyor (ör. yalnızca yönetici kuralında) | Düşük | **Açık.** Değişiklik bilimsel etiketleme protokolünü ve önceki F1 değerlerini etkiler. Denetim raporu (§N.3) bunu ekip kararına bağladı; H9-05'te tek taraflı değiştirilmedi | Hafta 10, ekip kararı |
| H904-D | Canlı yürütmede test süresinin olay işleme gecikmesiyle kısa ölçülmesi (H9-04'te bulundu ve giderildi, `ba7b289`) | Orta (ölçüm doğruluğu) | Giderildi | `test_h9_04_event_arrival_time.py` |

Bu çalışmada yeni bir ürün güvenlik açığı bulunmadı. Ürün kodundaki tek değişiklik G-17 öneri kataloğudur.

## 10. Artık riskler ve teslim engeli değerlendirmesi

**Teslim engeli: yok.** Çözülemeyen kritik bir güvenlik sorunu tespit edilmedi. Aşağıdaki riskler gerekçeleriyle
kabul edildi. H8-05'in #68'e devrettiği R1, R2 ve R5 yeniden değerlendirildi.

| # | Risk | Önem | Karar ve gerekçe | Takip |
|---|---|---|---|---|
| #114 | Hedef kod sonuç protokolünü taklit edebilir (§7.5) | Orta | Yalnızca kendi raporunun bütünlüğü. Escape veya sır erişimi yok. Mimari değişiklik gerekir | Hafta 10 (süreç dışı gözlemci) |
| R1 | Ollama 0.9.0 eski | Orta | Sürüm değişikliği H7/H8/H9 deney çıktılarının tekrarlanabilirliğini ve üretim varsayılan modelini etkiler; ekip onayı gerekir. Önlemler sürüyor: ayrı `llm` ağı, host portu yok, yetki yok | Hafta 10, ekip kararı |
| R2 | Sandbox imajı `h7-02` CRITICAL paket bulguları | Orta | Tehdit modelinde sandbox içinde kod yürütmek zaten saldırgana verilmiştir. Asıl sınır çekirdek ve container izolasyonudur (ağ yok, uid 10001, yetki yok, seccomp). Yeniden derleme deney tekrarlanabilirliğini değiştirir ve Docker gerektirir | Hafta 10, yeniden derleme ve deney doğrulaması |
| R5 | `react-router` v6, `zod` v3 | Düşük | Erişilemez (§4.4) | Hafta 10, büyük sürüm geçişi |
| R9 | `pillow` CVE (düzeltme yok) | Düşük | Erişilemez | Düzeltme yayımlanınca |
| R10 | Docker çekirdeği paylaşır | Orta | Üretimde güvenilmeyen projeler ayrı host/VM'de, gVisor veya Kata ile çalıştırılmalı (H7-02) | Dağıtım rehberi |
| R11 | Refresh belirteci `sessionStorage`'da | Düşük | Sıkı CSP ile XSS yüzeyi küçük. `HttpOnly` çerez geçişi mimari değişikliktir | Hafta 10 |

## 11. Sınırlılıklar

- **Docker doğrulaması:** Yerel ortamda Docker yoktur. Sandbox kanıtı CI'daki gerçek Docker işinden ve H8-05 canlı
  compose doğrulamasından gelir. Mock sonuçlar izolasyon kanıtı olarak sayılmadı.
- **Trivy:** Bu hafta yeniden çalıştırılmadı (imaj değişmedi; H8-05 §6 geçerli).
- **Bağımlılık taramaları:** Tarama anındaki zafiyet veritabanını yansıtır; sıfır bulgu "güvenli" anlamına gelmez.
- **Kapsam dışı:** Sızma testi, fuzzing ve üçüncü taraf denetimi yapılmadı.
- **PyGoat:** Yalnızca dev bölümü kullanıldı. Nihai bölüm bağımsız değerlendirme için ayrıldı ve açılmadı.
- **Gerçek model:** Gerçek modelle prompt injection ölçülmedi (H9-04 §7).
- **E-posta:** Testlerde `locmem` arka ucu kullanıldı. Gerçek SMTP teslimi H8-05'te yerel Mailpit ile doğrulandı.

## 12. Yeniden çalıştırma

```bash
# Yeni testler (PostgreSQL gerekir)
cd backend && python -m pytest core/tests/test_h9_05_security_gaps.py -q

# Bandit, ürün kodu (repo kökünden)
python -m bandit -r backend/config backend/core backend/docker agent \
  -x backend/core/tests,backend/core/migrations -f json -o bandit-urun.json

# Bağımlılıklar
pip-audit -r backend/requirements-runtime.lock.txt --no-deps --disable-pip -f json
(cd frontend && npm audit --omit=dev --json)

# check --deploy: profiller test dosyasında; elle çalıştırmak için
DJANGO_SECRET_KEY=<sentetik> CACHE_URL=redis://redis:6379/1 python backend/manage.py check --deploy
```

## 13. Bağlantılar

- Issue: #68
- İlgili raporlar:
  - H8-05 [`docs/deployment/h8-05/README.md`](../../deployment/h8-05/README.md);
  - H7-02 [`docs/integration/h7-02/guvenlik-kurallari.md`](../../integration/h7-02/guvenlik-kurallari.md);
  - H9-04 [`docs/testing/h9-04/README.md`](../h9-04/README.md).
- Artık risk: #114.
