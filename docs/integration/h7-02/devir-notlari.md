# H7-02 Devir Notları

## 1. Gerçek Docker doğrulaması: nasıl yapıldı?

İlk teslimde geliştirme ortamında Docker daemon yoktu, bu yüzden gerçek sandbox kanıtı ENGELLİ kalmıştı. Ekibin
Windows bilgisayarında da Docker Desktop, WSL2 ve firmware sanallaştırması bulunmuyor. Yerel kurulum yapılmadı.
Gerçek doğrulama **GitHub tarafından barındırılan Ubuntu 24.04 runner'larında** yapıldı:
[.github/workflows/mvp-integration.yml](../../../.github/workflows/mvp-integration.yml).

- Runner ortamı: Docker 28 (cgroup v2, varsayılan seccomp ve AppArmor), PostgreSQL 16 servis container'ı, Redis, Celery (solo) ve Playwright Chromium.
- Zorunlu gerçek Docker testlerinde `TK_REQUIRE_REAL_DOCKER=1` verilir: Docker veya image yoksa testler SKIP değil **FAIL** olur. Ayrıca junit'te 0 skip ve en az 6 test şartı aranır.
- Bu yollara başvurulmadı: privileged container, Docker socket'ini sandbox'a bağlamak, `pull_request_target`, depo sırları, kalıcı self-hosted runner.

Yerelde (Docker bulunan bir makinede) aynı doğrulama:

```bash
docker build -t testkalkan-sandbox:h7-02 -f sandbox/Dockerfile sandbox
cd backend && TK_REAL_DOCKER=1 TK_REQUIRE_REAL_DOCKER=1 python -m pytest core/tests/test_h7_02_real_docker.py -v
cd .. && bash e2e/h7-02/run_sandbox.sh      # gerçek Docker + Celery + Chromium E2E
```

## 2. Bu turda gerçek altyapıda bulunan ve düzeltilen kusurlar

| # | Kusur | Nasıl bulundu | Düzeltme |
|---|---|---|---|
| 1 | cgroup v2'de Docker, çekirdek OOM ile öldürülen container için `OOMKilled=false` döndürebiliyor; runner OOM'u kaçırıyordu | Gerçek bellek probu (ilk CI koşusu) | Host öldürmediyse 137 çıkışı kaynak sınırı sonlandırması sayılır (`_resource_kill`) |
| 2 | Nonce aynı süreçte okunabildiği için test kodu kendi sonucunu sahteleyebiliyordu; ilk sahte sonuç kabul ediliyordu | Gerçek Docker kurcalama probu | Çelişkili olaylar → sonuç güvenilmez (ERROR/PROTOCOL); `integrity` özeti; çıkış kodu tutarlılığı; şüpheli akışta davranışsal bulgu POSSIBLE'a düşer |
| 3 | `check --deploy` W001/W002/W003, checklist MIDDLEWARE_MISSING ile mükerrer kayıt oluşturuyordu | Gerçek E2E ekran görüntüsü | Ortak tekilleştirme anahtarı |
| 4 | VERIFIED'a yükselen birleşik bulguda statik "doğrulanmış açık değildir" açıklaması kalıyordu | Gerçek E2E ekran görüntüsü | Yükseltmede açıklama, kanıt ve güven değeri güçlü kaynaktan alınır |
| 5 | `security.W009` (zayıf anahtar), "sabit kodlanmış SECRET_KEY" bulgusunu yanlışlıkla VERIFIED yapıyordu | Kod incelemesi | W009 ayrı bulgu (`SECRET_KEY_WEAK`) |
| 6 | Bandit B105 ve checklist SECRET_KEY aynı satırda ayrı bulgulardı (önceki devir §3.1) | Önceki devir | Aynı dosya ve satırda birleştirme |
| 7 | Hedef projedeki bozuk fixture'dan doğan setup hatası `TEST_CODE` olarak atfediliyordu | Gerçek E2E (demo projesi) | Hata iletisi hedef proje dosyasını gösteriyorsa `TARGET_APP` |
| 8 | sample_app'in gerçek BOLA FAIL'leri (SC-FLW-001/002; rol `user`, sahip olmayan) `AUTHZ_FUNCTION_ACCESS`/API5:2023 olarak eşleniyordu; bağımsız referans BOLA/API1:2023 der | Gerçek E2E (sample_app) | Üretilen testin docstring'indeki fixture ilişkisi (`sahip_olmayan`) BOLA'ya eşlenir |

## 3. Bilinen sınırlılıklar ve H7-05'e devredilenler

1. **Demo projesi (`docs/demo/h5-06/demo-verileri/ornek-proje`) fixture kusuru.** `magaza/fixtures/makaleler.json`
   kaydında, `Article.created_at` (`auto_now_add`, NOT NULL) alanı yok. Bu yüzden `loaddata` başarısız olur ve
   demo üzerinde üretilen 15 testin tamamı gerçek sandbox'ta **ERROR / FIXTURE / TARGET_APP** sonuçlanır. Sistem
   bunu doğru raporlar: sahte PASS/FAIL üretilmez. Hedef proje kuralı gereği değiştirilmedi. Gerçek PASS/FAIL
   kanıtı orijinal `sample_app` ve `kutuphane_api` fixture'larıyla üretildi. Demo verisinin düzeltilmesi (fixture'a
   `created_at` eklemek) demo sahibinin kararıdır.
