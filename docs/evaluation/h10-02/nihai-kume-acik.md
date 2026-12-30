# Nihai bağımsız küme — açık hâl (koşudan sonra)

**Bu klasör nihai koşudan sonra eklendi.** Nihai koşu: CI 52833939609, 2026-12-30T21:06:00Z'de 27/27 işle başarıyla
tamamlandı. Küme, [nihai küme protokolü §8](../../audit/week-01-07/nihai-kume-protokolu.md) uyarınca hata analizi ve
bilimsel tekrarlanabilirlik amacıyla açıldı. Bu ekleme koşunun girdisi değildir. Küme bundan sonra **yalnızca geliştirme
verisi** sayılır ve yeni bir bağımsız değerlendirme için kullanılamaz.

## İçerik

[`nihai-kume/`](nihai-kume/) klasörü, mühürlü arşivin (`nihai-kume.7z`) açık içeriğidir. Klasörde 88 dosya vardır ve
yerleşimi mühürdekiyle aynıdır.

| Yol | İçerik |
|---|---|
| `nihai-kume/uygulama_{1,2,3}/proje/` | Hedef Django/DRF uygulamaları (her biri 19 dosya, fixture'lar dahil) |
| `nihai-kume/uygulama_*/gereksinim.md` | Gereksinim belgesi |
| `nihai-kume/uygulama_*/reference.json` | Ürüne verilen referans (kusur etiketi içermez) |
| `nihai-kume/uygulama_*/ground_truth.json` | Etiketler; yalnızca puanlamada okundu, ürüne verilmedi |
| `nihai-kume/kontrol-raporu.md` | Küme kontrol raporu |
| `nihai-kume/muhafiz/` | Muhafız belgeleri: inceleme, kanıtlar, kusur listesi, protokol değişikliği, sapma kaydı, yöntem notu, etiket ikinci okuma raporu, kalite kontrol betikleri (`qa/`) |

## Bütünlük

- Her dosyanın SHA-256 özeti, koşudan önce commit'lenen [`nihai-kume-hash.json`](nihai-kume-hash.json) (`cfa8fa4`)
  ile **birebir** aynıdır: 88/88.
- Dosyalar bayt bayt korunur. Kök `.gitattributes` bu klasörde satır sonu dönüşümünü kapatır.
- Denetim komutu: `python experiments/final_eval/kume.py dogrula docs/evaluation/h10-02 docs/evaluation/h10-02/nihai-kume-hash.json <rapor>.json`

## Gizlilik

- Arşiv parolası yoktur ve hiçbir dosyada yazılı değildir.
- Fixture'lardaki kullanıcılar, e-postalar (`ornek.test`), deneme parolası ve `SECRET_KEY` değerleri sentetiktir.
- Gerçek API anahtarı ve kişisel veri yoktur. Dosyalar mühürle eşleşmek için değiştirilmedi.

## Değişmeyenler

Bu ekleme aşağıdakilerin hiçbirini değiştirmez:

- dondurma commit'i `c7d1a0b` (`v1.0-rc1`);
- mühür `nihai-kume-hash.json`;
- şifreli arşiv `nihai-kume.7z`;
- dondurma manifesti `nihai-kosu-manifest.json`;
- nihai koşunun ham sonuçları.
