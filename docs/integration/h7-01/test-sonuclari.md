# H7-01 / #52 — Test sonuçları

Tarih: 2026-12-03. Tek son regresyon turu: kod değişiklikleri bittikten sonra, PR öncesi. Hiçbir test atlanmadı, gevşetilmedi veya `xfail` yapılmadı.

## 1. Özet

| Katman | Komut | Sonuç |
|---|---|---|
| Frontend birim/bileşen | `cd frontend && npx vitest run` | **308 passed** (40 dosya; başlangıç 261, **+47 yeni**) |
| Frontend tip/derleme | `npx tsc -b` · `npm run build` | Temiz · başarılı |
| Backend | `cd backend && python -m pytest -q` | **907 passed, 3 skipped** (main: 889 passed + 3 skipped; **+18 yeni** H7-01 testi) |
| Django | `manage.py check` · `makemigrations --check --dry-run` | Sorun yok · değişiklik yok (yeni migration yok) |
| OpenAPI | `manage.py spectacular --validate --fail-on-warn` | Geçerli; depodaki `docs/api/openapi.yaml` ile birebir aynı |
| **H7-01 gerçek E2E** | `E2E_REAL_GROQ=1 bash e2e/h7-01/run.sh` | **20/20 ana adım PASS**. İsteğe bağlı gerçek Groq adımı **FAIL** (kota aşımı, §3). Konsol hatası 0 |
| H5-03 gerçek E2E (regresyon) | `bash e2e/h5-03/run.sh` | **30/30 PASS**, konsol hatası 0 |
| H6-02 entegrasyon | `docs/integration/h6-02/scripts/real_integration.py` | 12/12 PASS (çevrimdışı) |
| H6-06 entegrasyon | `docs/integration/h6-06/scripts/real_integration.py` | 16/16 PASS (çevrimdışı) |
| H6-07 entegrasyon | `docs/integration/h6-07/scripts/real_integration.py` | 13/13 PASS |

H5-03 ve H6 betikleri kendi kanıt dosyalarını yeniden yazar. Önceki haftaların kanıtları değiştirilmemesi için yalnızca özetler `evidence/regresyon/` altına kopyalandı; H5/H6 kanıt dosyaları geri alındı. H6 betikleri `--groq` olmadan çalıştırıldı: Groq kotası bu oturumda aşılmıştı (§3) ve gereksiz ücretli/dış çağrı yapılmadı.

**Yeni test sayısı:** 18 backend + 47 frontend = **65 otomatik test**. Bunlara ek olarak 21 adımlı gerçek E2E vardır.

## 2. Gerçek E2E (`e2e/h7-01`)

Ortam:

- PostgreSQL 16 (gerçek), geçici Redis, Celery worker (solo), Django runserver, Vite ve Chromium.
- API taklidi yok.
- Groq ve Gemini anahtarsız ("yapılandırılmamış"); Ollama erişilemez yerel adreste ("yapılandırılmış, erişilemez"). Bu sayede fallback ve FAILED yolları dış çağrı yapmadan ve belirlenimci olarak gerçek worker'da oluşur.

