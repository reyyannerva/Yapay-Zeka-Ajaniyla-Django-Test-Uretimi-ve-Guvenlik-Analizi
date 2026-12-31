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

Bu bileşenler Docker imajı veya indirilen model olarak, değiştirilmeden çalıştırılır; depoya kopyalanmaz.
Lisanslar resmî kaynaklardan doğrulandı (2026-12-31):

| Bileşen | Lisans | Kaynak |
|---|---|---|
| PostgreSQL 16 | PostgreSQL License | https://www.postgresql.org/about/licence/ |
| Redis 7.4 | RSALv2 veya SSPLv1 (kullanıcının seçimi) | https://github.com/redis/redis/blob/7.4/LICENSE.txt |
| Ollama | MIT | https://github.com/ollama/ollama |
| Mailpit | MIT | https://github.com/axllent/mailpit |
| socket-proxy | MIT; belirtilen bazı dosyalar Apache-2.0 | https://github.com/wollomatic/socket-proxy |
| PyGoat (değerlendirme hedefi) | MIT | https://github.com/adeyosemanputra/pygoat/blob/master/LICENSE.md |
| Qwen2.5-Coder 1.5B (Instruct) | Apache-2.0 | https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct |
| Qwen2.5-Coder 3B (Instruct) | Qwen Research License (yalnızca ticari olmayan araştırma ve değerlendirme) | https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct/blob/main/LICENSE |

Redis, değiştirilmeden ayrı bir servis olarak çalışır; TestKalkan kodu Redis koduna dayanan bir türev değildir.
Qwen2.5-Coder 3B, ticari olmayan araştırma ve değerlendirme amacıyla kullanıldı. Ticari kullanım için Qwen'den
ayrı lisans alınması gerekir. Model ağırlıkları depoda dağıtılmaz. Groq ve Gemini gibi barındırılan servisler
kendi kullanım koşullarıyla, kullanıcının kendi API anahtarıyla kullanılır.
