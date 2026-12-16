# Model Başarısızlık Analizi

Model: Ollama 0.9.0 `qwen2.5-coder:1.5b`, sıcaklık 0, `max_tokens` 1500 (ürün varsayılanı). Fixture/referans:
H7-03 `destek_api`, `ekipman_api` (34 eşleştirilmiş vaka) ve `experiments/audit_llm_diag` `rota_api` (4 vaka:
slug, çoklu parametre, namespace; yalnız teşhis, 34'e katılmaz). Bunlar **geliştirme verisidir**.

## 1. Tarihsel temel ve sayı mutabakatı (H7-05, `cec3124`)

34 vaka = 13 PASS + 1 beklenen FAIL + 2 beklenen atlama (doğru; DST-03-OWNER, EKP-03-OWNER) → **16 doğru**;
11 doğrulanamadı + 7 ERROR → 18 başarısız. "pk'lı 14 doğru" sayımı 2 atlamayı içermiyordu (ikisi de pk'lı rota).

## 2. Teşhis koşuları (aynı model ve ayarlar, gerçek ürün yolu ve Docker)

| Koşu | Commit | İstem | 34 doğru | İlk geçiş (36) | NoReverseMatch | PASS/FAIL/ERROR/yürütülmedi |
|---|---|---|---|---|---|---|
| Öncesi ([47394457018](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47394457018)) | `3014d9c` | pytest_v1 | **16** | 14/36 | 9 | 13/1/10/12 |
| Ara ([47397331059](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47397331059)) | `1cf51aa` | v2 (kimlik satırı talimat cümlesi) | 20 | 29/36 | 0 | 19/10/4/3 |
| Sonrası ([47400851466](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47400851466)) | `cfd938d` | v2 (kimlik satırı kod) | **26** | 30/36 | 0 | 25/5/4/2 |

Token: öncesi 24 391 istem / 4 813 yanıt; sonrası 25 657 / 4 684. Toplam gecikme 470 s → 653 s (CI koşucusu
değişkenliği ayrıştırılmadı). Öncesi koşu H7-05'in 16/34 sonucunu birebir yineledi.
Eşleştirilmiş 32 üretimde ilk geçiş çalıştırılabilirlik: 14/32 (%43,8) → 26/32 (%81,3), **geliştirme verisinde**;
düzeltme aynı veride tasarlandığı için bağımsız sonuç değildir. Ara koşu, v2'nin ilk biçiminde modelin kimlik
satırını atladığı bir gerileme gösterdi ve düzeltildi. Artefaktlar 30 gün saklanır (kaynak kod, ham yanıt, istem,
doğrulama gerekçesi, hata metni).

## 3. Doğrulanan kök nedenler
1. **pk'sız rotada geçersiz `reverse` talimatı** (öncesi 9 NoReverseMatch; yanlış parametre adları dahil). Düzeltildi.
2. **Beklenen davranış metni tüm rolleri anlatıyor:** model tek testte başka rollerin durum kodlarını da assert
   ediyor ve olmayan kullanıcı uyduruyor ("sahibi"). Doğrulayıcı bunları doğru biçimde eliyor. Açık (F-003); v2'de
   kısmen azaldı (12 → 2 doğrulanamadı), metin değiştirilmedi.

## 4. Sonrası kalan 8 hata (34 içinde)
| Neden | Vakalar |
|---|---|
| `response = ` ataması atlanmış (NameError) | DST-05-OWNER, DST-05-USER, DST-09-USER, EKP-05-USER |
| Kimlik satırı atlanmış (401) | EKP-01-USER, EKP-06-USER |
| Birden çok rolün assert'i / assert yok (doğrulanamadı) | DST-05-ANONYMOUS, EKP-05-OWNER |

Hepsi model çıktısı kaynaklı; istem biçimi (talimat yorumları modeli şaşırtıyor) ile model kapasitesi henüz
ayrıştırılmadı. **Gerileme:** DST-09-USER öncesinde PASS, sonrasında NameError. `rota_api` ROT-01-USER (34 dışı)
403 aldı; kimlik satırı atlanmış.

## 5. Yapılmayanlar
Hibrit yöntem düzeltme sonrası yeniden ölçülmedi. Daha güçlü model taraması yapılmadı. Tarihsel koşuların kaynak
kodu mevcut değildir.