| Adım | Doğrulanan | Sonuç |
|---|---|---|
| ENV-1 | Backend PostgreSQL; broker Redis erişilebilir | PASS |
| MVP-01 | Gerçek kullanıcı ile giriş | PASS |
| MVP-02 | Referanssız projede analiz 400; kayıt oluşmaz; anlaşılır uyarı | PASS |
| MVP-03 | Demo ZIP ve 5 metotlu bağımsız referans JSON'u PostgreSQL'e yazılır | PASS |
| MVP-04 | Model listesi = sunucu izin listesi; seçeneklerde anahtar/adres yok; izinsiz model 400 | PASS |
| MVP-05 | Yapılandırılmamış sağlayıcı + fallback kapalı: 503, güvenli mesaj, kayıt yok | PASS |
| MVP-06 | Kural tabanlı analiz; worker yokken gerçek QUEUED; Celery görev kimliği | PASS |
| MVP-07 | İkinci başlatma 409; tek tıkta tek POST; "Devam eden analizi görüntüle" | PASS |
| MVP-08 | Worker başlar; sayfa yenilenmeden polling ile GENERATED; uç durumdan sonra 7 sn içinde **0** polling isteği; yürütme aşaması `not_available`; 15 test, 0 yürütme | PASS |
| MVP-09 | AST: 3 endpoint, 7 işlem, 5 metot; ArticleViewSet ve IsAuthenticatedOrReadOnly; metot filtresi | PASS |
| MVP-10 | Test listesi = DB'deki test sayısı; Pytest kodu, "Yürütmeye hazır", "Çalıştırılmadı" | PASS |
| MVP-11 | Sonuç, bulgu ve rapor sekmeleri sahte PASS/FAIL göstermez | PASS |
| MVP-12 | Yenilemede veri backend'den gelir; POST yok; yeni kayıt yok | PASS |
| MVP-13 | Hibrit + Groq (yapılandırılmamış) + fallback: kayıtta `fallback_applied=true`, `method_used=RULE_BASED`; arayüzde "Uygulandı", "LLM çıktısı değildir"; Groq "kullanılan" olarak gösterilmez | PASS |
| MVP-14 | Doğrudan LLM + Ollama (erişilemez) + fallback kapalı: FAILED, `LLM_CONNECTION`; ham hata veya iç adres gösterilmez | PASS |
| MVP-15 | Kullanıcı B: A'nın analizi, AST'si ve testleri 404 veya boş; anonim 401; arayüzde "Analiz bulunamadı" | PASS |
| MVP-16 | Gerçek ekranda "Örnek veri" yok; `/demo` rotasında var | PASS |
| MVP-17 | 375, 768, 1024 ve 1440 px'de özet, AST ve test ekranlarında yatay sayfa taşması yok | PASS |
| MVP-18 | Çıkış; korumalı sayfa açılmaz; test kodu görünmez | PASS |
| LLM-REAL | Tek gerçek Groq Hibrit koşusu | **FAIL** (§3) |
| CLEAN | Test projeleri API ile silinir | PASS |

Ayrıntılı çıktı `evidence/e2e-sonuclari.json`, istek ve yanıt örnekleri `evidence/api-ornekleri.json` dosyasındadır.

## 3. Gerçek Groq adımı: dürüst sonuç

İstek Groq'a ulaştı. Yanıt `quota` hata sınıfına girdi (kota veya istek sınırı). Fallback açık olduğu için görev kural tabanlı yöntemle tamamlandı.

Kayıttaki değerler: `method_requested=HYBRID`, `method_used=RULE_BASED`, `fallback_applied=true`, `error_kind=quota`.

Arayüz bunu doğru gösterdi (ekran 16):

- "Hibrit → Kural tabanlı (fallback)";
- "LLM sağlayıcısının kullanım kotası aşıldı… bu testler LLM çıktısı değildir";
- "Kullanılan sağlayıcı/model: Dil modeli kullanılmadı".

Adım, beklentisi (başarılı LLM üretimi) karşılanmadığı için **FAIL** olarak kaydedildi. Tekrar denenmedi; ek dış çağrı yapılmadı.

Başarılı LLM yolunun sunumu (kullanılan sağlayıcı ve model) backend'de `ScriptedClient` ile test edildi (`test_h7_01_mvp_api.py`). Gerçek ekran kanıtı, kota yenilendikten sonra şu komutla alınabilir:

```bash
E2E_REAL_GROQ=1 bash e2e/h7-01/run.sh
```

## 4. Bu iş sırasında bulunan ve giderilen hatalar

| Sorun | Düzeltme |
|---|---|
| Fallback koşusunda `provider_used` "GROQ" görünüyordu (servis sağlayıcıyı çağrıdan önce yazıyor) | Presenter "kullanılan" bilgisini yalnızca LLM hatasız tamamlandıysa döndürür |
| AST belirsizlik kodları ham görünüyordu (ör. `FRAMEWORK_GENERATED_ROOT`) | AST motorunun ürettiği kodlar için Türkçe etiketler eklendi; bilinmeyen kod olduğu gibi kalır |
| AST tablosunun son sütunu 1440 px'de kırpılıyordu | View ve belirsizlik sütunlarına genişlik sınırı ve satır kaydırma eklendi |
| Model serbest metindi; geçersiz model ancak sunucuda reddediliyordu | Sunucu izin listesinden seçim |
| Polling 15 sn aralıkla çalışıyor, hata anında veri kayboluyordu | 3 sn aralık; yalnızca bağlantı veya 5xx hatasında yeniden deneme; eski veri uyarıyla korunur |
| H5-03 E2E'nin iki adımı eski sözleşmeye bağlıydı (serbest model alanı, "henüz bağlı değil" metni) | Yeni sözleşmeye güncellendi (30/30) |
| `test_h6_02_success_openapi` yanıt alanlarını sabitliyordu | Eklemeli `generation` alanı eklendi; oluşturma anında `null` olduğu ayrıca doğrulanır |

