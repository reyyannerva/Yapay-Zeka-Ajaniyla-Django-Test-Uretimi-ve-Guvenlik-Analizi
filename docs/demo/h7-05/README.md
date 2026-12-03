# Demo verileri v2 (H7-05 / Issue #56)

Bu klasör, H5-06 demo örnek projesinin **düzeltilmiş ikinci sürümüdür**. Özgün H5-06 verileri
(`docs/demo/h5-06/demo-verileri/`) tarihsel kayıt olarak **değiştirilmeden** korunmuştur.

## Neden yeni sürüm?

H7-02 devir notunda kaydedilen sorun: `magaza.Article.created_at` alanı `auto_now_add=True` ile tanımlıdır ve
veritabanında `NOT NULL`'dur. Django `loaddata`, `auto_now_add` değerini **uygulamaz**; H5-06 fixture'ı
(`magaza/fixtures/makaleler.json`) bu alanı içermediği için sandbox'ta fixture yüklemesi
`IntegrityError` ile başarısız oluyor ve demo analizi `ERROR` durumunda kalıyordu.

## Değişiklik kapsamı

| Dosya | Değişiklik |
|---|---|
| `ornek-proje/magaza/fixtures/makaleler.json` | Her iki kayda sabit `created_at` değeri eklendi (`2026-01-01T09:00:00Z`, `2026-01-02T09:00:00Z`). |
| `ornek-proje.zip` | Yukarıdaki klasörden, özgün arşivle **aynı giriş adlarıyla** yeniden üretildi. |
| `referans-gereksinimler.json` | H5-06'dan değiştirilmeden kopyalandı. |

Kaynak kod, modeller, URL'ler ve kullanıcı fixture'ı özgün sürümle aynıdır (`diff -r` ile yalnızca
`makaleler.json` farklıdır).

## Doğrulama

`e2e/h7-02/run_e2e_sandbox.cjs` içindeki **H702D-10** adımı bu arşivi gerçek API üzerinden yükler, analizi
gerçek Docker sandbox'ında çalıştırır ve şunları doğrular: analiz `COMPLETED` durumuna ulaşır, `ERROR` veya
fixture hatası yoktur; test sayıları ve davranışsal bulgular kanıt olarak kaydedilir. Sonuçlar için bkz.
`docs/integration/h7-05/test-sonuclari.md`.
