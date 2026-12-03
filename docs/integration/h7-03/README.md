# H7-03 — Sürpriz Girdi Testleri ve MVP Dayanıklılık Değerlendirmesi (Issue #54)

**Durum: değerlendirme tamamlandı.**

- v1.0 (birincil) sonucu: 90 benzersiz senaryo → **60 SUCCESS, 29 FAILURE, 0 BLOCKED, 1 NOT_APPLICABLE**. Değerlendirilen başarı oranı **%67,42**, uygulanabilir kapsam %100.
- Sistemin en önemli kusurları (D01, D02) bu değerlendirmeyle bulundu ve H7-05'e (#56) devredildi.
- Nihai koşu: [47174330029](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47174330029) (`0a479da`).
- Dondurma: `70146d4` (v1.0), `1b2b1de` (v1.1 eki), `3b74fae` (v1.2 eki).

| Belge | İçerik |
|---|---|
| [degerlendirme-raporu.md](degerlendirme-raporu.md) | Kısa akademik rapor (20 bölüm) |
| [test-sonuclari.md](test-sonuclari.md) | Koşular, metrikler, yöntem karşılaştırması, AST, güvenlik, sandbox, bütünlük |
| [hata-kayitlari.md](hata-kayitlari.md) | Ürün kusurları D01–D09, düzenek hataları H-01…06, kurgu düzeltmeleri C-01/C-02 |
| [izlenebilirlik.md](izlenebilirlik.md) | 19 madde, 10 kabul kriteri, 7 ister |
| [devir-notlari.md](devir-notlari.md) | H7-05 devri, önceki devir maddeleri |
| [evidence/ekran-goruntuleri/](evidence/ekran-goruntuleri/) | Gerçek koşudan arayüz görüntüleri |

Veri kümesi, düzenek ve ham gözlemler: [`experiments/h7_03_surprise_inputs/`](../../../experiments/h7_03_surprise_inputs/)

| Yol | İçerik |
|---|---|
| `scenario_manifest.json` | 90 senaryo, dondurulmuş beklentiler |
| `evaluation/results.csv`, `results.json` | Beklenen/gözlenen tablosu |
| `evaluation/metrics.json`, `method_comparison.csv`, `figures/` | Metrikler, yöntem karşılaştırması, grafikler |
| `evaluation/raw/` | Üç tam koşunun değiştirilmemiş ham gözlemleri |
| `v1_1/`, `v1_2/` | Sürümlü ekler (ayrı raporlanır) |

Bu, yeni kurulmuş kontrollü bir dayanıklılık değerlendirmesidir. Bağımsız bir dış benchmark değildir ve evrensel
Django/DRF uyumluluğu kanıtı olarak sunulmaz.
