# PyGoat çalışma zamanı değerlendirmesi (geliştirme modülleri)

**Hedef:** `adeyosemanputra/pygoat` @ `2aa4cc14f251e4a780e94e200aed6b36a5b15c21` (MIT). Kaynak depoya kopyalanmaz;
CI'da bu commit'ten klonlanır ve commit doğrulanır (`audit-llm-diagnostic.yml`, `extras=pygoat`).

## Kurulum (hedef kod değiştirilmez)

- **Türetilmiş sandbox image'ı** (`Dockerfile`): PyGoat'ın kendi Dockerfile'ındaki Python 3.11 tabanı + PyGoat'ın
  kendi sabit `requirements.txt` sürümleri (yalnızca geliştirme/sunum araçları `black`, `pre_commit`, `gunicorn`
  çıkarılır: `make_requirements.sh`) + test araçları (`test-requirements.txt`). Kurulu paketlerin tam listesi her
  koşuda `pygoat-image-freeze.txt` olarak kaydedilir. Ağ yalnızca derlemede; çalışma anı kısıtları ürünle aynıdır
  (`--network none`, salt okunur kök, cap-drop ALL, no-new-privileges, CPU/RAM/PID sınırı).
- **Kullanıcı fixture'ı** (`fixtures/tk_kullanicilar.json`, yalnızca veri): bir personel, bir üye. Arşive
  `introduction/fixtures/` altına eklenir; SHA-256 özeti koşu kaydına (`extra_files`) yazılır. PyGoat'ta fixture yok;
  bu olmadan kimlikli vakalar `MISSING_FIXTURE_USER` ile atlanır.
- PyGoat dışarı açılmaz: testler ağsız sandbox container'ında Django test istemcisiyle çalışır; sunucu başlatılmaz.

## Geliştirme / nihai ayrımı

`split.json`: ilk çalışma zamanı koşusundan **önce** yazıldı. Geliştirme referansları yalnızca `challenge`
uçlarını ve OWASP 2017 lab sayfalarının bir kısmını kullanır; `scoring`, OWASP 2021 sayfaları, `auth/verify`,
`500error`, allauth/admin URL'leri nihai kümeye ayrılmıştır ve geliştirmede senaryo yazılmaz.

## Referanslar (`references/pygoat_dev.json`)

24 erişim kuralı, 37 rol düzeyinde beklenti. Beklentiler hedef gözlemlenmeden, PyGoat'ın kaynakta **beyan ettiği**
erişim politikasından yazıldı (ör. "Authentication required" → 401, "Only staff users can manage custom labs" →
403, `login_required`/`redirect("login")` → 302, yöntem denetimi → 405, olmayan kayıt → 404, eksik/geçersiz alan →
400). Bu sürümde PyGoat'ın kasıtlı açıklı laboratuvarları ayrı Docker container'larında (`dockerized_labs`,
`challenge/labs`) çalışır; sandbox içinde Docker başlatılamayacağı için **kapsam dışıdır**. Bu nedenle geliştirme
referansları ağırlıkla güvenli davranış (negatif) senaryolarıdır: sonuçlar yanlış pozitif ve yürütülebilirlik
ölçümü sağlar, açık bulma duyarlılığı için kanıt değildir.

## Kuru koşu (yalnızca AST, hedef import edilmez)

`python experiments/pygoat_eval/plan_dryrun.py <pygoat_kökü>` → 38 uç / 41 işlem; 37 vakadan 35'i planlanır, 2'si
`MISSING_SCENARIO_DATA` (modeli statik çözümlenemeyen uçta `kullanici` rolü için sahiplik tahmin edilmez).
