# H7-01 / #52 — İzlenebilirlik

Numaralandırma issue #52'deki sıraya göredir: "Yapılacaklar" maddeleri T01–T20, "Kabul Kriterleri" maddeleri AC01–AC14.

Durumlar:

- **Tamamlandı:** kod ve kanıt bu PR'da.
- **Kısmi:** H7-01 tarafı hazır, bir parçası başka işe bağlı.
- **H7-02 bekliyor:** veri kaynağı H7-02'de; arayüz dürüst boş durum gösterir.
- **Tamamlandı (H7-02 ile):** H7-02 PR #110'daki gerçek Docker E2E'siyle doğrulandı (2026-12-03 güncellemesi; önceki satır metinleri tarihsel olarak aşağıdaki notlarda korunur).

Kanıt kısaltmaları:

- `MVP-xx`: `e2e/h7-01/run_e2e.cjs` adımları;
- `BE`: `backend/core/tests/test_h7_01_mvp_api.py`;
- `FE`: `frontend/src/features/analysis/live/*.test.*` ve `StartAnalysisCard.test.tsx`.

## Yapılacaklar (T01–T20)

| # | Madde (özet) | Durum | Uygulama / kanıt |
|---|---|---|---|
| T01 | H5 ekranlarını H6 endpoint'lerine bağla, mock'u kaldır | Tamamlandı | `bySource(Demo, Live)`: gerçek rotalar API kullanır, DEMO yalnızca `/demo`. MVP-16 |
| T02 | JWT, sahiplik ve proje yönetimini koruyarak tek akış | Tamamlandı | MVP-01…MVP-12, MVP-15 |
| T03 | Gerçek AST çıktısını arayüze bağla (endpoint, view, metot, authN, authZ) | Tamamlandı | `ast/` API, `AstResultsPage`; MVP-09, BE (AST testleri), FE |
| T04 | GET, POST, PUT, PATCH ve DELETE görüntülenir | Tamamlandı | AST'de 5 metot ve sayaçlar, test listesinde metot filtresi; MVP-09, MVP-03 |
| T05 | Referans JSON'u ilişkilendirilir; eksik veya geçersizse bilgi verilir | Tamamlandı | Anlık görüntü özette; eksik referans MVP-02 (400, kayıt yok); geçersiz JSON H5-03 E2E-16 |
| T06 | Kural tabanlı, LLM ve hibrit seçilebilir | Tamamlandı | `StartAnalysisCard`; MVP-06 (kural), MVP-13 (hibrit), MVP-14 (LLM) |
| T07 | Groq, Gemini ve Ollama sunucu yapılandırmasıyla; varsayılan Groq; kullanılan model gösterilir | Tamamlandı (not) | `generation-options` izin listesi, MVP-04. "Kullanılan" yalnızca başarılı LLM'de gösterilir (BE). Başarılı bir gerçek Groq koşusu bu oturumda kota aşımı nedeniyle alınamadı; bkz. `test-sonuclari.md` |
| T08 | Celery + Redis asenkron; arayüz bloke olmaz | Tamamlandı | MVP-06 (QUEUED, worker yok), MVP-08 |
| T09 | QUEUED → … → COMPLETED / FAILED gerçek durumlarla | Tamamlandı (H7-02 ile) | Önce: QUEUED…GENERATED, FAILED (MVP-06/08/14). Şimdi EXECUTING, SCANNING, COMPLETED da gerçek: H702D-01 gözlenen sıra; arayüz SCANNING'de yoklamayı sürdürür. `docs/integration/h7-02/evidence/gercek-docker/` (H702D, CI run 47130332432) |
| T10 | Pytest kodu, yöntem, model, doğrulama ve düzeltme bilgisi | Tamamlandı | `GeneratedTestsLivePage`; MVP-10, FE |
| T11 | Fallback: seçilen ve kullanılan yöntem, neden | Tamamlandı | `GenerationPanel`, AnalysisLayout'ta "Hibrit → Kural tabanlı (fallback)"; MVP-13, ekran 10 ve 16 |
| T12 | Standart hata yanıtları: eksik girdi, yetki, model, bağlantı, FAILED | Tamamlandı | MVP-02, MVP-04 (400), MVP-05 (503), MVP-07 (409), MVP-14 (FAILED ve güvenli kod), MVP-15 (404/401) |
| T13 | Kayıtlar yenilemede tekrar görünür | Tamamlandı | MVP-12 (yenilemede POST yok) |
| T14 | H7-02 yürütme sonuçları, test bazında durum, süre, log ve ETA | Tamamlandı (H7-02 ile) | `ExecutionResultsLivePage` gerçek satırlar: durum, süre (ms), hata türü/kaynağı, güvenli özet; canlı ETA kartı (ekran 03, `ui_live_seen`), H702D-05/06B; `docs/integration/h7-02/evidence/gercek-docker/` (H702D, CI run 47130332432) |
| T15 | H7-02 güvenlik bulguları | Tamamlandı (H7-02 ile) | `FindingsLivePage`: araç durumları, Doğrulanmış/Olası/Belirsiz, önem, güven, OWASP API 2023, kaynaklar, öneri (ekran 05, 07); `docs/integration/h7-02/evidence/gercek-docker/` (H702D, CI run 47130332432) |
| T16 | Üretim, doğrulama ve yürütme ayrı; yürütülmeyen test başarılı gösterilmez | Tamamlandı (H7-02 ile) | MVP-08/10/11; gerçek PASS/FAIL (sample_app, ekran 06) ve teknik hata ERROR (demo fixture kusuru) ayrı gösterilir, sahte PASS yok; `docs/integration/h7-02/evidence/gercek-docker/` (H702D, CI run 47130332432) |
| T17 | Yükleniyor, boş, hata, kesinti ve tamamlandı durumları; mükerrer istek engeli | Tamamlandı | FE (polling, stale ve 404 testleri), MVP-07 (tek POST, 409) |
| T18 | Hataları gider; H7-02/H7-05 sorunlarını belgele | Tamamlandı | Giderilenler: `test-sonuclari.md` §4; açık konular `devir-notlari.md` §3 |
| T19 | Kontrollü fixture'da MVP akışı: 3 yöntem, model, fallback, kayıt | Tamamlandı (not) | `e2e/h7-01`: 20/20 ana adım. Gerçek Groq adımı kota nedeniyle fallback ile sonuçlandı (dürüstçe FAIL kaydedildi) |
| T20 | Kod, test, ekran görüntüsü, API örneği ve yönerge repoda | Tamamlandı | Bu klasör ve `e2e/h7-01/` |