2. **Sonuç protokolünün güven sınırı** (bkz. [guvenlik-kurallari.md](guvenlik-kurallari.md) "Güven sınırı"). Güvenilmeyen hedef kodun bildirdiği
   PASS sonuçları kurcalamaya karşı tam korumalı değildir. Güçlü çözüm, olayları test sürecinin dışından toplayan
   bir gözlemcidir (ayrı süreç veya container). Bu bir mimari değişikliktir.
3. **JWT refresh-token yarışı (H7-01 devrinden, değişmedi).** Rotation + blacklist açıkken, hızlı ardışık tam sayfa
   yüklemelerinde eski refresh token ikinci kez gönderilir ve oturum düşer. Öneri: backend'de kısa bir yeniden
   kullanım toleransı (grace period) veya frontend'de tek uçuşlu (single-flight) refresh kilidi. Kanıt:
   `docs/integration/h7-01/devir-notlari.md` §3.1. E2E'ler yüklemenin bitmesini bekleyerek bu yarıştan kaçınır.
4. **Projeye özgü bağımlılıklar.** Sandbox image'ı yalnızca sabit Django 5.2.19 / DRF 3.18.3 / pytest 9.2.0 /
   pytest-django 4.14.0 içerir ve ağ kapalıdır. Ek paket isteyen projeler collection hatası verir ve bu açıkça
   raporlanır. Güvenli bağımlılık hazırlığı (çevrimdışı wheel önbelleği, allowlist) sonraki iştir. Evrensel Django
   uyumluluğu iddia edilmez.
5. **Docker izolasyonu mutlak değildir.** Çekirdek paylaşılır. Üretimde güvenilmeyen projeler ayrı bir host/VM
   üzerinde ve gVisor/Kata ile çalıştırılmalıdır. Docker'a erişen worker root eşdeğeri yetki taşır.
6. **Canlı ilerleme penceresi kısa.** Kontrollü fixture'larda yürütme 1–3 sn sürer. API anlık görüntüleri
   (200 ms) ara durumları ve gerçek ETA'yı yakalar. Arayüzün kendi yoklama aralığında ETA kartının görünmesi ise
   zamanlamaya bağlıdır. Arayüz ETA gösterimi bileşen testleriyle, canlı ekran ise E2E'de gözlendiği koşularda
   kanıtlanır (`ui_live_seen`).
7. **Arayüzde iki sorgu arasında kısa zaman kayması.** Ekran 03'te ilerleme çubuğu (analiz detayı) %93,33 iken
   sonuç listesi (yürütme satırları) 15/15 gösteriyor. İki sorgu farklı anlarda yenilendiği için bir yoklama
   aralığı boyunca tutarsız görünebilir; bir sonraki yoklamada düzelir. Öneri: listeyi `run.updated_at`
   değişiminde birlikte geçersiz kılmak veya sayımları tek uçtan almak (H7-05).
8. **`percent` işlem ilerlemesidir.** Uç durumdaki satırları sayar; teknik hatada açık satırlar NOT_RUN olduğundan
   yüzde 100'e ulaşabilir. Gerçekte yürütülen test sayısı `counts` (PASS/FAIL/ERROR/TIMEOUT/SKIPPED) ve `outcome`
   ile ayrıca görünür. Bu, H5'ten beri kullanılan ortak frontend tanımıyla (`computeProgress`) aynıdır.
9. **Migration uygulanmamış DB'de 500** (önceki devirden): dağıtımda `migrate` zorunlu tutulmalıdır. CI bunu
   `migrate --check` ile doğrular.
10. **TIMEOUT ve SKIPPED'in gerçek kalıcılığı.** İki kategori gerçek container'da doğru sınıflandırıldı
    (`real-docker/result_categories.json`). PostgreSQL'e `TestExecution` satırı olarak yazılmaları ise yalnızca kontrollü
    testlerle doğrulandı. PASS, FAIL ve ERROR ise gerçek akışta da yazıldı. H7-05'te, bu iki kategoriyi üreten
    kontrollü üretilmiş testlerle `execute_run` üzerinden gerçek kalıcılık kanıtı eklenmeli.
11. **Rapor (PDF/JSON):** yapılandırılmış veri hazır. Rapor üretimi H7-03 ve sonrasının kapsamıdır.

## 4. Operasyon

- Yetim kaynaklar: `python manage.py sandbox_cleanup` listeler, `--delete` siler. Yalnızca `testkalkan-run-<id>-*` container'larına ve `tk-run-*` dizinlerine dokunur; canlı çalışmalara dokunmaz. CI her koşu sonunda etiketli container kalmadığını doğrular.
- Bayat EXECUTING çalışmaları, `execute/` çağrısında `_expire_stale` ile FAILED (EXECUTION_INTERRUPTED) olarak kapatılır.
- Ayarlar:
  - `SANDBOX_ENABLED` (varsayılan false), `SANDBOX_AUTO_EXECUTE`, `SANDBOX_IMAGE`, `SANDBOX_WORK_ROOT`;
  - limit değişkenleri: yalnızca `HARD_CAPS` altına;
  - `SECURITY_STATIC_SCAN`.