Belgelenen ancak bu kapsamda değiştirilmeyen konu: refresh token rotasyonu ile çok hızlı art arda yenileme arasındaki yarış (`devir-notlari.md` §3.1).

## 5. Ekran görüntüleri (`evidence/ekran-goruntuleri/`)

| # | Dosya | İçerik |
|---|---|---|
| 01 | `01-yontem-ve-model-secimi.png` | Yöntem, sağlayıcı ve izinli model seçimi; yapılandırılmamış sağlayıcı notu |
| 02 | `02-referans-eksik-uyarisi.png` | Referans yokken başlatma uyarısı |
| 03 | `03-analiz-kuyrukta.png` | Gerçek QUEUED |
| 04 | `04-mukerrer-analiz-409.png` | 409 ve devam eden analiz bağlantısı |
| 05 | `05-analiz-ozeti-uretildi.png` | GENERATED; üretim, doğrulama ve yürütme aşamaları; üretim paneli |
| 06 | `06-ast-bes-metot.png` | Gerçek AST: 5 metot, view, authN/authZ, ayar gözlemleri, çözümlenemeyenler |
| 07 | `07-ast-metot-filtresi.png` | DELETE filtresi |
| 08 | `08-uretilen-pytest-kodu.png` | Pytest kodu ve doğrulama |
| 09 | `09-yurutme-henuz-yok.png` | Yürütme sonucu yok (H7-02) |
| 10 | `10-fallback-acikca-gosterilir.png` | Fallback (sağlayıcı yapılandırılmamış) |
| 11 | `11-basarisiz-analiz.png` | FAILED, güvenli mesaj ve hata kodu |
| 12 | `12-yetkisiz-erisim-engeli.png` | Başka kullanıcının analizi |
| 13 | `13-demo-ayrimi.png` | DEMO rotası ve "Örnek veri" uyarısı |
| 14 | `14-mobil-375-ast.png` | 375 px AST |
| 15 | `15-tablet-768-ozet.png` | 768 px özet |
| 16 | `16-gercek-groq-kota-fallback.png` | Gerçek Groq kota aşımı → fallback |

Ekran görüntülerinde parola, token veya anahtar yoktur. Kullanıcı adları test hesaplarıdır (`e2e_kullanici_*`, `example.test`).


## 7. Gerçek LLM doğrulaması (AC05, 2026-12-03)

| Kapsam | Komut / iş akışı | Sonuç |
|---|---|---|
| H7-01 E2E + gerçek Ollama | `.github/workflows/h7-01-real-llm.yml` → `E2E_REAL_OLLAMA=1 bash e2e/h7-01/run.sh`, [run 47144138979](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47144138979) | **21/21 PASS** (20 ana adım + `LLM-OLLAMA`), konsol hatası 0 |
| `LLM-OLLAMA` | Ollama 0.9.0, `qwen2.5-coder:1.5b`, HYBRID, fallback açık | Fallback **uygulanmadı**; 15/15 LlmCall SUCCESS; istenen = kullanılan sağlayıcı/model (DB, API, arayüz) |
| İlk gerçek koşu | run 47141961095 | 20/21: `LlmCall.model` önekli kaydedildi (`ollama/…`). Kusur düzeltildi (`native_model_name`) ve birim testi eklendi |
| `mvp-integration` (aynı PR başı) | backend, frontend, gerçek Docker + E2E | Başarılı |

Yerelde: `docker run -d -p 127.0.0.1:11434:11434 ollama/ollama:0.9.0 && docker exec <ad> ollama pull qwen2.5-coder:1.5b`
ardından `E2E_REAL_OLLAMA=1 E2E_OLLAMA_MODEL=qwen2.5-coder:1.5b bash e2e/h7-01/run.sh`.
