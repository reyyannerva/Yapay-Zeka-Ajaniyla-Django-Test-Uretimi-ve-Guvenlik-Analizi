# H7-01 / #52 — Frontend–Backend–AI Uçtan Uca MVP Entegrasyonu

Hafta 5 arayüzü, Hafta 6 backend ve AI servislerine (H6-01 üretim, H6-02 hata yönetimi, H6-03 kayıt, H6-04 doğrulama, H6-07 AST) bağlandı. Gerçek analiz rotalarındaki (`/analyses/:id/...`) örnek veriler kaldırıldı ve yerlerine gerçek API yanıtları kondu. Örnek veri ekranları yalnızca `/demo/...` rotalarında kalır ve "Örnek veri" uyarısı taşır.

**Kapsam durumu: Durum B.** H7-02 (#53) henüz yok: gerçek test yürütmesi, güvenlik bulguları API'si ve ETA kaynağı bulunmuyor. Bu nedenle:

- yürütme, bulgu ve rapor sekmeleri sahte sonuç göstermez; bağımlılığı açıkça belirten boş durumlar gösterir;
- veri sözleşmesi `devir-notlari.md` dosyasında belgelendi;
- PR `Refs #52` kullanır ve issue açık kalır.

## Kullanıcı akışı

1. Giriş (JWT). Ardından ZIP projesi yüklenir, bağımsız referans JSON'u yüklenir.
2. Proje sayfasında **Analiz başlat** formu doldurulur:
   - yöntem: Kural tabanlı, Doğrudan LLM veya Hibrit;
   - sağlayıcı ve model: Groq, Gemini veya Ollama, yalnızca sunucu izin listesinden;
   - fallback seçeneği.
3. Görev Celery + Redis'e yayınlanır. Özet sayfası durumu 3 sn aralıkla sorgular (polling). Polling yalnızca etkin durumlarda çalışır: uç durumda, sekme arka plandayken ve bileşen kapanınca durur.
4. Sekmeler:
   - **Özet:** üretim → doğrulama → yürütme aşamaları ayrı gösterilir. Seçilen ve kullanılan yöntem, istenen ve kullanılan sağlayıcı/model, fallback ve atlanan senaryolar görünür.
   - **Kaynak kod analizi:** gerçek AST çıktısı. Endpoint, HTTP metodu (5 metot), view (ad, tür, dosya:satır), kimlik doğrulama, yetkilendirme, nesne düzeyi denetim, belirsizlikler, doğrulanmamış ayar gözlemleri ve çözümlenemeyen yapılar görünür.
   - **Üretilen testler:** Pytest kodu, doğrulama sonucu, referans uyumu, "Yürütmeye hazır", ilk üretim kodu ve düzeltme bilgisi. Yürütme durumu "Çalıştırılmadı" olarak görünür.
   - **Test sonuçları / Güvenlik bulguları / Rapor:** H7-02 bağlanana kadar dürüst boş durum gösterilir.

## Yapılan değişiklikler

| Katman | Değişiklik |
|---|---|
| API | `GET /api/analysis-runs/{id}/ast/`: kayıtlı H6-07 raporunun güvenli görünümü. Sahiplik `get_object` ile denetlenir; başka kullanıcıya 404, anonim isteğe 401 döner. |
| API | `GET /api/analysis-runs/generation-options/`: yöntemler, sağlayıcılar, izinli modeller, varsayılanlar ve `configured`. Anahtar veya adres dönmez. |
| API | Analiz detayına eklemeli `generation` alanı eklendi. "Kullanılan sağlayıcı/model" yalnızca LLM yolu hatasız tamamlandıysa dolar. Ham sağlayıcı hatası yerine güvenli hata kodu ve mesajı döner. |
| API | OpenAPI (`docs/api/openapi.yaml/json`) yeniden üretildi; `--validate --fail-on-warn` temiz geçer. |
| Frontend | `live/AstResultsPage`, `live/GeneratedTestsLivePage`, `live/GenerationPanel` (aşamalar ve üretim paneli), `live/PendingResultsPages`, `live/StaleNotice` eklendi. Saf yardımcılar `live/liveModel.ts` dosyasındadır. |
| Frontend | `StartAnalysisCard`: model artık sunucu izin listesinden seçilir (serbest metin kaldırıldı). Yapılandırılmamış sağlayıcı ve fallback notu, yöntem açıklaması, çift gönderim engeli ve 409 durumunda "Devam eden analizi görüntüle" bağlantısı eklendi. |
| Frontend | Polling 3 sn aralıkla yapılır; yalnızca bağlantı ve 5xx hatalarında en fazla 2 yeniden deneme olur. Hata anında eski veri "son başarılı yükleme" uyarısıyla korunur. |
| Frontend | Dashboard'a "Testleri üretilen" metriği eklendi (GENERATED ≠ tamamlandı). |

## Çalıştırma

Ön koşullar: PostgreSQL (`service postgresql start`), `backend/.env`, backend ve frontend bağımlılıkları, Playwright (Chromium) ve `redis-server`.

```bash
cd frontend && npx vitest run && npm run build
```

```bash
cd backend && python -m pytest -q
```

```bash
bash e2e/h7-01/run.sh
```

E2E isteğe bağlı olarak tek bir sınırlı gerçek Groq koşusu da yapabilir. Anahtar ortam ajan proxy'si tarafından enjekte edilir; betik anahtar okumaz veya yazmaz.

```bash
E2E_REAL_GROQ=1 bash e2e/h7-01/run.sh
```

Arayüzü elle görmek için: `cd backend && python manage.py runserver`, `celery -A config worker --pool=solo` ve `cd frontend && npm run dev`. Demo verisi: `docs/demo/h5-06/demo-verileri/` (`ornek-proje.zip` ve `referans-gereksinimler.json`).

## Kanıtlar (`evidence/`)

| Dosya | İçerik |
|---|---|
| `e2e-sonuclari.json` | Gerçek E2E adımları, süreleri ve veritabanından okunan ayrıntılar |
| `api-ornekleri.json` | Tarayıcının yaptığı gerçek istek ve yanıt örnekleri. Token'lar redakte edildi, kod gövdeleri kısaltıldı. |
| `ekran-goruntuleri/01…16` | Gerçek akış ekran görüntüleri; tablo `test-sonuclari.md` dosyasında |

Diğer belgeler: `izlenebilirlik.md` (T01–T20, AC01–AC14, İST), `test-sonuclari.md`, `devir-notlari.md` (H7-02, H7-04, H7-05 ve H7-06 devri).
