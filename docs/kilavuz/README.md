# TestKalkan Kılavuzları (H10-03, #72)

Bu klasör, Hafta 10 teslimindeki kullanıcı ve deney belgelerinin giriş noktasıdır. Ayrıntıyı tekrar yazmaz; her
konunun tek ve güncel kaynağına bağlanır.

| Belge | İçerik |
|---|---|
| [Kurulum](#kurulum) | Docker Compose ile kurulum, ortam değişkenleri, ilk kullanıcı, işletim, sorun giderme |
| [kullanim-kilavuzu.md](kullanim-kilavuzu.md) | Proje yükleme, referans JSON'u, yöntem seçimi, sonuçlar ve rapor |
| [deney-tekrarlanabilirlik.md](deney-tekrarlanabilirlik.md) | Makaledeki her tablonun komutu, commit'i, CI kimliği, ham dosyası ve beklenen çıktısı |
| [bilinen-sinirliliklar.md](bilinen-sinirliliklar.md) | Giderilmeyen sınırlılıklar; makalede sınırlılık veya gelecek çalışma olarak yer alır |
| [muhur-commit-adimlari.md](muhur-commit-adimlari.md) | Bağımsız küme hash manifestinin içerik sızdırmadan commit'lenmesi (#73) |
| [v1-kapanis-kontrol-listesi.md](v1-kapanis-kontrol-listesi.md) | v1.0 önkoşulları, bilimsel doğrulama, depo kontrolleri ve sürüm adımları (#74) |
| [PA-01](../audit/week-01-07/pa-01-protokol-degisikligi.md) | Nihai küme protokolünden sapmalar ve ekip kararları (#73) |
| [Veri paylaşım politikası](../architecture/veri-paylasim-politikasi.md) | Bulut sağlayıcıya ne gönderilir, ne saklanmaz, yerel Ollama seçeneği (G-07) |

## Kurulum

Tek kurulum kılavuzu, kök [README'nin "Kurulum ve Çalıştırma (Docker)"](../../README.md#kurulum-ve-çalıştırma-docker)
bölümüdür. H8-01…H8-06 belgelerinin kullanıcıyı ilgilendiren adımları orada toplanmıştır:

- sistem gereksinimleri;
- beş adımlı kurulum: klon, `.env`, `build`/`up --wait`, Ollama modeli, `createsuperuser`;
- ortam değişkenleri ve LLM anahtarları;
- SMTP;
- servis adresleri;
- günlük işletim;
- yedekleme;
- sorun giderme.

H8 belgeleri tasarım gerekçesi ve kanıt olarak kalır; kurulum için onları okumak gerekmez.

### Temiz ortamda doğrulama

Kurulum adımları her `main` commit'inde temiz bir klonda sınanır. `mvp-integration` iş akışının
"Docker Compose temiz kurulum + uçtan uca (H8-06)" işi şunları yapar:

- README'deki adımları temiz klonda önbelleksiz uygular;
- servislerin sağlık ve giriş kontrollerini yapar;
- H8-01 uçtan uca analizini çalıştırır.

Ayrıntılar [H8-06 §2.3](../deployment/h8-06/README.md#23-cida-temiz-kurulum) bölümündedir.

| Commit | CI koşusu | Sonuç |
|---|---|---|
| `e40afd0` (PR #142 birleştirmesi, 2026-12-30) | [52786439589](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/52786439589) | Dört işin dördü başarılı: temiz kurulum, backend, gerçek Docker sandbox, frontend |

Belgelerde gerçek sır yoktur. Örnek dosyalardaki (`.env.docker.example`, `backend/.env.example`) gizli alanlar
boştur. CI'daki sır taraması bunu her koşuda denetler.
