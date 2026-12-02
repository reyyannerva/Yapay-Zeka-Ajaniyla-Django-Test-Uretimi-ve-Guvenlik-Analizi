# H5-03 / #41 gerçek uçtan uca testleri

Gerçek Chromium + Vite frontend + Django/DRF + PostgreSQL + Redis + Celery worker + yerel SMTP yakalayıcı ile
çalışır. API ve analiz akışı taklit edilmez. Senaryolar:

- Ana akış (Issue #41, 25 adım): giriş, yükleme, CRUD, analiz, referans JSON, çıkış, ikinci kullanıcı
  izolasyonu, silme.
- Access süresi dolumu ve refresh.
- Sunucuda iptal edilen refresh.
- Hesap kilidi.
- Şifre sıfırlama (SMTP).
- Bağlantı kesintisi ve yeniden başlatma sonrası kalıcılık.
- 5 genişlikte taşma kontrolü.

```bash
pip install aiosmtpd            # yalnızca test yakalayıcısı için
bash e2e/h5-03/run.sh           # backend/.env PostgreSQL bağlantısı ve redis-server gerekir
```

| Dosya | Görev |
| --- | --- |
| `run.sh` | Geçici Redis'i (varsayılan port 6390, `E2E_REDIS_PORT`), fixture'ları, kullanıcıları, SMTP yakalayıcıyı ve Vite'i başlatır; `run_e2e.cjs`'i çalıştırır. Süreçler kendi gruplarında başlar ve sonda tamamen durdurulur. |
| `run_e2e.cjs` | Senaryolar. Backend'i ve gerçek Celery worker'ı kendisi başlatıp durdurur. Worker, analiz kuyrukta beklerken (409 silme engeli sınandıktan sonra) başlatılır. Ekran görüntülerini `docs/mockup/h5-03/`, sonuçları `docs/integration/h5-03/` altına yazar. |
| `create_test_users.py` | `e2e_kullanici_a/b/c` hesaplarını rastgele parolayla oluşturur; parolalar yalnızca geçici dosyada (0600) tutulur. |
| `db_probe.py` | PostgreSQL'i ORM ile sorgular ve broker erişimini denetler. Yalnızca `e2e_` kullanıcıları için kilit süresinin dolmasını ve refresh iptalini simüle eder. Analiz sonlanması simüle edilmez. |
| `smtp_catcher.py` | 127.0.0.1:1025 SMTP sunucusu; e-postaları `.eml` olarak yazar, dışarı iletmez. |
| `make_fixtures.py` | Geçerli/bozuk ZIP ve geçerli/geçersiz referans JSON örnekleri. |

Yalnızca test süreci için kullanılan ayarlar (üretim varsayılanları değişmez):

- `JWT_ACCESS_MINUTES=1`: token yenileme gerçek süre dolumuyla test edilir.
- `LOGIN_THROTTLE_RATE=200/min`: tek IP'den çok sayıda test girişi yapılabilir. Kilit politikası
  değişmez (3 deneme / 15 dk).
- SMTP: e-postalar `127.0.0.1:1025`'teki yerel yakalayıcıya gider.
- Broker: geçici Redis. LLM anahtarları boş: HYBRID analiz kural tabanlı fallback ile üretilir (dış/ücretli
  çağrı yok); fallback'in kayda işlendiği doğrulanır.

Betik, oluşturduğu test projelerini sonda siler.