## Kabul kriterleri (AC01–AC14)

| # | Kriter (özet) | Durum | Kanıt |
|---|---|---|---|
| AC01 | Yükleme, referans ilişkilendirme ve başlatma web arayüzünden | Tamamlandı | MVP-02, MVP-03, MVP-06 |
| AC02 | Gerçek AST; endpoint, metot, view ve erişim kontrolü | Tamamlandı | MVP-09, ekran 06, 07 ve 14 |
| AC03 | 5 metot analiz ve test ekranlarında | Tamamlandı | MVP-09, MVP-10 |
| AC04 | 3 yöntem seçilebilir ve backend ile çalışır | Tamamlandı | MVP-06, MVP-13, MVP-14 |
| AC05 | Groq, Gemini ve Ollama seçimi yapılandırmayla uyumlu; kullanılan gerçek model gösterilir | Kısmi | Seçim ve izin listesi tamam (MVP-04). Kullanılan model gösterimi BE testiyle doğrulandı. Başarılı bir gerçek LLM koşusunun ekran kanıtı kota nedeniyle yok |
| AC06 | Asenkron görev ve durum takibi gerçek API ile | Tamamlandı | MVP-08 (polling istek sayıları `e2e-sonuclari.json` içinde) |
| AC07 | Pytest kodu, doğrulama, düzeltme ve fallback görünür | Tamamlandı | MVP-10, MVP-13 |
| AC08 | H7-02 yürütme sonuçları, ilerleme, log ve ETA | Tamamlandı (H7-02 ile) | H702D-01/02/05/06B, ekran 03/04/06; `docs/integration/h7-02/evidence/gercek-docker/` (H702D, CI run 47130332432) |
| AC09 | Güvenlik bulguları ve sınıflandırma | Tamamlandı (H7-02 ile) | H702D-04/05/06B, ekran 05/07; `docs/integration/h7-02/evidence/gercek-docker/` (H702D, CI run 47130332432) |
| AC10 | Üretim ve yürütme ayrı; çalıştırılmayan başarılı gösterilmez | Tamamlandı | MVP-08 (`data-state="not_available"`), MVP-11 (PASS/FAIL yok) |
| AC11 | Hata mesajları anlaşılır ve hassas bilgi içermez | Tamamlandı | MVP-05, MVP-14 (ham hata ve iç adres yok), BE (kanarya anahtar sızmaz) |
| AC12 | Yenilemede kayıtlar korunur; sahiplik korunur | Tamamlandı | MVP-12, MVP-15 |
| AC13 | Kontrollü fixture'da uçtan uca MVP doğrulandı | Tamamlandı | `e2e-sonuclari.json` |
| AC14 | Kod, kanıt, ekran görüntüleri ve API örnekleri repoda | Tamamlandı | `evidence/` |

