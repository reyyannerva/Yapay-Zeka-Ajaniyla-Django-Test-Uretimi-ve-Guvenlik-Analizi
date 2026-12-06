# Bulgu kaydı (Merve, deploy öncesi)

Reyyan'ın `bulgu-kaydi` (F-001…F-023, PR #118) kopyalanmaz; burada yalnızca bu çalışmada **yeniden üretilmiş ya da
ölçülmüş** yeni bulgular (M-xxx) vardır. Öncelik: P0 veri kaybı/güvenlik ihlali, P1 deploy engeli ya da zorunlu
özelliğin eksikliği, P2 doğruluk/ölçüm hatası, P3 kalite.

| ID | Alan | Kaynak (issue/hafta) | Bulgu | Kök neden | Öncelik | Deploy engeli | Kanıt | Düzeltme / dal | Durum |
|---|---|---|---|---|---|---|---|---|---|
| M-001 | Kimlik doğrulama | H7-05 | JWT refresh yarışı: eşzamanlı yenilemede oturum kaybı (401) ve aynı token'dan iki geçerli zincir | Kara listeye alma ile grace önbelleğe yazma arasındaki pencere; `CACHES` tanımsız, 4 gunicorn worker önbellek paylaşmıyor | P1 | Evet | Compose 4 worker, 5 tur × 8 istek: main 0/5 tek zincir → dal 5/5 | Redis önbellek + jti başına sahiplikli kilit, üretimde süreç içi önbellek `core.E001` ile engelli — PR #120 | Düzeltildi, birleşme onayı bekliyor |
| M-002 | Kimlik doğrulama | H4-02, İST-10 | Giriş ve şifre sıfırlama hız sınırı hiç uygulanmıyordu | `ScopedRateThrottle` kapsamı görünümün `throttle_scope`'undan okur; sınıfa yazılan `scope` yok sayılıyordu | P1 | Evet | 25 başarısız giriş, sınır 10/dk: main 0 × 429 → dal 15 × 429 | `SimpleRateThrottle` tabanlı IP anahtarlı sınırlayıcı — PR #120 | Düzeltildi, birleşme onayı bekliyor |
| M-003 | Raporlama | İST-09 | PDF/JSON rapor üretimi backend'de yoktu; arayüzdeki rapor sayfası demo, "Raporlar" pasif yer tutucuydu | Planlanmış issue yok (H8–H10'da da yok) | P1 | Evet (zorunlu özellik) | `Report` modeli vardı, servis/uç yoktu | `core/reporting/`, uçlar, gerçek arayüz, Compose volume; tarayıcı E2E 12/12 — PR #121 | Düzeltildi, birleşme onayı bekliyor |
| M-004 | Üretilen kod güvenliği | H6 / F-004 (#118) | `generated_code_policy_v1` atlatılabiliyordu (`from django.conf import os`, `django.utils.autoreload.subprocess`, `rest_framework.settings.import_from_string`, öznitelik zinciri, `settings.BASE_DIR.write_text`) | Yalnızca içe aktarılan modül yolu denetleniyordu | P2 (sandbox asıl sınır) | Hayır | Gerçek runner imajında `os.system`/`subprocess.run`'a ulaşıldı | `generated_code_policy_v2`, 30 negatif/pozitif test; 585 gerçek kaynakta yeni yanlış pozitif 0 — `improvement/merve-pdq-ai` | Düzeltildi (#118 üstü dal) |
| M-005 | Yapay zekâ | #118 | `pytest_v3` varsayılan olunca gerileme: 34'te 26 → 15 | Model talimat cümlesini yorum olarak kopyalayıp kimlik satırını atlıyor | P2 | Hayır | Koşu 47406266425 | `pytest_v6` + aktör sözleşmesi — `improvement/merve-pdq-ai` | Düzeltildi; ölçüm PROGRESS |
| M-006 | Yapay zekâ | #118 | `pytest_v4` ilk geçişte 0/36 | Import başlığı atlanıyor (`NameError`) | P2 | Hayır | Koşu 47406266425 | Statik tanımsız ad denetimi + 3 standart import için tek teknik düzeltme | Düzeltildi |
| M-007 | Yapay zekâ | #118 | Hibrit = doğrudan LLM (15/34) | İkame yalnızca INVALID/UNVERIFIABLE'da; yanlış aktörlü test VALID geçiyordu | P2 | Hayır | Koşu 47406266425 | Referans farkındalıklı aktör sözleşmesi | Düzeltildi |
| M-008 | Yapay zekâ | #118 | İskelet v5 7b'de 5/5 projede `LLM_INVALID_OUTPUT`; 1.5b'de 255 çıktının 57'si geçersiz | Model talimata uyup yalnızca assert satırını döndürüyor, motor bunu tam modül sanıyordu | P2 | Hayır | `evidence/scaffold-rerun.log` | `assemble_scaffold` (tek satırlık tek assert iskelete yerleşir, `scaffold_assembled` kaydı); 7b 34/34 ×3 | Düzeltildi |
| M-009 | Yapay zekâ / sağlayıcı | H6-02 | Groq dakikalık hız sınırı "kota bitti" sayılıyor, üç Groq modeli ilk dakikada düşüyordu | Mesajdaki `…/settings/billing` bağlantısı kota ipucuna takılıyordu; yeniden deneme yoktu | P2 | Hayır | 3 model × 3 proje `LLM_QUOTA` | Sınıflandırma + sınırlı yeniden deneme | Düzeltildi |
| M-010 | Güvenlik analizi | H7-02 | LLM testleri açığı yakaladığında bile güvenlik bulgusu üretilmiyordu (recall 0) | Davranışsal tarayıcı yalnızca kural tabanlı işaret satırını okuyordu | P2 | Hayır | 1.5b v6 saf: KRS-12-USER, SIP-16-USER | pytest assert kanıtı + referans beklentisi; aktör kesin değilse POSSIBLE | Düzeltildi |
| M-011 | Değerlendirme | #118 | Referans doğrulayıcı `request_body` farkını görmediği için kurs/siparis koşusu başarısız | Gruplama anahtarında gövde yoktu | P2 | Hayır | Koşu 47407590563 | Gövde gruplamaya eklendi | Düzeltildi |
| M-012 | Değerlendirme | #118 | `scenario_score_v1` aynı uçtaki rol senaryolarını karıştırıyor (BOLA tespiti anonim senaryoya FP) | Eşleme yalnızca (endpoint, metot) | P2 | Hayır | Birim test | `scenario_score_v2` (aktörsüz girdide v1 ile aynı) | Düzeltildi |
| M-013 | Değerlendirme | #118 | Senaryo envanteri `kurs_api`/`siparis_api`'yi ve gövde sınıfını içermiyordu | Toplayıcı korpusu ve F-009 `request_body`'yi okumuyordu | P3 | Hayır | `validation_pdq.json` | `validate_pdq.py`: 217 tekil / 12 aile | Düzeltildi (doğrulama) |
| M-014 | Bilimsel yöntem | — | Geliştirme kümesi tavanda: v6 ile tüm LLM varyantları 34/34; mutasyonda da RB'ye ek öldürülen 0 | v6 istemi satırları ve beklenen durumu veriyor; küme talimat izlemeyi ölçüyor | P2 | Hayır | `mutasyon-ve-kapsam.md` | Nihai küme protokolünde zor senaryo ağırlığı; plan 4b (hibrit ek senaryo) kullanıcı kararında | Açık |
| M-015 | Üretilen testler | — | Hiçbir yöntem toplu atama, sınır değeri ve durum kodunu değiştirmeyen veri sızıntısını test etmiyor | Senaryo envanterinde bu sınıflar yok; testler yalnızca durum kodu doğruluyor | P2 | Hayır | 19 hayatta kalan mutant | Senaryo boşluk analizi (D2) | Açık |
| M-016 | Tanı aracı | #118 | Tanı çıktılarında `llm` kaydı boş, `project` alanı yanlış | `\b` deseni dosyaya 0x08 olarak yazılmıştı; döngü değişkeni eziliyordu | P3 | Hayır | 0/36 eşleşme | Desen ve döngü düzeltildi; 255/255 eşleşme | Düzeltildi |
| M-017 | OpenAPI | #118 / F-009 | Commit'li OpenAPI dışa aktarımı güncel değil (`request_body`) | Şema yeniden üretilmemiş | P3 | Hayır | `test_committed_yaml_and_json_exports_are_current_and_equivalent` `74ca437`'de FAIL | AI dalında yeniden üretildi | Düzeltildi |
| M-018 | Frontend | H5/H7 | Hata sınırı yok: tembel parça yüklenemeyince (çevrimdışı, yeni sürüm sonrası eski sekme) uygulama boş sayfa | Hiçbir `ErrorBoundary` tanımlı değildi | P2 | Hayır (deploy sonrası kullanıcıyı etkiler) | Tarayıcı turu `cevrimdisi`: boş sayfa, 3 sayfa hatası | Rota ve kök hata sınırı — PR #122 | Düzeltildi, birleşme onayı bekliyor |
| M-019 | Erişilebilirlik | H5 | Açık temada durum rozetleri/metinleri WCAG AA altında (3,46–4,45:1) | Belirteç renkleri | P2 | Hayır | axe: 34 ölçümün 22'sinde, 172 düğüm | Belirteçler koyulaştırıldı + kontrast testi — PR #122 | Düzeltildi |
| M-020 | Gizlilik / dağıtım | H5 | Yazı tipleri `fonts.googleapis.com`'dan yükleniyor | `index.css` harici `@import` | P3 | Hayır | Ağ kaydı | `@fontsource` yerel — PR #122 | Düzeltildi |
| M-021 | Erişilebilirlik | H5 | 404/403'te h1 yok, bulgularda başlık sırası atlıyor, kaydırma alanları odaklanamıyor, metin içi bağlantı yalnızca renkle, atlama bağlantısı yok | — | P3 | Hayır | axe + klavye turu | PR #122 | Düzeltildi |
| M-022 | Frontend | — | 500 durumunda "tekrar dene" düğmesi yok | — | P3 | Hayır | Simüle 500 | — | Açık |

## Açık bırakılanlar (bilinçli)

- Politika v2 bilinçli olarak şunları engellemez: hedef projenin `settings` değerini okumak, test veritabanında ham SQL,
  `apps…module` zinciri ve `type().mro` gibi yansıtma yolları. Bunlar sandbox içinde kalır; güven sınırı sandbox'tır
  (#114, Reyyan).
- Paket boyutu ölçüldü, sorun değil: grafik kütüphanesi tembel parçada, giriş JS gzip 120 kB
  (`urun-kalitesi-ve-erisilebilirlik.md`).
