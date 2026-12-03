# H7-03 Hata Kayıtları (Issue #54)

Bu belge üç tür kaydı birbirinden ayırır. Kontrollü hedef açıkları (RDV-01, EKP-07, DST-04) TestKalkan kusuru
**değildir**; onlar beklenen hedef davranışıdır ve `evaluation/hidden_labels.json` dosyasında tutulur.

- **Ürün kusurları (D):** H7-05 (#56) kapsamında giderilmek üzere devredilir.
- **Değerlendirme düzeneği hataları (H):** Düzeltildi. Beklenen davranışlar değiştirilmedi.
- **Veri kümesi kurgu hataları (C):** Sürümlü düzeltme yapıldı. v1.0 ve v1.1 sonuçları ayrı raporlanır.

Ortam: GitHub Actions `ubuntu-24.04`, Docker 28, PostgreSQL 16, Redis, Celery (solo), Python 3.12, Ollama 0.9.0
(`qwen2.5-coder:1.5b`). Yeniden üretim (tümü):

```bash
# deterministik + kontrollü (Docker gerekir)
bash experiments/h7_03_surprise_inputs/scripts/run_ci.sh deterministic
# gerçek Ollama (127.0.0.1:11434)
bash experiments/h7_03_surprise_inputs/scripts/run_ci.sh llm
python experiments/h7_03_surprise_inputs/scripts/score.py
```

Ham gözlemler: `experiments/h7_03_surprise_inputs/evaluation/raw/`. Koşu bağlantıları: [test-sonuclari.md](test-sonuclari.md).

## Önem dağılımı (yeni ürün kusurları)

| Önem | Sayı | Kayıtlar |
|---|---|---|
| Kritik | 0 | — |
| Yüksek | 2 | D01, D02 |
| Orta | 3 | D03, D04, D08 |
| Düşük | 4 | D05, D06, D07, D09 |

## Ürün kusurları (yeni, H7-03'te bulundu) → H7-05 (#56)

### H703-D01 — Modele bağlı uç noktası olmayan projede test üretimi tamamen düşer (Yüksek)

- **Bileşen:** `backend/core/ast_analysis/summary.py:134` (`select_fixtures` → `FIXTURE_DATA_MISSING`).
- **Etkilenen senaryolar:** H703-RDV-01…08, H703-GZC-01…07, H703-BLK-01, H703-INV-12. Zincirleme etkilenenler: H703-SEC-01, H703-RES-03, H703-RES-04, H703-SEC-07 (RDV-01).
- **Ön koşul:** Projede uçlar var ama hiçbirinin modeli statik olarak çıkarılamıyor. Örnekler: yalnızca `@api_view` fonksiyon view'ları (randevu, gözcü, bellek), ya da fixture'ı olmayan proje (`ekipman_fixturesiz`).
- **Adımlar:**
  1. `fixtures/randevu_api` ZIP'ini ve `references/randevu_api.json` referansını yükle.
  2. RULE_BASED analiz başlat.
- **Beklenen:** Kullanıcı fixture'ı ve anonim/kimlikli beklentiler mevcut. Testler üretilir; kaynak gerektiren beklentiler gerekçesiyle atlanır.
- **Gözlenen:** Çalışma `FAILED / FIXTURE_DATA_MISSING` olur. AST 4 uç ve 7 işlem bulmuş olmasına rağmen hiç test üretilmez; `kullanicilar.json` ve `randevular.json` mevcuttur.
- **Kanıt:** `raw/run-*/observations-deterministic.json` → `runs["randevu_api:RULE_BASED"]` (iki bağımsız koşuda aynı).
- **Etki:** Fonksiyon view tabanlı Django/DRF projeleri MVP'de hiç sınanamaz. Güvenlik (`check --deploy`) ve sandbox aşamalarına da geçilmez.
- **Kök neden (doğrulandı):** `select_fixtures` iki koşulu birlikte arıyor: kullanıcı fixture'ı ve uçların modeliyle eşleşen kaynak fixture'ı. Model kümesi boşsa kaynak koşulu sağlanamaz ve tüm özet reddedilir.
- **Öneri:** Kaynak fixture'ını yalnızca kaynak gerektiren beklentiler için zorunlu tut (vaka düzeyinde `MISSING_SCENARIO_DATA`). Kullanıcı fixture'ı varken anonim ve kimlikli/kaynaksız beklentileri üret.

### H703-D02 — Proje referansıyla üretilen testlerden davranışsal güvenlik bulgusu hiç üretilmez (Yüksek)

- **Bileşen:** `backend/core/generation/project_reference.py:166` (`is_known_flaw=False` sabit) → `GeneratedTest.is_security_test=False` → `security_analysis.behavioural_candidates`.
- **Etkilenen senaryolar:** H703-DST-04, H703-SEC-07.
- **Adımlar:**
  1. `fixtures/destek_api` ZIP'ini ve referansını yükle.
  2. RULE_BASED analizi COMPLETED olana dek bekle.
  3. `GET /executions/` ve `/findings/?source=AUTH_TEST` çağır.
- **Beklenen:** Sahip olmayan kullanıcının PATCH'i (beklenen 403, gözlenen 200) gerçek FAIL verir ve VERIFIED `AUTHZ_OBJECT_ACCESS` (API1:2023) bulgusu üretilir.
- **Gözlenen:** `DST-04-USER` gerçek FAIL verir (`check=status expected=403 observed=200`), ancak AUTH_TEST bulgusu **yok**; davranışsal araç `findings: 0`.
- **Etki:** H7-02'de gösterilen davranışsal VERIFIED bulgu yalnızca H3 `sample_app` ground truth'unda (`is_known_flaw`) çalışır. Kullanıcı projelerinde gerçek erişim açıkları test FAIL'i olarak görünür ama güvenlik bulgusuna dönüşmez.
- **Kök neden (doğrulandı):** Davranışsal aday seçimi `is_security_test=True` şartı arıyor. Proje referansı yolunda bu alan asla True olmuyor.
- **Öneri:** Proje referansı vakalarında 401/403/404 bekleyen erişim vakalarını güvenlik testi olarak işaretle. Bu, referanstaki beklenen durumdan türetilir; hedef koddan veya gizli etiketten değil.

### H703-D03 — `SECURE_SSL_REDIRECT=True` olan hedefte tüm testler 301 ile FAIL olur (Orta)

- **Bileşen:** Sandbox ayar katmanı (`backend/core/sandbox/workspace.py::sandbox_settings_source`).
- **Etkilenen senaryo:** H703-INV-15.
- **Adımlar:** `ekipman_https` varyantını (tek fark `SECURE_SSL_REDIRECT = True`) yükle ve analiz et.
- **Beklenen:** Test istemcisinin http isteği uç davranışını ölçer. En az bir PASS beklenir (aynı uçlar `ekipman_api`'de PASS).
- **Gözlenen:** Yürütülen 5 testin 5'i FAIL: `expected=401/200 observed=301`.
- **Etki:** Üretim sıkılaştırması yapılmış gerçek projelerde sonuçlar hedef kusuru gibi görünür (yanlış FAIL). D02 nedeniyle bunlar şu an sahte VERIFIED bulguya dönüşmüyor. D02 düzeltilirse dönüşme riski var.
- **Öneri:** Sandbox ayar katmanında `SECURE_SSL_REDIRECT = False` ayarla (yalnızca test sürecinde; `check --deploy` gözlemi ayrı tutulur), ya da test istemcisinde `secure=True` kullan.

### H703-D04 — Modeli çıkarılamayan APIView ve Django sınıf view'ları desteklenmeyen uç sayılır (Orta)

- **Bileşen:** AST desteği ve özeti (`endpoint.supported`; `UNSUPPORTED_ENDPOINT`).
- **Etkilenen senaryolar:** H703-EKP-07 (kontrollü işlev düzeyi açık sınanamadı), H703-ETK-08, v1.1 ek ölçüm (H703-V11-*).
- **Gözlenen:**
  - `BakimRaporu(APIView)` (GET; model yok) ve `SaglikView(django.views.View)` uçları `UNSUPPORTED_ENDPOINT` ile atlanır.
  - v1.1 gözcü/bellek projelerinde probların tamamı atlanır. Plan boş kalır ve çalışma `REFERENCE_INVALID` ile düşer.
- **Etki:** Kaynak gerektirmeyen uçlarda bile (anonim/rol tabanlı erişim, istatistik, sağlık ucu) test üretilmez. İşlev düzeyi yetki açıkları (BFLA) sınanamaz.
- **Öneri:** Kaynak gerektirmeyen beklentiler için modelsiz uçları destekle; yalnızca nesne düzeyi beklentilerde model şartı ara.

### H703-D05 — Düz Django fonksiyon view'ı AST'de bulunmaz (Düşük)

- **Bileşen:** `backend/core/ast_analysis/routes.py`.
- **Etkilenen senaryo:** H703-AST-A.
- **Gözlenen:** `path("durum/", views.durum)` (dekoratörsüz Django view) analiz sonucunda yok (R = 0,875). Aynı projedeki `@api_view` ve `re_path` uçları doğru bulundu.
- **Öneri:** Dekoratörsüz fonksiyon view'ları metot bilinmeyen (`unknown`) uç olarak raporla, ya da açık "desteklenmeyen" tanısı üret. Uç sessizce kaybolmamalı.

### H703-D06 — Bozuk fixture'dan doğan kurulum hatası TEST_CODE'a atfedilir (Düşük)

- **Bileşen:** `backend/core/sandbox/plugin/tk_pytest_plugin.py` (köken kestirimi).
- **Etkilenen senaryo:** H703-INV-13.
- **Gözlenen:** `IntegrityError: Problem installing fixtures … invalid foreign key` iletisi proje yolu içermiyor. Köken `TEST_CODE` raporlanır, beklenen `TARGET_APP`. Sonuç türü doğru (ERROR/FIXTURE; PASS/FAIL uydurulmadı).
- **Öneri:** `loaddata` kaynaklı istisnaları hedef projenin fixture verisine atfet.

### H703-D07 — Tüm vakalar atlandığında yanıltıcı hata kodu: `REFERENCE_INVALID` (Düşük)

- **Bileşen:** `backend/core/generation/service.py` (boş plan) ve hata iletisi.
- **Etkilenen:** v1.1 ek ölçüm (`gozcu_api_v11`, `bellek_api_v11`).
- **Gözlenen:** Referans geçerli (v1.0'da kehanet ile doğrulandı). Vakalar `UNSUPPORTED_ENDPOINT` ile atlandığı halde kullanıcıya "Bağımsız referans gereksinim verisi geçersiz" denir.
- **Öneri:** Plan boşsa baskın atlama nedenini raporla (ör. "Referanstaki uçların tümü desteklenmiyor").

### H703-D08 — Hibrit/LLM'de UNVERIFIABLE testler yürütülmez ve kural tabanlıyla da değiştirilmez (Orta)

- **Bileşen:**
  - `backend/core/generation/service.py::_apply_hybrid_policy`: `execution_ready=True` olan UNVERIFIABLE testi tutar.
  - `backend/core/test_execution.py::eligible_tests`: yalnızca `validation_status=VALID` testleri seçer.
- **Etkilenen senaryolar:** H703-LLM-01, H703-LLM-02 (yöntem karşılaştırması; senaryo başarısı etkilenmedi).
- **Gözlenen (gerçek Ollama, `qwen2.5-coder:1.5b`):**
  - Ortak alt kümedeki 30 üretimin 12'si UNVERIFIABLE oldu. Bunlar ne yürütüldü ne de kural tabanlı testle değiştirildi.
  - HYBRID sonuçları DIRECT_LLM ile birebir aynı: 18 yürütme, 16/34 doğru sonuç. Kural tabanlıda 32/34.
- **Etki:** Hibrit yöntem, "LLM başarısızsa kural tabanlı güvence" vaadini UNVERIFIABLE durumunda yerine getirmiyor. Kapsam sessizce düşüyor.
- **Öneri:** Hibrit politikada yürütmeye uygun olmayan (eligible olmayan) testleri de kural tabanlıyla değiştir, ya da yürütme uygunluğunu `execution_ready` ile hizala. Karar H6-04 politikasına göre verilmeli.

### H703-D09 — `?project=` filtresi referans listesinde uygulanmaz (Düşük)

- **Bileşen:** `GET /api/reference-requirements/?project=<id>` (ayrıca `GET /api/analysis-runs/?project=<id>`).
- **Gözlenen:**
  - Sahibine, filtrelenen projenin değil **tüm** projelerinin referansları döner (130 kayıt). Analiz listesinde de aynı davranış görüldü.
  - Başka kullanıcıya 200 + 0 kayıt döner; yani yalıtım korunuyor.
- **Etki:** İstemci tarafında yanlış sayım ve gereksiz veri. H7-03 düzeneğinde H-03 hatasına yol açtı.
- **Öneri:** Filtreyi uygula, ya da desteklenmeyen sorgu parametresini 400 ile reddet.

## Önceden bilinen konular (H7-02 / H7-01 devri) — H7-03'te yeniden değerlendirme

| Konu | H7-03 durumu |
|---|---|
| JWT refresh-token yarışı (H7-01 §3.1) | Yeniden üretilmedi (bu değerlendirme API düzeyinde çalışır). Açık; H7-05'e devir korunur |
| Demo fixture `created_at` eksikliği | Değişmedi; demo projesi bu değerlendirmede kullanılmadı. Açık |
| İlerleme çubuğu / liste eşzamanlılığı | Bu turda yeniden üretilemedi: arayüz örneklemesi D01/D04 nedeniyle hiç yürütme oluşmayan çalışmaya denk geldi. Açık |
| Sonuç protokolü güven sınırı | v1.2'de gerçek Docker'da yeniden doğrulandı: sahte olay → çelişki + `tamper_suspected`. Bkz. [test-sonuclari.md](test-sonuclari.md). Mimari sınır açık |
| TIMEOUT ve SKIPPED gerçek kalıcılığı | **Kapatıldı:** H703-RES-02 (SKIPPED) ve v1.2 (TIMEOUT) gerçek Docker + PostgreSQL'de doğrulandı |
| Sabit sandbox bağımlılık kümesi | Yeniden doğrulandı: H703-INV-11 (`kargo_takip_sdk` importu) → tüm yürütmeler ERROR, PASS/FAIL uydurulmadı. Kapsam sınırı |

## Değerlendirme düzeneği hataları (düzeltildi; beklentiye dokunulmadı)

| Kayıt | Hata | Etkisi | Düzeltme |
|---|---|---|---|
| H-01 | Bütünlük testleri pytest kurulmadan çalıştı | Koşu 47157790388 MVP'ye ulaşmadan durdu | Adım sırası |
| H-02 | LLM-05/06 isteğinde `llm_model` gönderilmedi | API 400 (sağlayıcıya gidilmedi) | Arayüz gibi varsayılan model gönderilir |
| H-03 | INV-05'te analiz sayımı proje filtresi olmadan yapıldı | Yanlış "kayıt oluştu" | Yalnızca o projenin kayıtları |
| H-04 | Kontrollü senaryolar H6-04 sonucunu DB sütunundan okudu | REPAIRED/INVALID görünmedi | `generation_metadata.validation.outcome` |
| H-05 | Sahiplik probu testi olmayan analizi kullandı | `generated-tests/undefined` | Testi olan analiz |
| H-06 | Uzun gerçek LLM koşularında JWT erişim süresi (15 dk) doldu | destek_api LLM koşuları ve LLM-08/09 gözlenemedi (401) | Değerlendirme ortamında 240 dk |

## Veri kümesi kurgu hataları (v1.1 düzeltmesi; v1.0 sonucu korunur)

| Kayıt | Senaryo | Hata | Düzeltme |
|---|---|---|---|
| C-01 | H703-AST-C | `DefaultRouter` API kök ucu (`/api/`, GET) gerçek bir uçtur; beklenen yapıya yazılmamıştı | v1.1 beklenen yapı |
| C-02 | H703-OWN-01 | Liste uçları başka kullanıcıya 200 + boş liste döner (doğru yalıtım); v1.0 beklentisi 404 yazılmıştı | v1.1: liste 200/0, ayrıntı 404 |
