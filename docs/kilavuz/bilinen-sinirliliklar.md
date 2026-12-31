# Bilinen Sınırlılıklar (H10-03, #72)

Bu listedeki maddeler v1.0'da **giderilmez**. Makalede sınırlılık veya gelecek çalışma olarak yer alır.

- Eksikliklerin kanonik kaydı [H7-04 eksiklik listesi](../integration/h7-04/eksiklik-listesi.md)'dir.
- Bu belge o kaydı ve geliştirme bulgularını makale okuru için tek yerde toplar.
- Durum tarihi: 2026-12-30, `main` `e40afd0`.

## 1. Ürün ve yöntem sınırlılıkları

| ID | Sınırlılık | Etki | Kaynak |
|---|---|---|---|
| G-08 / #114 | Sandbox sonuç protokolünün güven sınırı: sonuç eklentisi hedef kodla aynı süreçte çalışır. Nonce ve çıkış kodu ↔ sonuç tutarlılık denetimi riski azaltır, ama süreç dışı gözlemci yoktur | Kötü niyetli hedef kod teorik olarak sahte PASS bildirebilir. Güvenlik iddialarında "tam izolasyon" denmez | [H9-05 §7.5](../testing/h9-05/README.md), #114 |
| G-10 | Modelsiz nesne uçlarında sahiplik çıkarılamaz. Sahip ve sahip olmayan vakaları tahmin edilmez, gerekçeyle atlanır | Kapsam düşer, sahte bulgu üretilmez | H7-03 RDV-03…06 |
| G-12 | Hibrit yöntem yalnızca **yürütülmeden önce** geçersiz olan LLM testlerini kural tabanlı eşdeğerle değiştirir. Yürütmede ERROR veren LLM testi değiştirilmez | Hibrit başarı oranı bu politikaya bağlıdır | H9-04 |
| G-13 | DRF `DefaultRouter` kökü (`/api/`) AST işlem listesinde "desteklenmeyen" olarak işaretli görünür | AST precision hesabında dikkat gerekir | H7-03 AST-C, H9-01 |
| LLM-01 | CPU'da çalışan yerel Ollama ile iki eşzamanlı hibrit analiz Celery süre sınırını (540 sn) aşar | Kapasite sınırı. Gecikme sonuçları donanıma bağlıdır | [H9-03 §7.6](../testing/h9-03/README.md) |
| AST-S | AST yalnızca statik çalışır. Şunlar "bilinmiyor" ya da `unresolved` kalır: dinamik rota üretimi, `get_permissions` geçersiz kılmaları, dekoratörle yetkilendirme ve düz Django fonksiyon görünümleri. PyGoat taramasında 41 işlemin 38'inde kimlik doğrulama "bilinmiyor" çıktı | Gerçek dünya projelerinde keşif zayıflar | [AST doğruluğu](../../experiments/ast_accuracy/README.md) |
| ROL | Rol modeli dört kanonik rolle sınırlıdır: `anonymous`, `user`, `owner`, `admin` | Çok kiracılı veya ince taneli rol yapıları kapsanmaz | Referans şeması |
| TÜR | Hiçbir role 2xx verilmeyen kuralda BOLA/BFLA türü için iki taraf farklı kurala bakar. Ürün aktör ilişkisine bakar (sahip olmayan → BOLA). Puanlayıcı rota biçimine bakar (nesne rotası → BOLA) | Birincil metrik türden bağımsızdır; tür eşleşmeli F1 ikincildir | [metrik-tanimlari §7](../evaluation/h10-02/metrik-tanimlari.md) |

Hafta 10'da kapatılan maddeler (#72 gövdesinde sınırlılık olarak anılmıştı):

- **G-11:** BOLA/BFLA türü referansın rol tablosundan seçilir (PR #142).
- **G-14 ve G-19:** Gövdeli 2xx POST/PUT/PATCH testleri gerçek sandbox'ta doğrulandı (K-62, CI 52777534359).
- **G-07 ve G-18:** Veri paylaşım politikası ve analiz kaydındaki uygulama sürümü (PR #142).

Ayrıntı için [H7-04 matrisine](../integration/h7-04/ister-gerceklesme-tablosu.md) bakın.

## 2. Değerlendirme ve tekrarlanabilirlik sınırlılıkları

| Sınırlılık | Etki |
|---|---|
| Geliştirme kümeleri (H3–H9) yöntemin geliştirilmesinde kullanıldı. Referansları ve hedefleri aynı ekip yazdı | Geliştirme sonuçları iyimserdir. Makalede ayrı başlıkta verilir |
| H3-03 kümesi ekipçe görüldü; sürpriz girdiler (H7-03) sonradan geliştirmede kullanıldı | Bu kümeler artık bağımsız sayılmaz |
| Geliştirme kümesi tavanda: türden bağımsız F1 0,974–1,000; hiçbir yöntem çifti anlamlı değil (Holm p = 1) | Geliştirme verisiyle yöntem üstünlüğü iddia edilemez |
| Çoğu deney tek koşu. temperature 0 ama seed yok | Belirlenimcilik varsayılmaz |
| Ollama kuantizasyonu ve `num_ctx` kaydedilmedi. Bulut modelleri sağlayıcı tarafında değişebilir | Tekrarlanabilirlik sınırlı. Nihai koşuda model kimliği manifeste yazılır |
| Modeller farklı senaryo sayılarında koşuldu (49/87/99/102) | Karşılaştırma yalnızca aynı alt kümede yapılır |
| İstem enjeksiyonu (0/5) ve güvensiz kod (8/8) sonuçları mock girdiyle elde edildi | Gerçek model kanıtı değildir |
| GPU yok; Ollama çıkarımı CPU'da | Gecikmeler görelidir |
| Ground truth'u ekip etiketledi. Nihai kümede kör çift etiketleme ve κ yapılmadı (PA-01 sapma 3); yerine LLM destekli ikinci okuma (45/45, değişiklik yok) ve insan çapraz kontrolü (12/45, durum kodu uyumu 10/12) yapıldı (#73) | Etiket hatası riski (örnek F-033); kişi düzeyinde körleme yok |
| CI artefaktları süreyle silinir | Ham veriler repo dışında arşivlendi ([tekrarlanabilirlik §1](deney-tekrarlanabilirlik.md#1-ham-ci-artefaktlarının-arşivi)) |

## 3. Desteklenmeyen kullanım

- Arayüzde kullanıcı kaydı yoktur; hesapları yönetici açar.
- Hedef proje yalnızca Django/DRF olmalıdır. Diğer çerçeveler desteklenmez.
- Referans dosyası olmadan test üretilmez (`REFERENCE_MISSING`). Beklenen durum hiçbir zaman modelden veya
  uygulamanın davranışından alınmaz.
- Final demo videosu ve ticari ürünleştirme kapsam dışıdır (ekip kararı, 2026-12-30).
