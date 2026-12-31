# Üçüncü taraf lisansları

TestKalkan'ın kendi kaynak kodu MIT lisanslıdır (`LICENSE`). Bağımlılıklar depoya kopyalanmaz; kurulumda
paket yöneticisiyle indirilir ve kendi lisanslarıyla gelir. Aşağıdaki özet v1.0 için
`backend/requirements-runtime.lock.txt` (96 paket) ve `frontend/package-lock.json` (325 paket) üzerinden
çıkarıldı.

## Python (çalışma zamanı)

| Lisans | Paketler (örnek) | MIT ile uyum |
|---|---|---|
| MIT, BSD-2/3, Apache-2.0, ISC, PSF, MIT-CMU | Django, DRF, Celery, drf-spectacular, gunicorn, pillow, reportlab, litellm | izinli; uyumlu |
| MPL-2.0 | certifi, tqdm (MPL-2.0 AND MIT) | değiştirilmeden kullanılır; dosya bazlı copyleft TestKalkan kodunu etkilemez |
| LGPL-3.0-only | psycopg, psycopg-binary | değiştirilmeden, ayrı paket olarak kullanılır; TestKalkan kodunu etkilemez. Docker imajı paketi kendi lisansıyla birlikte dağıtır |

## Frontend (npm)

MIT 282, ISC 24, Apache-2.0 7, BSD-3-Clause 4, BSD-2-Clause 2, MIT-0 1, MIT AND ISC 1 paket; hepsi izinli.
OFL-1.1 (3 paket) `@fontsource` yazı tipleridir; CC-BY-4.0 (1 paket) `caniuse-lite` verisidir. İkisi de
dağıtıma izin verir.

## Depoda bulunan üçüncü taraf dosyalar

- `backend/core/reporting/fonts/` DejaVu yazı tipleri: Bitstream Vera / DejaVu lisansı, metni
  `LICENSE-DejaVu.txt` dosyasında birlikte tutulur.

## Ayrı servis olarak çalışan bileşenler

PostgreSQL 16 (PostgreSQL License), Redis 7.4 (RSALv2/SSPLv1), Ollama (MIT), Mailpit (MIT), socket-proxy ve
qwen2.5-coder modelleri (Apache-2.0) Docker imajları veya indirilen modeller olarak, değiştirilmeden çalıştırılır.
Depoya kopyalanmaz. Redis lisansı, değiştirilmemiş Redis'in uygulama arka ucu olarak kullanılmasını kısıtlamaz.
Değerlendirmede kullanılan PyGoat (MIT) depoya kopyalanmaz, kurulumda indirilir.
