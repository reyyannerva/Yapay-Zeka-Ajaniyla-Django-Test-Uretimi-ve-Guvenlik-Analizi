# H7-05 — Test Yürütme ve Güvenlik Entegrasyon Hatalarının Giderilmesi (Issue #56)

H7-01, H7-02 ve H7-03'te kaydedilen MVP hatalarının (H703-D01…D09 ve dört devir maddesi) yeniden üretimi, kök
neden analizi, düzeltilmesi ve regresyon doğrulaması.

## Özet

- **Düzeltilen:** D01–D09; JWT refresh rotasyon yarışı; demo fixture `created_at` (demo v2); ilerleme/özet
  senkronu. Yeniden ölçümde bulunan üç sorun daha düzeltildi (R1-a sahte VERIFIED bulgu, R1-b, R1-c).
- **Kısmi:** Sonuç protokolü güven sınırı. Çıkış kodu ↔ sonuç tutarlılığı eklendi; mimari çözüm **#114**
  (Orta, Hafta 9). MVP teslim engeli değildir.
- **Dondurulmuş H7-03 kümesi:** 60/89 (%67,42) → **83/89 (%93,26)**. 23 senaryo düzeldi, **hiçbiri gerilemedi**.
  Sahte güvenlik bulgusu yok (SEC-07: TP=3, FP=0, FN=0).
- **Eşleştirilmiş yöntem alt kümesi (34):** RULE_BASED 32→34, DIRECT_LLM 16→16, HYBRID 16→27.
- **CI:** backend 1075 geçti; frontend 40/40 dosya; E2E 13+8+21+30 PASS; gerçek Ollama 22 PASS; H6 betikleri
  CI'da ilk kez (yalnız 2 kasıtlı davranış değişikliği).

## Belgeler

| Belge | İçerik |
|---|---|
| [hata-kayitlari.md](hata-kayitlari.md) | Önem ve durumuyla hata kayıtları |
| [kok-neden-analizi.md](kok-neden-analizi.md) | Her kayıt için kök neden, düzeltme ve regresyon testi |
| [duzeltme-karsilastirmasi.md](duzeltme-karsilastirmasi.md) | H7-03 öncesi/sonrası, senaryo ve yöntem düzeyinde |
| [test-sonuclari.md](test-sonuclari.md) | CI sonuçları, ara turlardaki başarısızlıklar, demo v2 dağılımı, mühürlü küme |
| [izlenebilirlik.md](izlenebilirlik.md) | 20 görev, 11 kabul kriteri, 7 ister |
| [devir-notlari.md](devir-notlari.md) | H7-04 (#55), H7-06 (#57) aktarımı ve denetim birikimi (A1–A7) |
| [evidence/](evidence/) | Yeniden ölçüm ham verisi ve puanları (r1, son), CI kanıt kopyaları, bütünlük kayıtları |

## Kapsam ve korunan sınırlar

- Hedef projeler, H7-03 donmuş fixture/beklentileri, bağımsız referanslar ve ground truth değiştirilmedi.
  Mühürlü H3-03 kümesi açılmadı; yalnızca hash ile doğrulandı (önce/sonra ok).
- H7-03 sonuç dosyaları değişmedi; H7-05 ölçümleri ayrı klasördedir. v1.0/v1.1/v1.2 ayrımı korunur.
- Sandbox kısıtları (ağ yok, ayrıcalıksız, Docker soketi yok, container'a gizli anahtar verilmez) gevşetilmedi.
- Eski testler yalnızca D01/D04/D05/OWN-01/JWT ile **kasıtlı** değişen davranış için güncellendi. Her
  değişikliğin gerekçesi test içinde yazılıdır; güvenlik amacı korunmuş, bazı denetimler sıkılaştırılmıştır.

## Yeniden üretim

```bash
# Backend (PostgreSQL gerekir)
cd backend && python -m pytest -q core/tests/test_h7_05_regressions.py
# H7-03 yeniden ölçümünün puanlanması (ham veri bu klasörde)
H703_RAW=docs/integration/h7-05/evidence/h703-post/raw H703_OUTD=/tmp/h705 \
  python experiments/h7_03_surprise_inputs/scripts/score.py
# Mühürlü küme bütünlüğü (içerik açılmaz)
python experiments/h7_03_surprise_inputs/scripts/freeze.py sealed
```
