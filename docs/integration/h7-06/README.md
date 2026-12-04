# H7-06 — Canlı Demo, MVP Doğrulama ve Hafta 7 Teslimi (Issue #57)

| | |
|---|---|
| Değerlendirme tabanı | `main` @ `0d089f4` (H7-04 birleştirmesi) |
| Demo projesi | `destek_api` (H7-03 kontrollü ailesi; salt okunur): beş HTTP metodu, dört rol, nesne sahipliği, kontrollü BOLA kusuru (DST-04) |
| Canlı prova | `e2e/h7-06/run.sh` — gerçek PostgreSQL, Redis, Celery, Docker, Chromium; **13/13 PASS** ([CI 47345231947](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47345231947), `77df7f9`) |
| Sonuç | 17 test (beş metot) gerçek Docker'da: 16 PASS, 1 FAIL (gerçek kusur) → VERIFIED API1:2023 bulgusu; kontrollü fallback; sahiplik 404 |
| İster durumu | 16 ana ister: 7 tamamlandı / 9 kısmen; 10 ek grup: 5 / 3 / 2 (H7-04; ekip tarafından onaylandı) |
| Bilimsel hedefler | Baseline ve geliştirme deneylerinde ulaşıldı; nihai bağımsız değerlendirme yapılmadı |

## Belgeler

| Belge | İçerik |
|---|---|
| [canli-demo-senaryosu.md](canli-demo-senaryosu.md) | 5–7 dk çekirdek, 10–15 dk ayrıntılı ve kısa yedek demo; konuşma notları |
| [teknik-soru-cevap.md](teknik-soru-cevap.md) | Olası sorular ve yanıtlar |
| [mvp-dogrulama-raporu.md](mvp-dogrulama-raporu.md) | Özellik bazında doğrulama (yeni / güncel CI / kayıtlı) |
| [test-sonuclari.md](test-sonuclari.md) | CI sonuçları, atlananlar, ara tur, mühürlü küme |
| [metrik-ozeti.md](metrik-ozeti.md) | H7-03 → H7-05 ve bilimsel hedefler |
| [bilinen-sinirliliklar.md](bilinen-sinirliliklar.md) | Özellik hazırlık sınıfları ve sınırlılıklar |
| [alternatif-demo-akislari.md](alternatif-demo-akislari.md) | Plan A/B/C ve karar tablosu |
| [calistirma-kilavuzu.md](calistirma-kilavuzu.md) | Kurulum, ortam değişkenleri, başlatma, sağlık kontrolü, sorun giderme |
| [hafta-7-teslim-ozeti.md](hafta-7-teslim-ozeti.md) | Altı Hafta 7 issue'sunun durumu |
| [hafta-8-10-devir-notlari.md](hafta-8-10-devir-notlari.md) | Kalan işler ve denetim birikimi eklemeleri |
| [ekip-kontrolu.md](ekip-kontrolu.md) · [izlenebilirlik.md](izlenebilirlik.md) | Ekip kontrol listesi; 20 görev ve 10 kabul kriteri |
| [evidence/](evidence/) | Demo sonuçları, API örnekleri, ilerleme anlık görüntüleri, 11 ekran görüntüsü, bütünlük kayıtları |

## Ekran görüntüleri (gerçek, CI `77df7f9`)

| Dosya | İçerik |
|---|---|
| `01-giris`, `02-gosterge-paneli` | Giriş ve gösterge paneli |
| `03-proje-yukleme`, `04-referans-gereksinimler` | Arşiv yükleme; doğrulanmış referans |
| `05-canli-ilerleme-1` | Yürütme sırasında özet |
| `06-ast-uc-noktalar` | AST uç noktaları ve metotlar |
| `07-uretilen-testler` | Üretilen Pytest ve doğrulama |
| `08-yurutme-sonuclari` | Gerçek sonuçlar (16 PASS, 1 FAIL) |
| `09-guvenlik-bulgulari` | Sınıflandırılmış bulgular ve öneriler |
| `10-ozet-yenileme-sonrasi` | Yenileme sonrası kalıcılık |
| `11-hibrit-fallback` | HYBRID → kural tabanlı fallback ve uyarı |

Hesap adları kontrollü test hesaplarıdır; parola, token ve gizli değer içermez.
