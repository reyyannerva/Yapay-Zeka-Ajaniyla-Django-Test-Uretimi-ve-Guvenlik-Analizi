# H7-05 Devir Notları (Issue #56)

## 1. H7-04 (#55) — İster gerçekleşme tablosuna aktarılacaklar

| İster | H7-05 katkısı | Kanıt |
|---|---|---|
| İST-07 İzole yürütme ve test bazında sonuçlar | Django view'larında oturum girişi (`force_login`), HTTPS yönlendiren hedeflerde doğru istemci, çıkış kodu ↔ sonuç tutarlılığı, fixture hatası kökeni `TARGET_APP` | `test_d03_*`, `test_d06_*`, `test_trust_exit_code_*`, H7-03 INV-13/INV-15 |
| İST-08 Bulgular: sınıf, önem, kanıt, öneri | Proje referansından davranışsal bulgu (API1/API2/API5); aktör tahmin edilmeyerek sahte VERIFIED bulgu önlendi | `test_d02_*`, `test_modelless_object_endpoint_never_guesses_owner_or_non_owner`, H7-03 SEC-07 |
| İST-10 Gizli değer sızıntısı yok | Yabancı proje/analiz filtresi 404 (varlık bilgisi sızmaz); JWT toleransı kara listedeki oturumu diriltmez | `test_d09_*`, `test_jwt_*`, H7-03 OWN-01 |
| İST-12 Celery / AnalysisRun durumları | Boş planda gerçek hata kodu (`NO_APPLICABLE_CASES`, `FIXTURE_DATA_MISSING`, `REFERENCE_INVALID`) | `test_d07_*` |
| İST-13 Ekranlar gerçek API verisiyle | Sonuç sayfası özeti başlıkla aynı anlık görüntüden; JWT yarışında oturum düşmez | Vitest regresyonu, E2E `JWT-RACE` |
| İST-15 Değerlendirme | Dondurulmuş H7-03 kümesinin H7-05 sonrası yeniden ölçümü (H7-03 sonuçları değiştirilmeden) | [duzeltme-karsilastirmasi.md](duzeltme-karsilastirmasi.md) |
| İST-16 Sandbox güvenliği | Kısıtlar gevşetilmedi; güven sınırı kısmen sıkılaştırıldı, mimari çözüm #114 | `test_trust_exit_code_*`, gerçek Docker CI |

**H7-04 için not:** H7-03'te "kısmi" görünen İST-07/İST-08 maddeleri (fonksiyon view projeleri, proje referansından
güvenlik bulgusu) bu çalışmadan sonra "gerçek" olarak işaretlenebilir. Ancak kalan sınırlılıklar da tabloya
yazılmalıdır (§3).

## 2. H7-06 (#57) — MVP doğrulama sürecine aktarılacaklar

- **Demo verisi:** H7-06 demosu `docs/demo/h7-05/demo-verileri/` (v2) ile yapılmalıdır. H5-06 sürümü sandbox'ta
  fixture hatası verir (tarihsel kayıt olarak korunur).
- **Doğrulama sırası:** `mvp-integration` (backend + frontend + gerçek Docker E2E + H6 betikleri),
  `h7-01-real-llm` (gerçek Ollama), `h7-03-surprise-evaluation` (dondurulmuş küme).
- **Beklenen davranış değişiklikleri** (H7-06 senaryolarında "hata" sayılmamalı):
  - Fixture'sız projede analiz düşmez; anonim vakalar üretilir, kimlikli roller `MISSING_FIXTURE_USER` ile atlanır.
  - Modelsiz nesne uçlarında `user`/`owner` vakaları `MISSING_SCENARIO_DATA` (sahiplik belirlenemez) ile atlanır.
  - Başkasının proje/analiz kimliğiyle liste filtresi 404 döner.
  - Hibritte yürütülemeyen LLM adayının yerine kural tabanlı test geçer (`generation_metadata.hybrid_replaced`).
  - Eski refresh token 10 sn içinde tekrar gelirse aynı çift döner; sonra 401.

## 3. Açık konular ve gelecek denetim (audit) birikimi

| # | Konu | Önem | Durum / öneri | Hedef |
|---|---|---|---|---|
| A1 | Sonuç protokolü güven sınırı: süreç dışı gözlemci | Orta | **#114** (atanmamış). Geçici azaltım: çıkış kodu ↔ sonuç tutarlılığı. | Hafta 9 (H9-05) |
| A2 | Modelsiz nesne uçlarında sahiplik çıkarımı (ör. fixture model adını URL/görünüm adıyla eşleme) | Orta | Şu an tahmin yerine gerekçeli atlama. H7-03 RDV-03…06 bu nedenle FAILURE kalır (dürüst sonuç). | Hafta 8–9 |
| A3 | BOLA/BFLA ayrımı: sahip olmayan kullanıcı + yalnızca yönetici kuralı (ör. DST-06) | Düşük | Sınıflandırıcı aktör ilişkisine bakıyor; referanstaki rol kümesi (sahip yok, yönetici var) BFLA'ya işaret edebilir. Değiştirilmedi. | Hafta 9 |
| A4 | Hibritte geçerli ama yürütmede ERROR veren LLM testleri | Düşük | D08 yalnızca yürütmeye uygun olmayan adayları değiştirir. Yürütme sonrası ERROR için ikinci tur ikame yok (ör. DST-01-ANONYMOUS, DST-07, EKP-07). | Hafta 8 |
| A5 | DRF `DefaultRouter` kök ucu (`/api/`) AST çıktısında işlem olarak görünüyor (H7-03 AST-C) | Düşük | H7-03'ten beri değişmedi; `FRAMEWORK_GENERATED_ROOT` olarak desteklenmeyen işaretli. AST işlem listesinden çıkarılması değerlendirilmeli. | Hafta 8 |
| A6 | JWT toleransı süreç içi önbellekle (locmem) yalnızca tek süreçte geçerli | Düşük | Çok süreçli dağıtımda Redis önbelleği yapılandırılmalı. | Dağıtım |
| A7 | H7-03 INV-15 beklentisi D02 öncesi varsayıma dayanıyor | Bilgi | Gözlenen VERIFIED bulgu yönlendirmeden değil gerçek kusurdan (`observed=200`). Donmuş beklenti değiştirilmedi; bir sonraki sürümlü kümede (v1.3) düzeltilmeli. | Değerlendirme v1.3 |