## İlgili isterler

İster metinleri bu depoda tek bir belgede yer almadığı için burada yeniden yazılmamıştır. Aşağıdaki eşleştirme, önceki haftaların izlenebilirlik belgelerindeki kullanıma göre yapılmıştır (H6-02, H6-06, H6-07).

| İster | H7-01 katkısı |
|---|---|
| İST-01 | Web arayüzünden proje yükleme → analiz → sonuç akışının tek kullanıcı oturumunda çalışması |
| İST-02 | Yüklenen projenin güvenli statik analiz sonucunun (hedef çalıştırılmadan) arayüzde gösterilmesi |
| İST-03 | URL, view ve metot ile kimlik doğrulama/yetkilendirme bilgisinin gösterilmesi; sahiplik (404/401) |
| İST-04 | AST'de bilinmeyen değerin "Bilinmiyor" kalması (`null` ≠ `[]`); belirsizlik rozetleri |
| İST-05 | Groq, Gemini ve Ollama seçimi sunucu izin listesinden; model doğrulaması (400) |
| İST-06 | Referans ve AST girdisiyle üretilen testlerin, doğrulamanın ve fallback izinin gösterilmesi |
| İST-09 | Asenkron analiz durumunun izlenmesi; yürütme ve ETA'nın H7-02 ile tamamlanacak olması |
| İST-13 | Kota ve sağlayıcı hatalarının güvenli kodla gösterilmesi (kota aşımı gerçek koşuda gözlendi; ekran 16) |

## Güncelleme (2026-12-03, H7-02 / PR #110)

H7-02'ye bağlı T09, T14, T15, T16, AC08 ve AC09, gerçek Docker sandbox ile çalışan uçtan uca akışta doğrulandı.
Ayrıntı: `docs/integration/h7-02/test-sonuclari.md` §A.

Açık kalan tek kriter **AC05 (Kısmi)**: başarılı bir gerçek LLM (Groq/Gemini/Ollama) koşusunun arayüzde
"kullanılan model" ekran kanıtı. Bu turda ücretli veya kotalı LLM çağrısı yapılmadı. CI'da sağlayıcı anahtarı
yoktur ve H7-02 doğrulaması LLM'e bağlı değildir. Bu nedenle #52 açık kalır.
