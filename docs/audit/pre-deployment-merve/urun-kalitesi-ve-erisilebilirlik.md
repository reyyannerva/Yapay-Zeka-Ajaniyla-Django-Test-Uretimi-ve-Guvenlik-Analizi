# Ürün kalitesi ve erişilebilirlik (Aşama B/G)

Dal: `improvement/merve-pdq-product-quality` (main tabanlı), **PR #122** (taslak). Yalnızca ölçülen sorunlar
düzeltildi; ölçümde sorun çıkmayan alanlar "sorun yok" olarak kaydedildi.

## Yöntem

- **Tarayıcı turu** (`e2e/pdq-tour/`):
  - Ortam: çalışan Compose yığını (main + PR #121), Chromium, gerçek API.
  - Kapsam: 17 sayfa × 2 görünüm (masaüstü 1366 px, mobil 390 px).
  - Her sayfada ölçülenler:
    - axe-core 4.10.2 ihlalleri (WCAG 2.0/2.1 A ve AA ile en iyi uygulamalar),
    - konsol ve sayfa hataları,
    - başarısız istekler,
    - yüklemede ve 8 sn boşta yapılan API istekleri,
    - yatay taşma,
    - h1 sayısı.
  - Ek olarak:
    - klavye sekme sırası ve odak göstergesi,
    - verisiz kullanıcıyla boş durumlar,
    - var olmayan analiz ve proje,
    - simüle 500,
    - çevrimdışı sayfa geçişi,
    - canlı analizde yoklama aralığı.
- **N+1:** `backend/core/tests/test_pdq_query_scaling.py`. On uç, aynı veri şekliyle 2 ve 12 satırla çağrılır; sorgu
  sayısı satırla büyümemeli.
- **Paket boyutu:** `vite build` çıktısı ve giriş HTML'inin ön yüklediği parçalar.

Kanıt: `kanit/tarayici-turu/once/tur.json` ve `kanit/tarayici-turu/sonra/tur.json` (ham gözlemler) ile seçili ekran
görüntüleri.

## Önce / sonra

| Ölçüm | Önce | Sonra |
|---|---|---|
| axe ihlali olan sayfa ölçümü (34) | 22 (176 düğüm) | **0** |
| — renk kontrastı (açık tema) | 172 düğüm | 0 |
| — metin içi bağlantı yalnızca renkle | 2 | 0 |
| — başlık sırası / h1 eksik | 2 / 2 | 0 / 0 |
| — klavyeyle odaklanamayan kaydırma alanı | 2 | 0 |
| Ağ kesikken sayfa geçişi | boş beyaz sayfa, 3 sayfa hatası | "Sayfa yüklenemedi" + "Sayfayı yenile" |
| İlk klavye durağı | kenar menüsü | "İçeriğe geç" |
| Odak göstergesi olmayan durak | 0 | 0 |
| Konsol hatası / boşta API isteği / mobil yatay taşma | 0 / 0 / 0 | 0 / 0 / 0 |

## Düzeltilenler

| Kod | Sorun | Düzeltme |
|---|---|---|
| G1 | Hata sınırı yok. Parça yüklenemeyince uygulamanın tamamı boş sayfa. Deploy için önemli: yeni sürüm yayınlanınca açık sekmeler eski parça adlarını ister. | Tembel rotalarda yola göre sıfırlanan sınır, kökte son savunma hattı. Teknik ayrıntı gösterilmez. |
| G2 | Açık temada `pass`/`fail`/`error` metni 3,46–4,45:1 | `#137b4b`, `#965f00`, `#ba372a` (ton korunur). Kontrast regresyon testi (64 çift). |
| G3 | Yazı tipleri `fonts.googleapis.com`'dan: IP üçüncü tarafa gider; çevrimdışı ve katı CSP'de bozulur | `@fontsource` (OFL-1.1), yalnızca latin + latin-ext |
| G4 | 404/403'te h1 yok; bulgularda h1 → h3 | Başlık düzeyleri |
| G5 | Kaydırılabilir tablo ve kanıt bloğu odaklanamıyor | Adlandırılmış odaklanabilir bölge |
| G6 | Metin içi bağlantı yalnızca renkle (1,06:1) | Alt çizgi |
| G7 | Atlama bağlantısı yok (WCAG 2.4.1) | "İçeriğe geç" |

## Sorun çıkmayan ölçümler

- **Yoklama:**
  - Gözlem: analiz ANALYZING → EXECUTING → SCANNING → COMPLETED geçti. Bu sürede analiz ayrıntısı 6 kez istendi;
    aralık 3,03–3,16 sn.
  - Bitişten sonra istek yok; sekme gizliyken yoklama yok (`refetchIntervalInBackground: false`).
- **N+1:** on ucun hepsinde sorgu sayısı 2 ve 12 satırda aynı.

  | Uç | Sorgu |
  |---|---|
  | `/api/projects/` | 2 |
  | proje ayrıntısı | 1 |
  | `/api/analysis-runs/` | 1 |
  | analiz ayrıntısı | 8 |
  | AST | 2 |
  | yürütmeler | 4 |
  | bulgular | 3 |
  | üretilen testler | 3 |
  | referanslar | 2 |

- **Paket boyutu:**
  - Giriş JS 391 kB (gzip 120,7 kB), CSS 22,4 kB (gzip 5,5 kB).
  - Grafik kütüphanesi ayrı ve tembel parçada; yalnızca sonuç sayfalarında yüklenir. Vite'ın 500 kB uyarısı yok.
  - Bu yüzden ilk denetimde not edilen "390–399 kB parçalar" bir sorun değil.
- **Boş ve 404 durumları:** dört boş sayfa ve iki 404 anlamlı ileti ve geri dönüş bağlantısı gösteriyor.
- **İptal edilen istekler:** turda görülen 52 `ERR_ABORTED` isteğin hepsi geliştirme modundaki React StrictMode çift
  bağlanmasından; her birinin başarılı eşi var. Üretim derlemesinde oluşmaz.

## Açık kalanlar

- 500 durumunda ileti var ama "tekrar dene" düğmesi yok (P3, düzeltilmedi).
- Yükleme süreleri geliştirme sunucusunda ölçüldüğü için karşılaştırılmadı. Üretim yükü için paket boyutu esas alındı.
- Katı CSP ve güvenlik başlıkları dağıtım işidir (#62, Reyyan). G3 buna engel olan harici isteği kaldırır.
