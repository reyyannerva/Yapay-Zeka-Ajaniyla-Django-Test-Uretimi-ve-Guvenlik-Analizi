# Deploy öncesi kalite çalışması (Merve) — İlerleme kaydı

Bu dosya oturum kesintilerine karşı tek doğruluk kaynağıdır; her aşama sonunda güncellenir. Resmi H8 görevleri
(#59–#63) bu çalışmanın kapsamı dışındadır. Ölçülmemiş sonuç yazılmaz; her satır bir kanıta bağlanır.

Son güncelleme: 2026-12-06 (akşam)

## Durum güncellemesi — 2026-12-16 (senkronizasyon; aşağıdaki kayıtlar 2026-12-06 tarihlidir)

- **Birleşti:** #120 ve #122 (`origin/main` `39d5ae5`). **Açık:** #121 (taslak, CI yeşil, main ile temiz).
- **PR #118** (`f6e8249`, taslak) bu belgelerdeki AI işlerinin bir bölümünü bağımsız olarak yeniden uyguladı;
  `improvement/merve-pdq-ai` ve `-pdq-mutation` dalları artık #118 ile 12 dosyada çakışıyor. Entegrasyon **beklemede**;
  #118 birleşince yalnızca eksik kalanlar (ör. politika atlatma düzeltmesi `9cf17a7`, hız sınırı yeniden denemesi
  `4901cb2`) ayrı, küçük PR olarak değerlendirilecek.
- 4b ek senaryo koşusu tamamlandı; 4b mutasyon koşusu **başlatılmadı** (manifest `8f27da6`, mutasyon dalında).

## Dallar ve PR'lar

