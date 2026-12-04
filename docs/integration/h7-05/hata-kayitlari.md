# H7-05 Hata Kayıtları (Issue #56)

Kaynak: H7-03 hata kayıtları (`docs/integration/h7-03/hata-kayitlari.md`, D01–D09) ve önceki devir notları
(H7-01 §3.1, H7-02 §1–2). Ayrıntılı kök neden ve düzeltme: [kok-neden-analizi.md](kok-neden-analizi.md).
Doğrulama kanıtı: [test-sonuclari.md](test-sonuclari.md), [duzeltme-karsilastirmasi.md](duzeltme-karsilastirmasi.md).

| Kayıt | Önem | Bileşen | Durum | Doğrulama |
|---|---|---|---|---|
| H703-D01 Modelsiz/fixture'sız projede üretim düşer | Yüksek | AST özeti, üretim girdisi | **Düzeltildi** | Regresyon testleri + H7-03 yeniden ölçüm |
| H703-D02 Proje referansından davranışsal bulgu yok | Yüksek | Üretim motoru (güvenlik bayrağı) | **Düzeltildi** | Regresyon testleri + H7-03 yeniden ölçüm |
| H703-D03 `SECURE_SSL_REDIRECT` → 301 FAIL | Orta | Sandbox test istemcisi | **Düzeltildi** | Regresyon testi + H7-03 yeniden ölçüm (INV-15) |
| H703-D04 Modelsiz APIView / Django view desteklenmez | Orta | AST özeti, planlayıcı | **Düzeltildi** | Regresyon testi + H3-04 korunum testi |
| H703-D05 Düz Django fonksiyon view'ı kaybolur | Düşük | AST rotaları | **Düzeltildi** | Regresyon testi + H7-03 AST-A |
| H703-D06 Fixture hatası TEST_CODE'a atfedilir | Düşük | Sandbox pytest eklentisi | **Düzeltildi** | Regresyon testi + H7-03 INV-13 |
| H703-D07 Boş planda yanıltıcı `REFERENCE_INVALID` | Düşük | Üretim girdisi / arayüz ipucu | **Düzeltildi** | Regresyon testi (parametrik) |
| H703-D08 Hibritte UNVERIFIABLE ne yürütülür ne değiştirilir | Orta | Hibrit politika | **Düzeltildi** | Regresyon testi + H7-03 llm işi |
| H703-D09 `?project=` filtresi uygulanmaz | Düşük | REST API | **Düzeltildi** | Regresyon testi (iki kullanıcı, 400) |
| Devir: JWT refresh rotasyon yarışı | Orta | Kimlik doğrulama | **Düzeltildi** | Regresyon testleri + tarayıcı E2E `JWT-RACE` |
| Devir: demo fixture `created_at` | Orta | Demo verisi | **Düzeltildi (v2)** | Gerçek Docker E2E `H702D-10` |
| Devir: ilerleme/liste senkronu | Düşük | Frontend | **Düzeltildi** | Vitest regresyonu |
| Devir: sonuç protokolü güven sınırı | Orta | Sandbox protokolü | **Kısmi** — çıkış kodu ↔ sonuç tutarlılığı eklendi; mimari çözüm **#114** | Parametrik regresyon testi |

"Düzeltildi" durumu yalnızca CI'daki regresyon testleri ve ilgili uçtan uca ölçüm geçtiğinde geçerlidir; kesin
sonuçlar [test-sonuclari.md](test-sonuclari.md) dosyasındadır.

## H7-05 sırasında bulunan yan etkiler

| Konu | Açıklama | Çözüm |
|---|---|---|
| H3-04 donmuş örnek EX-13 | D04 için Django view desteği ilk sürümde koşulsuzdu; H3-04'ün elle yazılmış özetinde `EX-13 → UNSUPPORTED_VIEW` beklentisi bozuldu. | Destek yalnızca AST'den türetilmiş özetlerde (`ast_integration=true`) açık; H3-04 baseline'ı değişmeden yeniden üretilebilir. |
| H7-02 sahte yürütücü çıkış kodları | Yeni çıkış kodu ↔ sonuç denetimi, test yardımcısındaki gerçek dışı sabit `exit_code=0` değerlerini reddetti. | `h7_02_helpers` çıkış kodunu, pytest'in gerçek davranışı gibi oturum sonu durumundan türetir. Gerçek Docker testleri etkilenmez. |
| **R1-a: Sahte VERIFIED bulgu (Yüksek)** | Ara ölçümde (r1) modelsiz nesne ucunda tahmin edilen aktör, RDV-03/04-USER için sahte `AUTHZ_FUNCTION_ACCESS` bulgusu üretti. | Sahiplik belirlenemeyen `user`/`owner` vakaları gerekçeli atlanır; regresyon testi eklendi ([kok-neden-analizi.md](kok-neden-analizi.md), R1-a). |
| R1-b: INV-12 atlama nedeni | Kullanıcı fixture'ı yokken bazı vakalar `MISSING_SCENARIO_DATA` ile raporlanıyordu. | Önce `MISSING_FIXTURE_USER` denetlenir. |
| R1-c: OWN-01 yabancı filtre | Başkasının kaydıyla filtre 200 + boş liste dönüyordu. | 404 (ayrıntı uçlarıyla tutarlı). |
| Hafta 6 `REFERENCE_INVALID` kuralı | D07 eşlemesi yalnız `MISSING_SCENARIO_DATA` içeren boş planı fixture eksikliği sayıyordu. | Hafta 6 kararı korunur: `REFERENCE_INVALID`. |
| H6-06 E-12 / H6-07 A-10 betik denetimleri | Tarihsel betikler D01'in eski (hatalı) davranışını sabitler. | Betikler değiştirilmedi; CI sarmalayıcısı (`e2e/h7-05/run_h6_scripts.py`) yalnızca bu iki denetimde yeni davranışın beklenen biçimini doğrular. |
