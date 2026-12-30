# PA-01 — Nihai Küme Protokolü Değişiklik Kaydı (#73)

| Alan | Değer |
|---|---|
| İlgili belgeler | [nihai-kume-protokolu.md](nihai-kume-protokolu.md) (H10-02 güncellemesi dahil), [küme hazırlama kılavuzu, sürüm 2](../../evaluation/h10-02/kume-hazirlama-kilavuzu.md), [metrik tanımları](../../evaluation/h10-02/metrik-tanimlari.md) |
| Karar tarihi | 2026-12-30 |
| Onay | Ekip (Reyyan Erva Gökkaya, Merve Çaloğlu). Kayıt, Reyyan'ın bildirdiği ekip kararına dayanır. Merve'nin onayı bu kaydın PR incelemesinde görünür |
| Kayıt commit'i | Bu dosyanın `main`'e girdiği commit |

Bu kayıt protokol ve kılavuz metinlerini **değiştirmez**. Onlardan ayrılan noktaları ve gerekçelerini tek yerde
toplar. Çelişki durumunda öncelik sırası şöyledir:

1. metrik tanımları (ölçüm);
2. küme hazırlama kılavuzu (küme biçimi);
3. bu kayıt (sapmalar);
4. protokol.

## 1. Sapmalar ve kararlar

| # | Protokol / issue | Uygulanan | Gerekçe ve telafi |
|---|---|---|---|
| 1 | Protokol §2: muhafız, istem ve doğrulayıcı üzerinde çalışmamış olmalı | Muhafız Reyyan'dır. İki öğrenci de geliştirmeye katıldığı için bu şart sağlanamıyor | Telafi önlemleri: (A) küme hazırlığı ve mühür dondurmadan önce yapılır, koşu dondurmadan sonra; (B) kotalar küme yazılmadan önce kılavuz §2'de kayıtlıdır; (D) muhafız davranış yoklaması yapar (kılavuz §6); geliştirme bağlamı olmayan ayrı bir yapay zekâ oturumu kullanılır (kılavuz §1); kişi düzeyinde körleme olmadığı makalenin geçerlilik tehditlerinde yazılır |
| 2 | #73 gövdesi: küme boyutu 30–40 | **45 senaryo** (3 uygulama × 15) | Protokol §3'teki 40–60 aralığındadır ve kılavuz §2 bunu zaten kaydetmiştir. Sapma yalnızca #73 gövdesindeki ara değere göredir |
| 3 | #73 gövdesi (C): kör çift insan etiketlemesi ve Cohen κ | **Yapay zekâ destekli etiket doğrulaması** (ekip onayı) | İki kişilik ekipte kör çapraz etiketleme için gereken bağımsız ikinci etiketleyici yok. Doğrulama süreci, sonuçları ve uyuşmazlıklar muhafızın sapma kaydına (kılavuz §7.1) yazılır ve makalede raporlanır. İnsan çapraz kontrolü (Merve, örneklemin en az %25'i, dondurmadan sonra ve koşudan önce) korunur. Kararın ölçümle ilgili kanonik ifadesi [metrik tanımları §1 ve §8](../../evaluation/h10-02/metrik-tanimlari.md)'dedir |
| 4 | #73 gövdesi (E): üçüncü kişi örneklem incelemesi | Uygun kişi yoksa yapılmaz | Yapılmazsa sınırlılık olarak yazılır (#73 kabul kriteri) |
| 5 | Protokol §5–§7: puanlayıcı, paydalar, istatistik yöntemi | Metrik tanımlarındaki ön kayıt geçerlidir | Merve'nin H10-02 güncellemesiyle protokole işlendi ([metrik tanımları §8](../../evaluation/h10-02/metrik-tanimlari.md)). Bu kayıt onu tekrarlamaz |
| 6 | Model ve tekrar | Qwen2.5-Coder 3B ve 1.5B (yerel Ollama, ücretsiz); LLM yöntemleri 3 tekrar; mevcut yöntem karşılaştırmaları korunur | Ekip kararı. Kanonik kayıt [MODEL_SELECTION_DECISION.md](MODEL_SELECTION_DECISION.md) ve metrik tanımları §1'dedir (#71). Model kimliği ve digest'i dondurma manifestine yazılır |
| 7 | #73 gövdesi: PyGoat ayrılmış modülleri | İsteğe bağlı ikincil kol | Koşulmazsa sınırlılık olarak yazılır |
| 8 | #73 kabul kriteri: PA-01, küme oluşturulmadan önce commit'lenmiş | Küme hazırlığı 2026-12-30'da başladı. Bu kayıt hazırlık sürerken, mühür ve dondurmadan önce commit'leniyor | Kararlar küme hazırlığından önce sözlü olarak alındı ve küme hazırlığından önce kılavuz sürüm 1'de (`d452054`, 2026-12-30 15:59 +03:00) kayıtlıydı (45 senaryo, kotalar). Kayıt gecikmesi sapma olarak raporlanır |

## 2. Değişmeyenler

- Kotalar, dosya biçimleri ve hazırlama sırası (kılavuz §2–§6).
- Mühür kuralları: hash, dondurmadan önce yayımlanır. Koşudan sonra etiket değişmez (kılavuz §7). Commit adımları:
  [muhur-commit-adimlari.md](../../kilavuz/muhur-commit-adimlari.md).
- Tek koşu kuralı: yeniden koşu yalnızca altyapı hatasında yapılır (kılavuz §7.1).
- Geliştirme sonuçları (H3–H9) nihai sonuçlarla birleştirilmez.
