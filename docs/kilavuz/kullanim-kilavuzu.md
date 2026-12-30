# Kısa Kullanıcı Kılavuzu (H10-03, #72)

Kurulum tamamlanmış ve yönetici bir hesap açmış olmalıdır ([Kurulum](README.md#kurulum)). Arayüzde kayıt ekranı
yoktur. Arayüz adresi varsayılan olarak http://localhost:8080 'dir.

## 1. Giriş

- `/login` sayfasında kullanıcı adı ve parolayla giriş yapın.
- Üç başarısız denemeden sonra hesap 15 dakika kilitlenir. Bu bilinçli bir tasarım kararıdır.
- Parolanızı unuttuysanız `/forgot-password` adresinden sıfırlayabilirsiniz. Bunun için SMTP yapılandırılmış olmalıdır ([README SMTP](../../README.md#smtp-şifre-sıfırlama)).

## 2. Proje yükleme

1. **Projeler → Yeni proje** (`/projects/new`) sayfasında proje adını girin ve Django/DRF projesinin ZIP arşivini seçin.
2. Arşiv diske açılmadan denetlenir. Şu durumlar ret nedenidir:
   - yol kaçışı (Zip Slip);
   - sembolik bağ, özel dosya veya yinelenen ad;
   - boyut, sıkıştırma oranı veya derinlik sınırının aşılması.
   Reddedilen arşivin nedeni ekranda gösterilir.
3. Hedef kod hiçbir aşamada içe aktarılmaz veya çalıştırılmaz. Kaynak kod analizi yalnızca `ast.parse` ile yapılır.
   Testler yalnızca izole sandbox'ta yürütülür.

## 3. Referans gereksinimleri (JSON)

Beklenen davranış yalnızca sizin verdiğiniz referanstan alınır. Model veya uygulamanın kendi davranışı beklenen
sonuç sayılmaz. Referans yoksa analiz `REFERENCE_MISSING` gerekçesiyle test üretmez.

Proje sayfasında **JSON yükle** düğmesiyle dosyayı seçin, ardından **Doğrula ve kaydet** düğmesine basın. Dosya
bir dizidir. Her öğe bir gereksinimdir:

```json
[
  {
    "requirement_code": "REQ-ART-UPDATE",
    "category": "ACCESS_RULE",
    "title": "Makale güncelleme yetkilendirmesi",
    "description": "Makaleyi yalnızca sahibi ve yönetici güncelleyebilir.",
    "expected_result": "Anonim 401; başka kullanıcı 403; sahip ve yönetici 200.",
    "specification": {
      "schema_version": 1,
      "endpoint": "/api/articles/1/",
      "method": "PUT",
      "expected_status_by_role": {"anonymous": 401, "user": 403, "owner": 200, "admin": 200},
      "request_body": {"title": "Yeni başlık", "body": "Metin"}
    },
    "is_active": true
  }
]
```

- **Kategoriler:**
  - `ACCESS_RULE`: test üretimi için kullanılır.
  - `ROLE` ve `DEPLOY_EXPECTATION`: güvenlik yapılandırma beklentisi için kullanılır.
- **`method`:** `GET`, `POST`, `PUT`, `PATCH` veya `DELETE`.
- **`endpoint`:** İstek yolu, nesne uçlarında somut bir kimlikle yazılır (`/api/articles/1/`). `/` ile başlar;
  boşluk ve şema (`://`) içermez.
- **`expected_status_by_role`:** rol → HTTP durum kodu (100–599).
  - Kanonik roller `anonymous`, `user` (sahip olmayan kullanıcı), `owner` ve `admin`'dir.
  - Her rol için ayrı bir senaryo üretilir.
- **`request_body` (isteğe bağlı):**
  - JSON nesnesidir; en fazla 4096 karakter ve 4 düzey derinlikte olabilir.
  - Yalnızca veri olarak kullanılır; çalıştırılmaz.
  - Gövde gerektiren başarılı (2xx) POST/PUT/PATCH senaryoları bu alanla üretilir.
- Örnek dosyalar: [H5-06 demo referansı](../demo/h5-06/demo-verileri/referans-gereksinimler.json),
  [H7-05 demo referansı](../demo/h7-05/demo-verileri/referans-gereksinimler.json).

## 4. Analiz başlatma ve yöntem seçimi

Proje sayfasındaki **Analiz başlat** formunda bir yöntem seçin:

| Yöntem | Ne yapar | Gereksinim |
|---|---|---|
| Kural tabanlı | Referanstan deterministik Pytest testleri üretir | LLM gerekmez |
| LLM | Testleri seçilen model yazar. Çıktı doğrulanır; geçersiz test yürütülmez | Sağlayıcı ve model |
| Hibrit | LLM testlerini kullanır. Geçersiz bir LLM testinin kural tabanlı eşdeğeri varsa onunla değiştirir ve bunu kaydeder | Sağlayıcı ve model |

- **Sağlayıcılar:**
  - Ollama (yerel; varsayılan model `qwen2.5-coder:1.5b`);
  - Groq (`openai/gpt-oss-120b`);
  - Gemini (`gemini-3.1-flash-lite`).
  Anahtarı girilmemiş sağlayıcı "yapılandırılmamış" olarak görünür. Bulut sağlayıcıya hangi verinin gittiği
  [veri paylaşım politikasında](../architecture/veri-paylasim-politikasi.md) yazar.
- **Fallback:** Açıksa, LLM hatasında ya da hiç geçerli test üretilemediğinde kural tabanlı üretime geçilir. Bu geçiş
  sonuç ekranında açıkça gösterilir ve LLM sonucu sayılmaz. Kapalıysa analiz gerekçesiyle durur.
- **Aktör denetimi:** Kimliği doğrulanmış bir rol için isteği anonim gönderen test, gereksinimi sınamadığı için
  geçersiz sayılır. Anonim rol için kimlik doğrulayan test de aynı şekilde geçersizdir.

## 5. Sonuçlar

Analiz sayfası (`/analyses/<id>`) canlı durum, test bazında ilerleme ve tahmini kalan süre (ETA) gösterir. Durumlar
sırasıyla şunlardır:

- `QUEUED`
- `ANALYZING`
- `GENERATING`
- `EXECUTING`
- `SCANNING`
- `COMPLETED`

Analiz `FAILED` ya da `CANCELLED` durumunda da bitebilir.

| Sekme | İçerik |
|---|---|
| Özet | Genel durum, yöntem, model ve fallback bilgisi. Analizi üreten uygulama sürümü ve commit'i API yanıtında (`app_version`) yer alır |
| Kaynak kod analizi | Bulunan uç noktalar, metotlar, kimlik doğrulama ve izin sınıfları, kanıt düzeyi, çözülemeyen rotalar |
| Üretilen testler | Pytest kodu, doğrulama sonucu (VALID, REPAIRED, INVALID, UNVERIFIABLE), onarım ve hibrit ikame kaydı |
| Test sonuçları | Her test için sonuç ve yürütme logu |
| Güvenlik bulguları | Önem, OWASP API Security Top 10 2023 kategorisi, durum (Doğrulanmış / Olası / Belirsiz), kanıt ve düzeltme önerisi |
| Rapor | Seçilebilir bölümlerle PDF veya JSON rapor üretimi; oluşturulan raporlar `/reports` sayfasında listelenir |

Test sonuçları şöyle okunur:

| Sonuç | Anlamı |
|---|---|
| PASS | Uygulama, referansta beklenen durumu döndürdü |
| FAIL | Test çalıştı ama uygulama beklenen durumu döndürmedi. Bu çoğu zaman gerçek bir yetkilendirme hatasıdır ve bulgu olarak raporlanır |
| ERROR | Test kurulum veya kod hatası nedeniyle sonuç veremedi |
| TIMEOUT | Test, süre sınırını aştı |
| NOT_RUN | Test yürütülmedi. Nedenleri: doğrulamadan geçmedi, sandbox yok ya da analiz durduruldu. Sahte sonuç üretilmez |

Bulgu durumları:

- **Doğrulanmış:** Davranışsal kanıt vardır. Örnek: başarısız yetki testi ya da sandbox'ta `check --deploy`.
- **Olası:** Somut statik kanıt vardır.
- **Belirsiz:** Karar için kanıt yeterli değildir.

Sandbox sonuç kanalı güvenilir değilse (çıkış kodu ile sonuçlar çelişirse), doğrulanmış bulgular "Olası" olarak
indirgenir.

## 6. API

OpenAPI belgesi http://127.0.0.1:8000/api/docs/ adresindedir. Kanonik şema dosyaları
[`docs/api/openapi.yaml`](../api/openapi.yaml) ve [`docs/api/openapi.json`](../api/openapi.json)'dur.

Sık karşılaşılan sorunlar için [README sorun giderme](../../README.md#sorun-giderme) bölümüne bakın.
