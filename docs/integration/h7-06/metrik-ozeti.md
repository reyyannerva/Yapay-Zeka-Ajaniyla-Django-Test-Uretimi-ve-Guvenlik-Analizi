# Metrik Özeti (H7-06)

Kanonik kaynaklar: [H7-04 metrik-hedefleri.md](../h7-04/metrik-hedefleri.md) (tanımlar ve ölçüm sınıfları),
[H7-05 duzeltme-karsilastirmasi.md](../h7-05/duzeltme-karsilastirmasi.md). Bu dosya demo anlatımı için özettir;
değerler kaynaklarla aynıdır.

## 1. Sürpriz girdi değerlendirmesi (H7-03) ve düzeltme sonrası (H7-05)

| | H7-03 v1.0 birincil | H7-05 sonrası (aynı dondurulmuş küme) |
|---|---|---|
| Kaynak | `0a479da`, [47174330029](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47174330029) | `cec3124`, [47303947131](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47303947131) |
| Senaryolar | 90 planlı · 89 değerlendirilen · 1 uygulanamaz · 0 engellenen; uygulanabilir kapsam %100; 4 yeni proje ailesi | Aynı |
| Başarı | 60 / 89 (%67,42); 29 başarısız | 83 / 89 (%93,26); 6 başarısız |
| Değişim | — | 23 senaryo düzeldi, **0 gerileme** |
| Ürün kusurları | 9 (H703-D01…D09) | D01–D09 düzeltildi; sonuç protokolü güven sınırı kısmi (#114) |
| Güvenlik (etiketli alt küme, bulgu düzeyi, n=8) | P 1,00 · R 0,50 · F1 0,667 | P 1,00 · R 1,00 · F1 1,00 |
| Eşleştirilmiş yöntem karşılaştırması (34 vaka) | RB 32 · LLM 16 · HYBRID 16 | RB 34 · LLM 16 · HYBRID 27 |

- H7-03'ün ayrıca raporlanan v1.1 yorumu (%69,66) ve v1.2 kontrollü sandbox ölçümü (9/9) birincil sonuçtan
  ayrıdır.
- **DIRECT_LLM değişmedi** (16/34; Ollama `qwen2.5-coder:1.5b`). Hibrit iyileşme LLM kalitesinden değil, yürütülemeyen
  adayların kural tabanlı eşdeğerle değiştirilmesinden (D08) gelir.
- Sürpriz girdiler, geliştirme fixture'larında görünmeyen kusurları ortaya çıkardı. Örnekler: fonksiyon view
  projelerinde test üretilmemesi (D01) ve proje referansından güvenlik bulgusu çıkmaması (D02).

**Kalan 6 başarısızlık:**
- RDV-03…06: modelsiz uçta sahiplik belirlenemiyor; tahmin yerine gerekçeli atlanıyor.
- AST-C: DRF router kökü fazladan görünüyor.
- INV-15: donmuş beklenti D02 öncesi varsayıma dayanıyor.

## 2. Bilimsel hedefler

| Hedef | Tanım (README) | Mevcut ölçüm | Durum |
|---|---|---|---|
| Güvenlik tespiti F1 ≥ 0,80 | Etiketli güvenlik senaryolarında senaryo düzeyi | H3-06 (MVP öncesi baseline, bağımsız H3-03 kümesi, n=18, 3 pozitif): **0,80**. H5-05 geliştirme Katman B: 1,00. H6 genişletme (48 senaryo, geliştirme + Katman C testi): RB 0,909, LLM/hibrit 1,000 (n=8) | Nihai bağımsız değerlendirme **yapılmadı** |
| İlk geçişte çalıştırılabilirlik ≥ %70 | Düzeltme olmadan anlamlı sonuç üreten test oranı | H3-06: %100 (18/18). H5-05: %100. MVP'de (H7-03/H7-05) onarım öncesi/sonrası ayrımı yapılmadığından **aynı protokolle ölçülmedi** | Nihai bağımsız değerlendirme **yapılmadı** |
| Mutasyon skoru ≥ %50 (README) | — | Hiç ölçülmedi | Açık (H9-06 kararı) |

**Karıştırılmaması gerekenler:** AST uç keşfi F1'i, bulgu düzeyi F1 (H7-03/H7-05), senaryo başarı oranı, pytest
PASS oranı ve düzeltme sonrası çalıştırılabilirlik bu hedeflerin yerine kullanılamaz.

**Değerlendirme kümesi:** H3-03 kümesinin hash'i değişmedi (önce/sonra ok). Ancak küme H3-04/H3-05'te üretici
girdisi, H3-06'da değerlendirme olarak kullanıldı ve içeriği depoda açıktır. Bu yüzden temiz bir saklanan küme
değildir. Nihai değerlendirme için ekip kararıyla, daha önce ifşa edilmemiş bir küme belirlenmelidir (H9-06 #69,
H10-02 #71).
