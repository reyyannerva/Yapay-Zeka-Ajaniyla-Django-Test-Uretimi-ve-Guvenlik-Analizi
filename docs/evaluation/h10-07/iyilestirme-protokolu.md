# H10-07 — Sonradan iyileştirme değerlendirmesi: önceden sabitlenen protokol

Bu belge koşudan **önce** commit edilmiştir. Koşu, bu belgeyi içeren commit'ten (veya sonrasında yalnızca belge
değiştiren bir commit'ten) başlatılır. Koşunun kullandığı commit, her koşu kanıtında (`diagnostic.json`) ve
`kosu.txt` dosyasında kayıtlıdır.

## 1. Amaç ve statü

- Amaç: v1.0-rc1'den sonra yapılan teknik düzeltmelerin (B1–B6, referans kapsam denetimi; bkz. `README.md`) aynı
  deney düzeneğindeki etkisini ölçmek.
- Statü: **bağımsız değildir.** Nihai küme koşudan sonra açılmıştır (protokol §8). Kök neden analizi ve
  düzeltmelerin doğrulaması aynı kümeyle yapılmıştır. Bu yüzden sonuçlar iyimser yanlıdır.
- Makaledeki önceden kayıtlı sonuçlar (koşu 52833939609, v1.0-rc1, `c7d1a0b`) değişmez ve bu koşunun sonuçlarıyla
  değiştirilmez. Bu koşu yalnızca "sonradan yapılan teknik iyileştirme değerlendirmesi" olarak raporlanır.

## 2. Sabit tutulanlar (önceki deneyle aynı)

| Öğe | Değer | Kaynak |
|---|---|---|
| Küme | 3 uygulama, 45 senaryo, 88 dosya; mühre birebir doğrulanır | `docs/evaluation/h10-02/nihai-kume-hash.json` |
| Modeller | qwen2.5-coder:3b, qwen2.5-coder:1.5b (Ollama 0.9.0, yerel) | `nihai-kosu-manifest.json` |
| Tekrar | LLM yöntemleri 3, kural tabanlı 1 | aynı |
| Yöntemler | rule-based, direct-v2, direct-v2-scientific, scaffold-v5r, hybrid-v2 | aynı |
| Sağlayıcı ayarları | sıcaklık 0,0; max_tokens 1500; istek zaman aşımı 600 sn | aynı |
| Metrikler ve puanlayıcı | `experiments/final_eval/final_stats.py`, `score_final.py`; tanımlar `metrik-tanimlari.md` | aynı |
| Karar tekrarı | 1. tekrar; ortalama ve aralık ayrıca | aynı |
| Ortam | GitHub Actions ubuntu-24.04, gerçek Docker sandbox | `.github/workflows/h10-02-nihai-kosu.yml`, `mod=iyilestirme` |

Değişen tek şey ürün kodudur: düzeltme dalı `fix/h10-07-v1-teknik-duzeltmeler`.

İş akışına yalnızca `iyilestirme` modu eklendi. Bu mod açık kümeyi depodan okuyor, mühre birebir doğruluyor ve
sonucu `post_fix` türüyle kaydediyor. `nihai` ve `deneme` modlarının adımları değişmedi. Puanlayıcıya yalnızca
`post_fix` başlığı eklendi; metrik hesapları aynı.

Ücretli API kullanılmaz. Bütün LLM çağrıları koşucuda yerel Ollama'ya gider.

## 3. Raporlanacak metrikler

Birincil karşılaştırma, `final_stats.py` çıktısının önceki koşuyla aynı alanlarıdır. Her model × yöntem × tekrar
için:

1. Güvenlik tespiti, türden bağımsız: TP, FP, FN, TN, denenmemiş, F1 ve %95 GA.
2. Güvenlik tespiti, tür eşleşmeli: F1 ve tür doğruluğu.
3. Doğru sonuç: doğru/45 ve %95 GA.
4. İlk geçiş: ham ve aktör düzeltmeli; planlanan, üretilen, yedek test, gerekçesiz eksik.
5. McNemar çiftleri, puanlayıcının ürettiği biçimde.

İkincil (keşifsel) analizler, önceki koşuya uygulanan betiklerle aynı tanımla iki koşuya da uygulanır:

6. Kapsam duyarlılığı. Denenmemiş zafiyetli birimler FN sayılır; F1 yeniden hesaplanır.
7. Senaryo düzeyinde değişim. 45 senaryo için önce/sonra doğru sonuç geçişleri listelenir (doğruya dönen,
   yanlışa dönen, değişmeyen).
8. Uç nokta/işlem kapsamı. Referans kapsam denetiminin raporu (kuralı olmayan AST işlemleri) ayrıca verilir.

## 4. Yorum kuralları

- Önceki ve sonraki sonuçlar aynı tabloda gösterilebilir. Sütunlar "rc1 (bağımsız, önceden kayıtlı)" ve
  "v1 düzeltmeli (bağımsız değil)" diye etiketlenir.
- Fark bir **iyileştirme kanıtı** değil, **düzeltmelerin bu kümede amaçlanan etkiyi gösterip göstermediğinin
  kontrolüdür**. Genellenebilirlik iddiası kurulmaz.
- Olumsuz sonuçlar (düşüş, yeni FP, yeni hata türü, tekrarlar arası oynaklık) eksiksiz raporlanır.
- LLM katkısına ilişkin yorum önceki ilkeyle aynıdır. Önceden kayıtlı deneylerde LLM üstünlüğü gösterilmedi; bu koşu
  o sonucu değiştirmez.
- Koşu altyapı hatasıyla eksik kalırsa eksik işler yeniden denenir ve kayda geçirilir. Eksik iş varken birleştirilmiş
  sonuç "tam" diye sunulmaz.