| Dal | Taban | Durum | PR |
|---|---|---|---|
| `improvement/merve-pdq-auth-cache` | main `3455f67` | Tamam, Linux tam regresyon 1132 passed / 12 skipped / 0 failed | #120 (taslak) |
| `improvement/merve-pdq-ai` | PR #118 başı `74ca437` | Push edildi (`386539b`): politika v2, iskelet birleştirme, D2 doğrulaması; 7b/Groq matrisi ve 1.5b CI tekrarları ölçüldü | — (#118 birleşince) |
| `improvement/merve-pdq-reporting` | main `3455f67` | Tamam: Linux 1135 passed / 12 skipped / 0 failed, tarayıcı E2E 12/12 | #121 (taslak) |
| `improvement/merve-pdq-mutation` | `improvement/merve-pdq-ai` (beş projenin fixture'ları ve ölçülmüş test kaynakları bu dalda) | Push edildi (`3b27d2e`): mutasyon `tam-3a6a732` (68 mutant, 10 varyant) ve kapsam `tam-18e5c55` | — (#118 → pdq-ai sonrası) |
| `improvement/merve-pdq-product-quality` | main `3455f67` | Tamam: vitest 382/382 (+#121 ile birleşik 393/393), axe ihlali 22 → 0 | #122 (taslak) |
| `improvement/merve-pre-deployment-quality` | main | Bu belgeler | — |

## Aşamalar

| Aşama | Durum | Not |
|---|---|---|
| A — temel ölçüm, #118 doğrulaması | Tamam | Temel çizgi: Windows'ta 29 FAIL'in tamamı ortamsal (POSIX sandbox yolu); CI main yeşil. Linux koşucu konteyneri eklendi. |
| C1 — JWT refresh yarışı + paylaşılan önbellek | Tamam (PR #120) | Ek bulgu: giriş/şifre sıfırlama hız sınırı H4-02'den beri hiç uygulanmıyordu; düzeltildi. |
| D — yapay zekâ | Sürüyor | Aşağıda; D-9 politika denetimi tamam |
| D2 — senaryo envanteri | Doğrulama tamam; boşluk analizi ve yeni aile yok | 217 tekil / 12 aile (aşağıda) |
| E — raporlama | Tamam (PR #121) | Aşağıda |
| F — mutasyon + kapsam | Tamam (insan incelemesi bekleyen 19 + 6 mutant) | `mutasyon-ve-kapsam.md` |
| B/G — tarayıcı turu ve hedefli düzeltmeler | Tamam (PR #122) | `urun-kalitesi-ve-erisilebilirlik.md`; İST/öneri formu delta denetimi yapılmadı |

## Aşama D — kök nedenler ve düzeltmeler (dal `improvement/merve-pdq-ai`)

| Bulgu | Kök neden | Düzeltme |
|---|---|---|
| pytest_v3 gerilemesi (v2 26/34 → v3 15/34) | Model "Gereksinimler" talimat cümlesini yorum olarak kopyalayıp `force_authenticate` satırını atlıyor (22 FAIL'in 21'i 401) | İstem `pytest_v6` (talimat metni içermeyen kod blokları); referans farkındalıklı yollarda aktör sözleşmesi |
| pytest_v4 0/36 çalıştırılabilir | Import başlığı atlanıyor (`NameError: User/reverse`) | Statik tanımsız ad denetimi; yalnızca 3 standart import eksikse tek teknik düzeltme (ilk geçişe sayılmaz) |
| Hibrit = doğrudan (15/34) | Kimliği atlanmış testler VALID geçtiği için ikame yok | Aktör sözleşmesi; LLM'e özgü katkı ayrı sayılır |
| kurs/siparis koşusu başarısız (47407590563) | Referans doğrulayıcı `request_body` farkını görmüyordu | Gruplama anahtarına gövde eklendi |
| `scenario_score_v1` rol karışması | Tespit senaryoya yalnızca (endpoint, metot) ile bağlanıyordu | `scenario_score_v2` (isteğe bağlı aktör eşleşmesi) |
| **Groq'un üç modeli de anında `LLM_QUOTA`** | TPM (dakikalık) hız sınırı mesajındaki `…/settings/billing` bağlantısı "kota bitti" sayılıyordu; yeniden deneme yoktu | Sınıflandırma düzeltildi; sağlayıcının "try again in" süresiyle sınırlı yeniden deneme (`LLM_RATE_LIMIT_RETRIES`, `LLM_RATE_LIMIT_MAX_WAIT_SECONDS`). Sonrası: 3 Groq modeli 3/3 projede COMPLETED |
| Testlerin `llm` kaydı boş (0/36) | `diagnose.py`'de `\b` kelime sınırı dosyaya 0x08 kontrol karakteri olarak yazılmıştı | Desen onarıldı + ürünün `LlmCall.generated_test` kaydı eklendi (4/4 doğrulandı) |
| 1.5b + v6 ürün modunda 17/34 (saf modda 34/34) | Aktör sözleşmesi `user = User.objects.get(...)` + `force_authenticate(user=user)` kalıbını çözemiyordu | Yerel değişken ataması çözülür; yanlış kullanıcı yine çelişki |
| LLM testleri açığı yakalıyor ama güvenlik bulgusu yok (recall 0) | Davranışsal tarayıcı yalnızca kural tabanlı testin `check=status …` işaretini okuyordu | pytest durum assert'i (`where N = <Response status_code=N>`) + referans beklentisi; aktör uyumu kesin değilse POSSIBLE |
| Tanı çıktısında `project` = son test adı | Eşleme döngüsü `name` parametresini eziyordu | Düzeltildi; eski çıktılar için önekten geri kazanım |
| Kural tabanlı güvenlik F1 bile 0 görünüyordu | Analiz betiği senaryo bağlantısını `details.evidence[]` yerine üst düzeyde arıyordu | Düzeltildi (RB: tp 2, fp 0, fn 0, F1 1,0) |
| **Üretilen kod politikası atlatılabiliyordu (D-9)** | `generated_code_policy_v1` yalnızca içe aktarılan modül yolunu denetliyordu: `from django.conf import os`, `django.utils.autoreload.subprocess`, `rest_framework.settings.import_from_string`, `django.utils.module_loading.import_string` öznitelik zinciri ve `settings.BASE_DIR.write_text` geçiyordu; gerçek imajda `os.system`/`subprocess.run`'a ulaştıkları doğrulandı | `generated_code_policy_v2`: yeniden dışa aktarılan tehlikeli adlar, tehlikeli öznitelikler, biçim dizgesinde dunder, `monkeypatch`/`pytester`/`pytestconfig`, `request.config.pluginmanager`. Yanlış pozitif: 585 benzersiz gerçek üretilmiş kaynakta v1 ile aynı 10 red (`unittest.mock`), yeni yanlış pozitif 0. Bilinçli açık bırakılan: hedefin `settings` okunması, test DB'de ham SQL (sandbox içinde). Güven sınırı hâlâ sandbox'tır (#114). |
| **İskelet v5, 7b'de 5/5 projede `LLM_INVALID_OUTPUT`** | İstem "yer tutucuyu tek assert satırıyla değiştir" diyor; 7b yalnızca `assert response.status_code == N` döndürüyor, motor bunu tam modül sanıyordu (17/17 geçersiz; 1.5b'de 255 çıktının 57'si) | `assemble_scaffold`: yalnızca tek satırlık tek assert iskelete yerleştirilir ve `scaffold_assembled` olarak kaydedilir; istem metni bayt bayt aynı. Sonrası (7b, 3 tekrar): 34/34, 85/85; 85 çağrının 85'i yerleştirildi. |

### Ölçümler (gerçek koşular)

Model eleme, pytest_v6, referans filtresi açık, destek+ekipman+rota (34 eşleştirilmiş senaryo, 36 test):

| Model | Doğru (34) | İlk geçişte çalıştırılabilir (36) | Not |
|---|---|---|---|
| kural tabanlı | 34 | 35 | referans |
| Ollama qwen2.5-coder:7b | 34 | 36 | |
| Ollama llama3.1:8b | 34 | 36 | |
| Ollama qwen3:8b | 34 | 36 | |
| Ollama qwen2.5:3b | 8 | 0 | 10 politika reddi, 17 kesinleşmedi |
| Groq openai/gpt-oss-120b | 34 | 36 | hız sınırı düzeltmesi sonrası |
| Groq openai/gpt-oss-20b | 34 | 36 | ort. gecikme 639 ms |
| Groq qwen/qwen3.8-27b | 34 | 36 | ort. gecikme 650 ms |

CI 47644562265 (qwen2.5-coder:1.5b, 5 proje, 85 test; düzeltmelerden ÖNCEKİ kod):

| Varyant | Yöntem başlığı | Doğru (34) | İlk geçiş (85) | Güvenlik F1 (kurs+siparis) |
|---|---|---|---|---|
| rule-based | kural tabanlı | 34 | 84 | 1,0 |
| direct-v2 | yapılandırılmış bağlam | 26 | 64 | — |
| direct-v3 | yapılandırılmış bağlam | 14 | 32 | — |
| direct-v3-scientific | saf doğrudan | 14 | 85 | — |
| direct-v6 | yapılandırılmış bağlam | 17 | 60 | — (aktör çözümleme hatası, düzeltildi) |
| direct-v6-scientific | saf doğrudan | 34 | 85 | recall 0 (bulgu üretim hatası, düzeltildi) |
| scaffold-v5 | iskelet destekli | 34 | 72 | — |
| hybrid-v3 | hibrit | 34 | 84 | 0,67 |
| hybrid-v6 | hibrit | 34 | 84 | 0,67 (LLM'e özgü senaryo: 1 — ROT-01-USER) |

**Tekrarlı ölçüm — CI 47649400812** (qwen2.5-coder:1.5b, 5 proje, 85 test, düzeltmeler SONRASI kod `2bedf97`,
3 tekrar, sıcaklık 0; mühürlü küme bütünlüğü her işte doğrulandı). Değerler r1 / r2 / r3:

| Varyant | Yöntem başlığı | Doğru (34) | İlk geçiş (85) | Güvenlik F1 | Doğrulama sorunları (3 tekrar toplamı) | Ort. gecikme |
|---|---|---|---|---|---|---|
| rule-based (1 koşu) | kural tabanlı | 34 | 84 / 84 | 1,0 | — | — |
| direct-v2 | yapılandırılmış bağlam | 26 / 26 / 26 | 64 / 66 / 66 | 1,0 | REFERENCE_MISMATCH_ACTOR 59, UNDEFINED_NAME 29 | 19,2 sn |
| direct-v6 | yapılandırılmış bağlam | 34 / 33 / 34 | 85 / 84 / 85 | 1,0 | REFERENCE_MISMATCH_ACTOR 1 | 14,0 sn |
| direct-v6-scientific | saf doğrudan | 34 / 34 / 34 | 85 / 85 / 85 | 1,0 | — | 14,2 sn |
| scaffold-v5 | iskelet destekli | 33 / 33 / 33 | 66 / 66 / 66 | 1,0 | MISSING_TEST_FUNCTION 57, UNDEFINED_NAME 57 (birleştirme hatası, düzeltildi) | 6,9 sn |
| hybrid-v6 | hibrit | 34 / 34 / 34 | 85 / 85 / 85 | 1,0 | — | 15,7 sn |

Hibrit ayrıntısı (1.5b): LLM testi tutulan 84 / 85 / 84, kural tabanlı ikame 1 / 0 / 1; LLM'e özgü senaryo her
tekrarda 1 (`ROT-01-USER`). Önceki koşuda 17/34 olan 1.5b + v6 ürün modu, aktör çözümleme düzeltmesinden sonra
34 / 33 / 34'e çıktı.

**Yerel matris** (qwen2.5-coder:7b ve Groq `openai/gpt-oss-120b`, 5 proje, 3 tekrar, kod `2bedf97`; kanıt
`pdq-out-matrix/analysis.json`, günlük `evidence/matrix.log`):

| Model / varyant | Yöntem başlığı | Doğru (34) | İlk geçiş (85) | Güvenlik F1 | LLM kaydı eşleşmesi | Ort. gecikme |
|---|---|---|---|---|---|---|
| kural tabanlı (1 koşu) | kural tabanlı | 34 | 84 / 84 | 1,0 | — | — |
| 7b direct-v2 | yapılandırılmış bağlam | 34 ×3 | 85 ×3 | 1,0 | 255/255 | 2,6 sn |
| 7b direct-v6 | yapılandırılmış bağlam | 34 ×3 | 85 ×3 | 1,0 | 255/255 | 2,8 sn |
| 7b direct-v6-scientific | saf doğrudan | 34 ×3 | 85 ×3 | 1,0 | 255/255 | 2,7 sn |
| 7b scaffold-v5 (düzeltme öncesi) | iskelet destekli | 2 ×3 (yalnızca doğru atlamalar) | 0 ×3 | — | — | — |
| 7b scaffold-v5-fixed (`a187a59`) | iskelet destekli | 34 ×3 | 85 ×3 | 1,0 | 255/255 | 0,62 sn |
| 7b hybrid-v6 | hibrit | 34 ×3 | 85 ×3 | 1,0 | 255/255 | 2,8 sn |
| Groq gpt-oss-120b direct-v6 | yapılandırılmış bağlam | 34 ×3 | 85 ×3 | 1,0 | 255/255 | 0,73 sn |

7b hibritte kural tabanlı ikame 0, LLM'e özgü senaryo her tekrarda yalnızca `ROT-01-USER`. İskelet destekli
yöntemde 7b her çağrıda yalnızca assert satırını döndürdü (85/85 `scaffold_assembled`): bu yöntemde modelin katkısı
tek satırdır ve doğrudan LLM başarısı olarak sayılmaz.

**Yorum sınırı:** pytest_v6 modele URL/kimlik/istek satırlarını ve beklenen durumu verdiği için 7–8B modellerde ve
Groq'ta geliştirme kümesi tavana ulaştı; bu sonuç modelin talimat izleme ve derleme başarısını ölçer, test tasarımı
yeteneğini değil. Modelin gerçek katkısı saf doğrudan mod, zor korpus (kurs/siparis) ve hibritte LLM'e özgü senaryo
sayısıyla ayrıca raporlanacak.

## Aşama D2 — senaryo envanteri doğrulaması (`experiments/scenario_inventory/validate_pdq.py`)

Reyyan'ın `inventory.py`'si değiştirilmeden yeniden kullanıldı (taban: 190 tekil / 13 aile). Farklar:

| Fark | Etki |
|---|---|
| #118 geliştirme korpusu (`kurs_api`, `siparis_api`) envantere girmemişti | +42 tekil senaryo |
| Erişim kuralı satırlarında gövde hep "yok" yazılıyordu (F-009 `request_body` okunmuyordu) | gövde sınıfı artık gerçek (dolu 52, boş 2) |
| Ad içermeyen davranış imzasıyla aileler arası yeniden adlandırma: `bellek_api` ⊆ `randevu_api`, `gozcu_api` ⊆ `etkinlik_api`, `ekipman_varyant` ⊆ `ekipman_api` | bu 3 aile ve senaryoları ayrı sayılmaz |

Sonuç: 247 satır → aile içi 232 tekil → **217 tekil senaryo, 12 aile** (hedef 200–250 / 8–12 karşılandı; yeni
aile üretmeden). Tekilleştirme tutucu: aynı alanlara farklı değer gönderen gövde varyantları tek sayıldığı için 217
alt sınırdır. Ölçülmüş 80 geliştirme senaryosunda kural tabanlı 77'sini, 7b v6 LLM 78'ini üretip yürüttü (kalanlar
doğru atlama). Eksen × aile boşluk analizi ve gerekirse yeni aile henüz yapılmadı.

## Aşama F — mutasyon (dal `improvement/merve-pdq-mutation`; ayrıntı `mutasyon-ve-kapsam.md`)

68 mutant (12 işleç, 5 proje, koşudan önce donduruldu), 10 yöntem/model varyantının ürünün yürüttüğü 828 testi,
ürünün sandbox yolu. Geçersiz mutant 0.

- v6 istemli **tüm** LLM varyantları (saf, yapılandırılmış, iskelet, hibrit; 1.5b, 7b, Groq) kural tabanlıyla aynı
  43 mutantı öldürüyor: alt sınır 0,632, eşdeğer adaylar hariç üst sınır 0,878. **RB'ye ek öldürülen: 0.**
- 1.5b v2: 41 (kurs kontenjan sınırı ve kayıt durum kodu kaçıyor).
- Ortak kör noktalar: toplu atama (`read_only_fields`), anonim isteğin gitmediği uçlar, sınır değerleri, durum kodunu
  değiştirmeyen veri sızıntısı. 19 eşdeğer aday + 6 belirsiz (anonim istekte uygulama çökmesi) insan incelemesi
  bekliyor.
- Kapsam (`tam-18e5c55`): v6'lı tüm varyantlar ve RB aynı işlemleri kapsıyor (destek 7/9, ekipman 7/8, kurs 8/8,
  rota 3/3, siparis 8/9). Tek LLM katkısı rota'da `ROT-01-USER` ile 1 ek satır (0,864 → 0,909); ek öldürülen mutant
  yok. Hiçbir yöntemin gitmediği uçlar: API kökü, destek liste, ekipman detay.

## Aşama E — raporlama (dal `improvement/merve-pdq-reporting`)

- Backend: `core/reporting/` (bölüm toplayıcı, JSON, reportlab PDF + DejaVu fontları), uçlar
  `GET/POST /api/analysis-runs/{id}/reports/`, `GET /api/reports/` (yeni: tüm raporlar, `?analysis_run=`),
  `GET/DELETE /api/reports/{id}/`, `GET /api/reports/{id}/download/`; sahiplik 404, sayı/boyut sınırı, özel depo,
  silmede dosya temizliği. Testler: 24/24 (Windows+PostgreSQL), OpenAPI 51/51.
- Frontend: gerçek rapor sekmesi (bölüm/biçim seçimi, oluşturma, indirme, silme onayı), "Raporlar" sayfası (kenar
  çubuğundaki pasif yer tutucu gerçek bağlantı oldu), kimlik doğrulamalı Blob indirme. vitest 320/320 + 2 istemci testi,
  `tsc` + `vite build` temiz.
- Linux (Py 3.12, PostgreSQL) tam regresyon: 1135 passed, 12 skipped, 0 failed; agent 279 passed.
- Gerçek tarayıcı E2E (Compose + Vite + Chromium, API taklidi yok): 12/12 PASS — gerçek RULE_BASED analiz, arayüzden
  PDF/JSON oluşturma ve indirme, içeriğin API kayıtlarıyla karşılaştırılması, sahiplik ve başlıklar, onaylı silme ve
  dosyanın volume'dan kalkması. Kanıt: `docs/integration/pdq-report/` (PR #121).

## Koordinasyon (Reyyan)

- AI dalı **PR #118'in üstünde**; Reyyan'ın dalına push yapılmadı. #118'e yeni commit gelirse `merge` ile alınır.
- #118'deki şu dosyalara dokunuldu (entegrasyon sırası #118 → pdq-ai): `backend/core/generation/inputs.py`,
  `agent/evaluation/scenario_scoring.py`, `experiments/phase2_dev_corpus/score_corpus.py`,
  `experiments/audit_llm_diag/diagnose.py`, `agent/test_generation/llm/prompt.py` ve `__init__.py`,
  `agent/test_generation/validation/reference.py`, `agent/test_generation/validation/policy.py` (politika v2),
  `backend/core/generation/engines.py` (iskelet birleştirme). Yığın sırası: #118 → pdq-ai → pdq-mutation.
- H7-02 koduna (Reyyan) dokunan değişiklik: `backend/core/security_analysis.py` — LLM testlerinden davranışsal bulgu
  (kural tabanlı işaret yolu aynen korunur; mevcut H7-05 testleri değişmeden geçer).
- PR #120 (auth/cache), #62 (H8-05 dağıtım güvenliği) ile komşu.
- #118 inceleme metni hazır; kullanıcı onayından sonra gönderilecek.
