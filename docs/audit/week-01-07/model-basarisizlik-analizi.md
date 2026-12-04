# Model Başarısızlık Analizi (ara sonuç)

Kaynak: H7-05 son ölçümü `docs/integration/h7-05/evidence/h703-post/` (`cec3124`), eşleştirilmiş 34 vaka,
Ollama `qwen2.5-coder:1.5b`.

## Dağılım
| Yöntem | Başarısız | Doğrulanamadı (yürütülmedi) | Yürütmede ERROR |
|---|---|---|---|
| DIRECT_LLM | 18 | 11 | 7 |
| HYBRID | 7 | 0 (kural tabanlıyla değiştirildi) | 7 |

## URL parametresine göre
| Rota | PASS/doğru FAIL | Doğrulanamadı | ERROR |
|---|---|---|---|
| `pk` var | 14 | 7 | 0 |
| `pk` yok (koleksiyon / pk'sız eylem) | 0 | 4 | 7 |

## M-01 — İstem şablonu pk'sız rotalarda geçersiz `reverse` talimatı üretiyor
- **Doğrulanan:** `agent/test_generation/llm/prompt.py` şablonu `pk=None` iken
  `reverse("<ad>", kwargs={"pk": None})` metnini aynen render ediyor ("pk varsa ..., yoksa ..." cümlesiyle).
  Bu çağrı Django'da `NoReverseMatch` verir (yerelde yeniden üretildi). Ürün aynı şablonu kullanır
  (`backend/core/generation/engines.py`).
- **Hipotez (kanıtlanmadı):** 7 ERROR'ın tamamı bu talimattan kaynaklanıyor. Üretilen kaynak kod ve hata özeti
  kayıtlarda bulunmadığı için kesinleştirilemedi.
- **Doğrulama:** küçük geliştirme alt kümesinde üretilen kodu ve hata metnini kaydeden tek seferlik CI koşusu;
  ardından şablonu koşullu hale getirip aynı alt kümede yeniden ölçüm.

## M-02 — Kanıt boşluğu: LLM kaynak kodu, doğrulama gerekçesi ve ERROR özeti saklanmıyor
11 "doğrulanamadı" vakasının nedeni (statik referans uyumu `PARTIAL`) kayıtlardan belirlenemiyor.

## M-03 — İstemde örnek uygulamaya özgü ifadeler
"kullanıcı ve makale fixture'larını yükler" gibi ifadeler başka projeler için yanlıştır. Etkisi ölçülmedi.

## Henüz yapılmadı
Başarısız vakaların aşama bazında kesin sınıflandırması (M-02 giderilmeden mümkün değil); model/istem karşılaştırma
deneyleri; 6 başarısız H7-03 senaryosu ve diğer yöntem dışı alanlar.
