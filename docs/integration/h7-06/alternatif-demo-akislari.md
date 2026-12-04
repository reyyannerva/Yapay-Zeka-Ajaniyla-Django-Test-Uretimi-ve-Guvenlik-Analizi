# Kontrollü Alternatif Demo Akışları (H7-06)

**Temel kural:** Önceden kaydedilmiş sonuçlar hiçbir zaman "şimdi çalıştırılan" sonuç gibi sunulmaz. Plan C'de
her ekran ve dosya, commit ve iş akışı bağlantısıyla birlikte "kayıtlı gerçek kanıt" olarak adlandırılır. DEMO
rotası (`/demo/...`) örnek veridir ve gerçek analiz yerine gösterilmez.

## Planlar

| Plan | Ne zaman | Ne gösterilir | Söylenecek cümle |
|---|---|---|---|
| **A — Tam canlı** | Docker, PostgreSQL, Redis, Celery çalışıyor | [canli-demo-senaryosu.md](canli-demo-senaryosu.md) adımlarının tamamı, yeni bir analizle | "Bu analiz şu anda gerçek Docker sandbox'ında çalışıyor." |
| **B — Canlı, LLM'siz** | LLM sağlayıcısına erişilemiyor (internet, kota, anahtar, Ollama yok) | Plan A, **Kural tabanlı** yöntemle; ayrıca HYBRID + fallback adımı sağlayıcı hatasının kontrollü ele alınışını gösterir | "Sağlayıcıya erişilemedi; sistem kural tabanlı yedeğe geçti ve bunu açıkça kaydetti. LLM sonuçlarını kayıtlı gerçek ölçümden göstereceğim." |
| **C — Kayıtlı gerçek kanıt** | Docker veya backend altyapısı yok (ör. geliştirme bilgisayarı) | `evidence/ekran-goruntuleri/`, `evidence/demo-sonuclari.json`, CI iş akışı bağlantısı | "Bunlar <tarih> tarihli, <commit> üzerinde GitHub Actions'ta gerçek bileşenlerle alınmış kayıtlardır; şu an canlı çalışmıyor." |

## Karar tablosu

| Belirti (demo öncesi kontrol) | Plan |
|---|---|
| Tüm sağlık kontrolleri ([calistirma-kilavuzu.md](calistirma-kilavuzu.md) §4) geçiyor ve LLM erişilebilir | A |
| Sağlık kontrolleri geçiyor, LLM erişilemiyor / kota yok | B |
| `docker image inspect` başarısız veya Docker yok | C (Docker gerektirmeyen adımlar canlı gösterilebilir: giriş, yükleme, referans, AST, test üretimi — "testler çalıştırılmadı" durumu dürüstçe görünür) |
| Backend veya PostgreSQL başlamıyor | C |
| Redis/Celery çalışmıyor (analiz `QUEUED`'da kalıyor) | Worker'ı yeniden başlatın; olmazsa C |
| Yürütme beklenenden yavaş | Özet sekmesinde canlı ilerleme/ETA gösterilir; beklerken bulgular kayıtlı kanıttan açıklanır |
| Sayfa yenileme / oturum kesintisi | Yeniden giriş; analiz durumu kalıcıdır (DEMO-09 kanıtı) |
| İnternet yok | B veya C; GitHub bağlantıları yerine depodaki `evidence/` dosyaları açılır |

## Uygulanabilirlik

- **Plan A/B** GitHub Actions Linux ortamında her PR'da `e2e/h7-06/run.sh` ile prova edilir
  ([test-sonuclari.md](test-sonuclari.md)). Sunum makinesinde Docker yoksa Plan A uygulanamaz.
- **Plan C** için gerekli tüm dosyalar depodadır; internet gerektirmez.
- Gerçek LLM ile canlı üretim yalnızca Ollama veya geçerli anahtar varsa denenir. Güncel olarak doğrulanmış tek
  canlı model Ollama `qwen2.5-coder:1.5b`'dir (CI). Groq başarısı tarihseldir; Gemini hiç canlı doğrulanmadı.

## Canlı ortam için gereken asgari insan eylemi

Docker Desktop (WSL2 ile) kurulu bir Windows makinesi veya Docker'lı bir Linux makinesi sağlanması ve
[calistirma-kilavuzu.md](calistirma-kilavuzu.md) §3–§5 adımlarının demo öncesi bir kez uygulanması. Mevcut
geliştirme bilgisayarında sanallaştırma kapalı olduğundan bu, BIOS ve yönetici yetkisi gerektirir; bu teslimde
yapılmadı.
