# H9-03 / #66 — Kontrollü Stres ve Performans Testi Raporu

Bu rapor, TestKalkan'ın Docker Compose yığınının kontrollü bir ortamda yük ve stres altındaki davranışını
inceler. Tüm sayılar ham ölçüm dosyalarından (`veri/`) betikle üretilmiştir; el ile sayı aktarılmamıştır.
Ölçülmeyen veya doğrulanamayan değerler "—" ya da açık bir notla gösterilmiştir.

- **Kapsam:** okuma yükü, bekleme süresiz stres, analiz kuyruğu (Celery), eşzamanlılık durumları, sandbox
  sınırları, worker yeniden başlatma, karma akış, hız sınırı, rapor üretimi, gerçek Ollama ve simüle (stub)
  sağlayıcı, toparlanma ve kayıt bütünlüğü.
- **Asıl veri kümesi:** `veri/tur-3/` (commit `6112944`). Tablolar ve grafikler bu turdan üretilmiştir. Önceki
  turlar ve sonda ayrı tutulmuş, başarısız sonuçları **silinmemiştir** (bkz. §7–8).
- **Düzeltme sonrası doğrulama:** `veri/tur-4/` (PR #133 başı `7520c09`; §7.2 düzeltmesini içerir). Sonuç: 31/32
  PASS. **REC-01 düzeldi; LLM-01 FAIL olarak kaldı.** LLM-01'in nedeni artık bir kusur değil, ölçülmüş bir kapasite
  sınırıdır (§7.6).

## 1. Kontrollü ortam

| Bileşen | Değer (ölçülen, `veri/tur-3/ortam.json`) |
|---|---|
| Çalıştırıcı | GitHub Actions `ubuntu-latest`, 4 vCPU, ~15,3 GiB RAM (CPU modeli tura göre değişir: Intel Xeon 6975P-C / AMD EPYC 9V74) |
| Docker / Compose | Docker Engine 28.0.4, Compose 2.38.2 |
| PostgreSQL / Redis | 16.16 / 7.4.12 |
| Backend | Python 3.12.16, Django 5.2.20, gunicorn `sync`, 4 worker × 1 thread, zaman aşımı 60 sn |
| Worker | Celery 5.7.0, eşzamanlılık 2, `acks_late`, soft/hard limit 540/600 sn |
| Bellek sınırları | backend 1 GiB, worker 2 GiB, postgres 1 GiB, redis 512 MiB, frontend 256 MiB, ollama 4 GiB, sandbox-gate 128 MiB, socket-proxy 64 MiB |
| Sandbox | 768 MiB (takas yok), 1 CPU, 256 PID, toplam 300 sn, test başına 30 sn, `--network none`, salt okunur kök |
| Ollama | 0.9.0, `qwen2.5-coder:1.5b`, CPU |
| Hız sınırları (ürün varsayılanı, değiştirilmedi) | login 10/dk, proje yükleme 30/sa, analiz 60/sa, rapor 30/sa |

Yük üreteci ve hedef aynı makinededir; üretecin CPU tüketimi ayrıca ölçülmüştür (§4.7). Bu ortam üretim ortamı
değildir; sonuçlar mutlak kapasite değil, **aynı koşullarda karşılaştırılabilir** davranış olarak okunmalıdır.

**Güvenlik ve kota koruması:**
- Hedef yalnızca `127.0.0.1`/`localhost`/`::1` olabilir; başka bir adres verilirse betik başlamaz (`safe_target`).
- Groq/Gemini anahtarları iş akışında `unset` edilir; ENV-02 adımı yığında tanımlı olmadıklarını doğrular.
- Kullanıcılar sentetiktir (`h903_` öneki). Parolaları kullanılamaz durumdadır; yalnızca hız sınırı denemesindeki
  kullanıcının parolası rastgele üretilir ve hiçbir dosyaya yazılmaz. JWT'ler container içinde üretilir ve dosyalara
  yazılmaz.
- Yayımlanan veride JWT, `Bearer`, parola ve API anahtarı kalıpları taranmış, hiçbiri bulunmamıştır.
- Hız sınırını aşmak için kullanıcı, IP veya token rotasyonu yapılmamıştır. 15 dakikalık erişim token'ı yalnızca
  süresi dolduğunda aynı kullanıcı için yenilenir.
- Kapalı değerlendirme veri kümesi kullanılmamıştır.

## 2. Araç seçimi ve yöntem

**Araç:** yalnızca Python standart kütüphanesiyle yazılmış bir koşum (`e2e/h9-03/run.py`). Locust veya k6 yerine
bu yolun seçilme nedenleri:

1. Yeni bağımlılık eklenmez; H8-06 temiz kurulum betiği ve H8-05 sandbox sürücüsü aynen yeniden kullanılır.
2. Her isteğin ham gecikmesi kaydedilir (`istekler.csv.gz`). Yüzdelikler, histogram yaklaşımı olmadan ham
   örneklerden hesaplanır.
3. Yükle aynı zaman çizgisinde container istatistikleri, Celery/Redis kuyruğu, ETA yoklaması ve PostgreSQL kayıt
   bütünlüğü ölçülür.

**Ölçüm kuralları** (`e2e/h9-03/metrics.py`, birim testleri `test_metrics.py`):
- Yüzdelikler en yakın sıra yöntemiyle ham örneklerden hesaplanır. P99 yalnızca n ≥ 100 olduğunda verilir.
- Birleşik P95, tekrarların ham örnekleri birleştirilerek hesaplanır; P95'lerin ortalaması alınmaz.
- Throughput = ölçüm penceresinde başlayan istek sayısı / pencere süresi. Isınma ve soğuma pencereleri hariçtir.
- Sınıflandırma: `ok`; `expected` (ör. CON-02'deki 409, RL-01'deki 429); `unexpected_http`; `http_5xx`; `timeout`;
  `connection_error`. Beklenen 409/429 gerçek hatalardan ayrı sayılır.
- Kalıcı bağlantı (keep-alive) kullanılır. Yalnızca GET, sunucunun kapattığı bağlantıda bir kez yeniden denenir.
  POST yeniden denenmez; boşta kalmış bağlantı istekten önce yenilenir.
- Saat olarak `perf_counter` kullanılır.

**Plan** (`e2e/h9-03/plan.json`, seed 903, 50 sentetik hesap):

| Deney | Seviyeler | Süre / tekrar |
|---|---|---|
| Okuma yükü (R), bekleme 0,5–1,5 sn | 1 (taban), 5, 10, 25, 50 VU | 10 sn ısınma + 30 sn ölçüm + 5 sn soğuma, 3 tekrar |
| Stres (S), bekleme yok | 10, 25, 50 VU | 1 tekrar / tur (turlar arası karşılaştırma §4.1) |
| Analiz kuyruğu (Q), RULE_BASED | 1, 5, 10, 25, 50 farklı kullanıcı aynı anda | boşalma sınırı 900 sn |
| Eşzamanlılık (CON) | aynı kullanıcı 3 proje; aynı proje 10 istek; kontrollü hata | — |
| Sandbox (SBX-01/02) | 10 analiz + bellek/süre/PID sondaları; 1/2/4/8 eşzamanlı container × 25 tur | — |
| Worker yeniden başlatma (RST) | 10 analiz kuyruktayken `docker restart` | — |
| Karma (MIX) | 20 okuyucu + 5 analist, 90 sn | — |
| Hız sınırı (RL) | 15 giriş + 10 arka plan okuyucu | — |
| Rapor (REP) | 5 kullanıcı × PDF + JSON | — |
| Gerçek LLM (LLM) | Ollama; soğuk DIRECT_LLM ×1, sıcak DIRECT_LLM ×2, HYBRID ×2, eşzamanlı HYBRID çifti | fallback kapalı |
| Stub (STUB) | gecikme 0 / 0,5 sn/çağrı, 3 tekrar | gerçek Groq/Gemini çağrısı yok |

**Önceden sabitlenmiş durdurma koşulları** (`plan.json`, sonuçlar görüldükten sonra değiştirilmedi):
- Beklenmeyen hata oranı > %5.
- Host'ta kullanılabilir bellek < %10.
- Herhangi bir container belleğinin sınırın > %90'ına çıkması.
- Planlanmamış yeniden başlatma veya OOM.
- Kuyruğun boşalmasının > 900 sn sürmesi.
- Herhangi bir bütünlük ihlali.

Örnekleyici (`docker stats` + `/proc`, ~1–2 sn aralık) bir ihlal görürse o seviyedeki yük durdurulur ve ihlal
kaydedilir.

**Uç noktalar** (kodla doğrulandı: `backend/core/api/urls.py`):
- Okuma karışımı (ağırlık): proje listesi 2, proje ayrıntısı 1, analiz listesi 1, analiz ayrıntısı 3, üretilen
  testler 2, yürütmeler 2, bulgular 1.
- Yazma: `POST /api/projects/`, `/api/reference-requirements/`, `/api/analysis-runs/`,
  `/api/analysis-runs/{id}/reports/`, `/api/auth/login/`.

## 3. Ürün içi ölçüm: aşama süreleri

Analiz hattı aşama sürelerini kendisi kaydeder (`processing_metadata`). Değerler tahmin değil, ölçümdür:

| Alan | Ölçülen aralık |
|---|---|
| `timings.ast_ms` | AST analizi |
| `timings.static_scan_ms` | statik güvenlik taraması |
| `timings.generation_ms` | test üretimi (doğrulama dahil) |
| `timings.llm_ms` | model çağrılarının gecikme toplamı |
| `timings.validation_ms` | statik doğrulama ve teknik onarım |
| `timings.persist_ms` | veritabanına yazım |
| `execution.prepare_ms` | Docker erişim denetimi ve çalışma alanı hazırlığı |
| `execution.wall_ms` | sandbox container'ının toplam süresi |
| `execution.security_ms` | yürütme sonrası güvenlik analizi |

İlgili kod ve testler:
- Kod: `backend/core/tasks.py`, `backend/core/generation/service.py`, `backend/core/test_execution.py`.
- Testler: `backend/core/tests/test_h9_03_stage_timings.py`.
- Bu alanlar API'ye açılmaz; `_EXEC_SAFE_KEYS` listesinde değildir.
- Süreler `perf_counter` ile ölçülür. Böylece zaman aşımı testlerinin sahte `monotonic` saat dizisi tüketilmez
  (§7.3).

## 4. Sonuçlar (tur-3)

Tur-3 (CI run 51360904131, AMD EPYC 7763, 4 vCPU). Bütün tablolar `veri/tur-3/tablolar.md` ile aynıdır.
Grafikler: `grafikler/01`–`07`.

**Adımlar:** 32 adımın 30'u PASS. LLM-01 ve REC-01 FAIL; ikisinin nedeni de aynı yeni ürün kusurudur
(§7.2, düzeltildi). Adım listesi: `veri/tur-3/tablolar.md`.

Düzeltme sonrası tur-4'te 32 adımın 31'i PASS. REC-01 PASS oldu. LLM-01, eşzamanlı gerçek-LLM kapasite sınırı
nedeniyle FAIL kaldı (§7.6).

### 4.1 Okuma yükü, stres ve karma akış

| Senaryo | Tekrar | İstek | Throughput (istek/sn) | Ortalama | P50 | P95 | P99 | Min | Max | Başarı | Beklenmeyen | 429 | 5xx | Zaman aşımı | Bağlantı hatası |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | pooled | 91 | 1.011 | 11.5 | 12.18 | 15.92 | — | 5.27 | 27.5 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R5 | pooled | 437 | 4.856 | 11.84 | 11.48 | 16.79 | 69.35 | 4.32 | 86.81 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R10 | pooled | 884 | 9.822 | 11.28 | 11.62 | 16.53 | 22.72 | 4.31 | 74.87 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R25 | pooled | 2220 | 24.667 | 11.46 | 11.59 | 17.03 | 23.41 | 3.88 | 105.03 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R50 | pooled | 4478 | 49.756 | 11.51 | 11.7 | 18.26 | 23.59 | 3.74 | 134.64 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S10 | pooled | 7114 | 237.133 | 42.14 | 39.16 | 65.97 | 118.91 | 15.02 | 265.17 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S25 | pooled | 7105 | 236.833 | 105.54 | 97.95 | 152.59 | 236.90 | 62.57 | 391.87 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S50 | pooled | 7542 | 251.4 | 198.79 | 186.84 | 274.82 | 372.55 | 143.99 | 541.91 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| MIX-read | 1 | 1776 | 19.733 | 20.43 | 18.09 | 38.85 | 94.55 | 4.7 | 327.2 | 100.00% | 0 | 0 | 0 | 0 | 0 |

Okuma yükü tekrarları arasındaki değişkenlik:

| Senaryo | Tekrar P95 değerleri (ms) | Tekrarlar arası P95 SD (ms) | Tekrar throughput |
|---|---|---|---|
| R1 | 18.97, 15.92, 15.88 | 1.77 | 1.0, 1.067, 0.967 |
| R5 | 16.79, 16.94, 16.59 | 0.18 | 4.9, 4.8, 4.867 |
| R10 | 17.36, 16.36, 16.49 | 0.54 | 9.733, 9.833, 9.9 |
| R25 | 16.9, 16.57, 18.68 | 1.14 | 24.4, 25.067, 24.533 |
| R50 | 18.09, 17.93, 18.97 | 0.56 | 49.8, 49.633, 49.833 |
| RL-read | [25.05] | — | — |
| REC5 | [15.94] | — | — |

Turlar arası tekrar edilebilirlik (birleşik ham örneklem; yük üreteci ve kod aynı, çalıştırıcı CPU'su farklı):

| Ölçüm | tur-1 (Intel Xeon 6975P-C) | tur-2 (Intel Xeon 6975P-C) | tur-3 (AMD EPYC 7763) |
|---|---|---|---|
| R50 throughput / P95 | 49,98 istek/sn / 12,63 ms | 49,93 / 13,11 ms | 49,76 / 18,26 ms |
| S10 throughput / P95 | 384,0 / 38,34 ms | 367,7 / 39,94 ms | 237,1 / 65,97 ms |
| S50 throughput / P95 / P99 | 380,9 / 171,22 / 198,87 ms | 378,2 / 167,75 / 206,14 ms | 251,4 / 274,82 / 372,55 ms |
| 50 eşzamanlı analiz: son koşunun bitişi | 78,57 sn | 79,35 sn | 118,58 sn |

- Aynı CPU'da (tur-1 ve tur-2) değerler %1–5 içinde tekrarlanıyor.
- Tur-3'teki CPU (EPYC 7763) daha yavaş; doygunluk throughput'u ~%35 düşük.
- Mutlak kapasite çalıştırıcıya bağlıdır; davranış biçimi aynıdır.

Hiçbir seviyede beklenmeyen hata, 5xx, zaman aşımı veya bağlantı hatası yok (toplam 29 871 okuma/stres isteği: 8 110 okuma + 21 761 stres).
Durdurma koşullarının hiçbiri tetiklenmedi.

Karma akış (MIX-01):
- Okuma P95 38,85 ms (yalnız okuma R25: 17,03 ms).
- 40/40 analiz tamamlandı.
- Arayüz yoklaması P95 43,07 ms.

### 4.2 Celery kuyruğu ve analiz durumu

| Seviye | Koşu | COMPLETED | Üretim kuyruk bekleme P50/P95 (sn) | Yürütme kuyruk bekleme P50/P95 (sn) | Toplam tamamlanma P50/P95/Max (sn) | Son koşunun bitişi (sn) |
|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 0.01 / 0.01 | 0.02 / 0.02 | 3.84 / 3.84 / 3.84 | 3.84 |
| 5 | 5 | 5 | 1.15 / 2.25 | 3.53 / 5.81 | 9.08 / 12.08 / 12.08 | 12.12 |
| 10 | 10 | 10 | 2.06 / 4.96 | 9.36 / 13.89 | 16.08 / 23.03 / 23.03 | 23.11 |
| 25 | 25 | 25 | 7.04 / 12.13 | 26.44 / 39.56 | 38.38 / 56.37 / 58.58 | 58.85 |
| 50 | 50 | 50 | 13.65 / 25.34 | 57.51 / 84.73 | 75.60 / 114.64 / 117.88 | 118.58 |

Her seviyede bütün analizler kabul edildi ve COMPLETED oldu. Her seviyede:
- 17 test (16 PASS + bilinen 1 FAIL, DST-04).
- Kayıp, yinelenen görev kimliği, açık yürütme satırı ve sahiplik karışması yok.
- Yük sonrası izolasyon (Q-ISO): 20 çapraz kullanıcı isteğinin hepsi 404.

Eşzamanlılık durumları:
- **CON-01:** aynı kullanıcının 3 projesi → 3×201, hepsi COMPLETED.
- **CON-02:** aynı projeye 10 istek → tam 1×201 ve 9×409 `active_run_exists`; tek kayıt.
- **CON-03:** endpoint içermeyen proje → FAILED/`AST_NO_ENDPOINTS`; aynı anda koşan 4 analiz COMPLETED.

Worker yeniden başlatma (RST-01):
- Kuyrukta 10 analiz varken worker 3,54 sn'de yeniden başladı.
- 10/10 COMPLETED, en büyük deneme numarası 1 (yinelenen yürütme yok).

Kuyruk davranışı:
- Bekleme süresi analiz sayısıyla doğrusal büyüyor (worker eşzamanlılığı 2).
- 50 analizde yürütme kuyruğu bekleme P95 84,73 sn; toplam tamamlanma P95 114,64 sn.

### 4.3 Hat aşamalarının süreleri (RULE_BASED)

| Aşama | Taban (yük yok) (n=3) medyan / P95 / max (ms) | 10 eşzamanlı (n=10) medyan / P95 / max (ms) | 50 eşzamanlı (n=50) medyan / P95 / max (ms) |
|---|---|---|---|
| AST analizi | 49 / 172 / 172 | 63 / 88 / 88 | 50 / 120 / 151 |
| Statik güvenlik taraması | 697 / 887 / 887 | 803 / 1124 / 1124 | 793 / 982 / 1407 |
| Test üretimi (doğrulama dahil) | 104 / 112 / 112 | 116 / 189 / 189 | 129 / 192 / 314 |
|   └ doğrulama | 85 / 86 / 86 | 95 / 156 / 156 | 102 / 159 / 175 |
|   └ model çağrıları | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Kayıt (DB) | 34 / 35 / 35 | 40 / 65 / 65 | 41 / 55 / 64 |
| Sandbox hazırlığı | 42 / 56 / 56 | 49 / 64 / 64 | 52 / 72 / 75 |
| Sandbox yürütmesi | 1735 / 1791 / 1791 | 1972 / 2090 / 2090 | 2099 / 2421 / 2508 |
| Güvenlik analizi (yürütme sonrası) | 1083 / 1112 / 1112 | 1261 / 1354 / 1354 | 1260 / 1678 / 1717 |

Yük yokken RULE_BASED analizin baskın aşamaları:
- sandbox yürütmesi ~1,7 sn;
- güvenlik analizi ~1,1 sn;
- statik tarama ~0,7 sn.

AST analizi, üretim ve doğrulama 0,1 sn civarındadır. Yük altında aşama süreleri %10–40 artıyor (CPU paylaşımı).
Asıl gecikme kaynağı kuyrukta beklemedir (§4.2).

### 4.4 Kaynak kullanımı

| Servis | Örnek | CPU ort. (%) | CPU tepe (%) | Bellek ort. (MiB) | Bellek tepe (MiB) | Sınır (MiB) | Tepe / sınır |
|---|---|---|---|---|---|---|---|
| backend | 1266 | 16.6 | 325.4 | 366 | 435 | 1024 | 0.424 |
| worker | 1266 | 16.5 | 293.5 | 415 | 899 | 2048 | 0.439 |
| postgres | 1266 | 4.0 | 70.4 | 59 | 68 | 1024 | 0.067 |
| redis | 1266 | 1.3 | 8.0 | 5 | 8 | 512 | 0.016 |
| frontend | 1266 | 0.4 | 8.9 | 6 | 10 | 256 | 0.038 |
| ollama | 1266 | 100.7 | 208.4 | 941 | 1481 | 4096 | 0.361 |
| sandbox | 24 | 82.3 | 100.9 | 37 | 52 | 768 | 0.068 |
| sandbox-gate | 1266 | 4.4 | 54.9 | 20 | 32 | 128 | 0.254 |
| socket-proxy | 1266 | 0.6 | 15.7 | 5 | 10 | 64 | 0.162 |

Host: en düşük kullanılabilir bellek oranı 0.741; en yüksek load1 12.92; yük üretecinin toplam CPU süresi 26.5 sn.

- Hiçbir container bellek sınırının %50'sini aşmadı. Plansız yeniden başlatma veya OOM yok
  (`docker-olaylari.json`).
- `sandbox` satırı kısa ömürlü container'lardan yalnızca örnekleme anına denk gelenleri içerir.
- Backend CPU tepe değeri ~325 %'tür (4 çekirdekte ~3,3 çekirdek), stres aşamasında ölçüldü.

### 4.5 Üç üretim yönteminin karşılaştırması: gerçek ve simüle **ayrı**

**Gerçek ölçüm, yerel Ollama:**

Model: `qwen2.5-coder:1.5b` (Ollama, CPU). Planlanan koşu: 7, başlayan: 7. Toplam gerçek çağrı: 85.

| Koşu | Etiket | Yöntem | Durum | Çağrı | Model çağrıları (sn) | Çağrı başına (sn) | Doğrulama (ms) | Üretim toplam (sn) | Fallback |
|---|---|---|---|---|---|---|---|---|---|
| 164 | cold | DIRECT_LLM | COMPLETED | 17 | 342.9 | 20.2 | 22 | 349.6 | False |
| 165 | warm | DIRECT_LLM | COMPLETED | 17 | 331.3 | 19.5 | 21 | 331.3 | False |
| 166 | warm | DIRECT_LLM | COMPLETED | 17 | 331.9 | 19.5 | 21 | 332.0 | False |
| 167 | warm | HYBRID | COMPLETED | 17 | 332.0 | 19.5 | 40 | 332.1 | False |
| 168 | warm | HYBRID | COMPLETED | 17 | 330.9 | 19.5 | 40 | 331.0 | False |
| 169 | concurrent | HYBRID | ANALYZING | 0 | — | — | — | — | — |
| 170 | concurrent | HYBRID | ANALYZING | 0 | — | — | — | — | — |

- Gerçek Ollama ile DIRECT_LLM ve HYBRID neredeyse aynı sürededir (~331 sn). İkisi de 17 çağrı yapar ve çağrı
  başına ~19,5 sn harcar. RULE_BASED ise 0,1 sn civarındadır.
- Soğuk yükleme ek maliyeti ~11 sn'dir (342,9 − 331,3).
- Fallback hiç uygulanmadı (`fallback_enabled=false`); istenen ve kullanılan model aynıdır.
- Eşzamanlı çift (169, 170) ürünün görev süre sınırını (540 sn) aştı ve tamamlanamadı (§7.2).
- Grafik 06'da bu iki koşu ölçülmediği için **gösterilmez**. Grafik, 169/170 çıkarılmış veriden üretildi.

**Simüle ölçüm, gerçek Groq/Gemini çağrısı yok:**

Etiket: `STUB (groq/openai/gpt-oss-120b)` — SİMÜLE; gerçek Groq/Gemini çağrısı yok.

| Yöntem | Stub gecikmesi (sn/çağrı) | n | Üretim medyan (ms) | Doğrulama medyan (ms) | Çağrı |
|---|---|---|---|---|---|
| RULE_BASED | — | 3 | 107 | 85 | 0 |
| DIRECT_LLM | 0.0 | 3 | 21 | 19 | 17 |
| HYBRID | 0.0 | 3 | 39 | 19 | 17 |
| DIRECT_LLM | 0.5 | 3 | 8527 | 22 | 17 |
| HYBRID | 0.5 | 3 | 8543 | 20 | 17 |

- Stub, container içinde `build_client` yerine geçer ve geçerli pytest kodu döndürür.
- Yalnızca ürün hattının ek yükünü gösterir: 17 çağrıda ~20–40 ms, doğrulama ~20 ms. Kalan süre seçilen
  parametredir (0,5 sn × 17 = 8,5 sn).
- Gerçek bulut gecikmesi veya kota davranışı hakkında bilgi vermez.

### 4.6 Sandbox, zaman aşımı ve canlı ilerleme (ETA)

SBX-01, yük altında 10 analiz koşarken:
- Bellek sondası OOM ile bitti (137, `oom_killed=true`).
- Uyku sondası host tarafından 10,2 sn'de öldürüldü.
- cgroup sınırları uygulandı: `memory.max=805306368`, `memory.swap.max=0`, `pids.max=256`,
  `cpu.max=100000 100000`.
- PID taşkını 255 süreçte `EAGAIN` ile durdu.
- Container veya çalışma alanı kalmadı; 10/10 analiz COMPLETED.

SBX-02 stdin/nonce teslimi (düzeltme sonrası, aynı koşullar):

| Kip | Eşzamanlı başlangıç (k) | Container | Teslim | Çıktı hiç gelmedi | Boş stdin |
|---|---|---|---|---|---|
| close_now | 1 | 25 | 25 | 0 | 0 |
| hold | 1 | 25 | 25 | 0 | 0 |
| product | 1 | 25 | 25 | 0 | 0 |
| close_now | 2 | 50 | 50 | 0 | 0 |
| hold | 2 | 50 | 50 | 0 | 0 |
| product | 2 | 50 | 50 | 0 | 0 |
| close_now | 4 | 100 | 100 | 0 | 0 |
| hold | 4 | 100 | 100 | 0 | 0 |
| product | 4 | 100 | 100 | 0 | 0 |
| close_now | 8 | 200 | 106 | 94 | 0 |
| hold | 8 | 200 | 200 | 0 | 0 |
| product | 8 | 200 | 200 | 0 | 0 |

Geride kalan container: 0

ETA (`veri/tur-3/eta-analizi.json`):
- 689 yoklama örneğinden yalnızca yürütme sırasında ve en az 3 test süresi gözlendikten sonra 6 ETA üretildi.
- Hata: medyan 1,41 sn, en büyük 2,01 sn; 6/6 hafif düşük tahmin.
- İlerleme yüzdesi hiç geri gitmedi.
- Yük altında EXECUTING durumundaki örneklerin büyük çoğunluğunda (532 örnekten 526'sında) yürütme hâlâ Celery
  kuyruğunda bekliyordu ve ETA yoktu. Ürün bu durumda uydurma değer göstermez (tasarım gereği). Öneri: §7.5.

### 4.7 Hız sınırı, raporlar, yük üreteci

- **RL-01:** 15 girişten ilk 10'u 200, sonraki 5'i 429 + `Retry-After: 57`. Bu bir sistem hatası değil, ürün
  varsayılanı olan 10/dk sınırıdır. Arka plandaki 195 okuma isteğinde hata yok.
- **REP-01:** 5 kullanıcı aynı anda rapor üretti.
  - PDF medyan 841 ms, max 958 ms.
  - JSON medyan 53 ms.
  - İndirmelerin hepsi 200 ve boş değil.
- **Yük üreteci:** toplam 26,5 sn CPU (deney ~85 dk); okuma seviyelerinde ≤ 0,02 çekirdek. Ölçümleri
  sınırlamadığı değerlendirildi.

## 5. Darboğaz analizi

1. **Okuma ve stres: gunicorn `sync` worker sayısı (4) ve backend CPU'su.**
   - Bekleme süresiz yükte throughput 10, 25 ve 50 VU'da sabit kalıyor (tur-1/2: ~370–380, tur-3: ~240–250
     istek/sn).
   - Gecikme ise VU sayısıyla doğrusal büyüyor (Little yasası: 50 / 251,4 ≈ 199 ms = ölçülen ortalama 198,8 ms).
   - Bu, sabit sayıda sunucu kanalında kuyruklanmadır. 4 sync worker × ~16 ms hizmet süresi ≈ 250 istek/sn
     (tur-3).
   - Aynı anda backend CPU tepe değeri ~%325'tir; postgres %70'in, redis %8'in altında kalıyor. Darboğaz
     veritabanı değil, uygulama sunucusudur.
   - Gerçekçi okuma yükünde (≤ 50 VU, bekleme 0,5–1,5 sn) P95 ≤ 18,3 ms ve hata yoktur; sistem bu seviyelerde
     zorlanmıyor.
2. **Analiz akışı: worker eşzamanlılığı (2) ve RULE_BASED hattının sabit maliyeti.**
   - Tek analiz ~3,8 sn sürüyor; bunun ~1,7 sn'si sandbox, ~1,1 sn'si güvenlik analizi, ~0,7 sn'si statik taramadır.
   - 50 eşzamanlı analiz ~119 sn'de bitti (≈ 50 × ~4,7 sn / 2 slot). Kuyruk bekleme süresi toplam sürenin
     çoğunu oluşturuyor.
   - Kuyruk derinliği büyürken kayıp, tekrar veya tutarsızlık yok.
3. **Gerçek LLM: Ollama (CPU) çağrı süresi.**
   - Analiz başına 17 çağrı × ~19,5 sn ≈ 331 sn sürüyor; LLM yöntemlerinde süre tamamen model çağrısıdır.
   - İki analiz aynı anda Ollama'yı paylaşınca çağrı ~45 sn'ye çıktı. Her analiz Celery görev sınırını (540 sn)
     aştı (§7.2).
   - Bu ortamda gerçek-LLM yöntemleri için en fazla 1 eşzamanlı analiz kapasitesi vardır.

Darboğazlar H8-04 logları (`olaylar.jsonl.gz`: `ast.analysis.completed`, `generation.*`, `llm.retry`,
`sandbox.container.*`, Celery sınır uyarıları) ve kaynak ölçümleri (`kaynaklar.csv.gz`, `host.csv`) üzerinden
belirlendi.

## 6. Toparlanma ve bütünlük

Yük bittikten sonra (REC-01, tur-3):
- Redis kuyruğu 0'a indi; sandbox container'ı kalmadı; plansız yeniden başlatma veya OOM yok.
- Okuma yükü (5 VU) P95 15,94 ms; yük öncesi 16,79 ms. Gecikme yük öncesi düzeyine döndü.

REC-01 yine de **FAIL**: 169 ve 170 numaralı analizler ANALYZING (aktif) durumunda kaldı. Bunlar, Celery'nin sert
süre sınırı (600 sn) görevi öldürdükten sonra durumu güncellenmeyen LLM analizleridir (§7.2, düzeltildi).
- INT-01 (kayıp kayıt, yinelenen görev kimliği/yürütme satırı, sahiplik) PASS'tir. Bu iki aktif kayıt aynı adımın
  ayrıntısında görünür: `active_runs: [169, 170]`.
- INT-02: 170/170 koşunun H8-04 log zinciri izin verilen geçişlerden oluşuyor; zincir kopukluğu yok; son durum
  veritabanıyla aynı.

Düzeltme sonrası tur-4'te REC-01 **PASS**: aktif analiz 0, Redis kuyruğu 0, sandbox artığı yok. Yük sonrası
okuma P95'i 17,5 ms, yük öncesi 16,69 ms (§7.6).

Tur-2'de aynı adımlar (REC-01, INT-01, INT-02) PASS'tir. O turda eşzamanlı LLM çifti, deney altyapısı kusuru
nedeniyle hiç başlamamıştı (§7.4).

## 7. Bulgular, düzeltmeler ve öneriler

### 7.1 Ürün kusuru — eşzamanlı sandbox başlangıcında olay akışının kaybı (Q-10) — **düzeltildi**

**Belirti (tur-1, `veri/tur-1/`, Q-10):** 10 eşzamanlı analizden 2'si (koşu 14 ve 15) aynı anda (12:41:10.307)
yürütmeye girdi ve ikisi de `EXECUTION_COLLECTION_FAILED` ile bitti.
- Container çıkış kodu 1'di; bu, pytest'in "en az bir test başarısız" kodudur. Yani testler gerçekten koştu.
- Ancak hiçbir protokol olayı host'a ulaşmadı (`collected = None`).
- Tur-2'de aynı adım geçti: hata aralıklıdır.

**Hipotez ve sınama (SBX-02 sondası, `veri/sonda-1/`, CI run 51357927774):** Üretimdeki `docker run` argv'si ve
worker → sandbox-gate → socket-proxy yolu aynen kullanıldı. Container nonce'u eklentiyle aynı biçimde ham fd 0'dan
okuyup yazdı. Her eşzamanlılık düzeyi için 25 tur koşuldu.

| Kip | k=1 | k=2 | k=4 | k=8 |
|---|---|---|---|---|
| Düzeltme öncesi ürün davranışı: nonce yaz, stdin'i hemen kapat | 25/25 | 50/50 | **92/100** | **91/200** |
| stdin, container'ın ilk çıktısına kadar açık | 25/25 | 50/50 | 100/100 | 200/200 |

- Kayıplarda container nonce'u almış ve normal çıkmıştı (çıkış kodu 0), ama **çıktısı host'a hiç ulaşmadı**.
- Boş stdin hiç görülmedi (0/375).
- Dolayısıyla ilk hipotez ("nonce container'a ulaşmıyor") **reddedildi**. Gerçek neden şudur: host stdin'i yarı
  kapattığında (EOF), socket-proxy (Go `httputil.ReverseProxy`) yükseltilmiş (101) attach bağlantısında bir yön
  bitince **iki yönü birden** kapatıyor. EOF container'ın ilk çıktısından önce ulaşırsa stdout akışı kayboluyor.
- Çıkış kodu ayrı `wait` API'siyle geldiği için durum toplama hatası gibi görünüyordu.
- Kayıp oranı eşzamanlılıkla artıyor; bu da yük altında ortaya çıkmasını açıklıyor.

**Düzeltme (`f433bf7`, `backend/core/sandbox/runner.py`):**
- stdin container çalışırken kapatılmaz. Nonce yazılıp `flush` edilir; stdin ancak çıktı bitince kapatılır.
  Aynı değişiklik `run_command` (`check --deploy`) yolunda da yapıldı, çünkü orada da aynı gizli risk vardı.
- **Güvenlik mekanizması değişmedi.** Nonce yalnızca stdin ile gider (ortam değişkeni veya `inspect` yoluyla
  görünmez). Eklenti nonce'u okuduktan sonra fd 0'ı `/dev/null`'a çevirir. Kapı politikası, socket-proxy izin
  listesi ve container kısıtları aynıdır.

**Regresyon testi:** `backend/core/tests/test_h9_03_sandbox_stdin.py`.
- Sahte süreç, yarı kapatmayı desteklemeyen proxy davranışını birebir modeller.
- Düzeltme öncesi kodda 2/2 test FAIL, düzeltme sonrası 2/2 PASS (yerel olarak doğrulandı). CI'da tam backend
  paketiyle birlikte koşar.

**Gerçek ortamda tekrar ölçüm (tur-3):** Aynı turda, aynı çalıştırıcıda:
- düzeltme öncesi davranış (`close_now`) k=8'de **106/200** teslim etti (94 kayıp);
- ürünün düzeltilmiş yolu (`product`, gerçek `SandboxRunner.run`) bütün düzeylerde **375/375** teslim etti;
- Q-10 ve Q-50 dahil bütün kuyruk seviyeleri PASS.

Ayrıntılı tablo §4.6'dadır.

### 7.2 Ürün kusuru: LLM çağrısında görev süre sınırının "bağlantı hatası" sayılması — **düzeltildi**

**Belirti (tur-3, LLM-pair):**
- İki eşzamanlı HYBRID analiz (169, 170) 540 sn'de Celery yumuşak süre sınırına ulaştı.
- `SoftTimeLimitExceeded`, Ollama'ya giden HTTP okuması sırasında geldi.
- LiteLLM onu `APIConnectionError` içine sardı. İstemci `llm.retry error_kind=connection` ile yeniden denedi
  (`olaylar.jsonl.gz`, 15:58:47).
- Görevin `TASK_TIMEOUT` işleyicisi hiç çalışmadı. 600 sn'de sert sınır görevi öldürdü (`TimeLimitExceeded(600)`).
- Analiz kaydı **ANALYZING (aktif)** durumunda kaldı. Bu, projenin yeni analiz başlatmasını engeller
  (tek aktif analiz kısıtı). REC-01 bu yüzden FAIL oldu.

**Kök neden doğrulaması:** Gerçek LiteLLM ile yerel deneme: HTTP katmanı `SoftTimeLimitExceeded` attığında zincir
`APIConnectionError → OllamaError → SoftTimeLimitExceeded` oluyor. Mevcut sınıflandırıcı bunu "connection" olarak
görüyor. H6-02'deki test yalnızca istisnanın doğrudan atıldığı durumu kapsıyordu.

**Düzeltme (`backend/core/generation/providers.py`):**
- İstisna zinciri (`__cause__`, `__context__`, `original_exception`) taranır; içinde `SoftTimeLimitExceeded` varsa
  yeniden denenmeden yükseltilir.
- Böylece görevin mevcut işleyicisi kaydı `FAILED/TASK_TIMEOUT` yapar.
- Diğer bağlantı hatalarının yeniden denenmesi değişmedi.

**Regresyon testi:** `backend/core/tests/test_h9_03_soft_time_limit.py`.
- Sarmalama 3 biçimde modellendi: `__context__`, `__cause__`, `original_exception`.
- Düzeltme öncesi 3/3 FAIL, sonrası PASS. "Düz bağlantı hatası hâlâ 2 kez yeniden denenir" testi de var.
- İlgili H6-02/H8-03 testleriyle birlikte 61 test PASS.

**Düzeltme sonrası gerçek ölçüm (tur-4, §7.6):**
- Aynı eşzamanlı çift (168, 169), 540 sn'de `generation.timeout` olayıyla sonlandı ve durumu
  `ANALYZING → FAILED/TASK_TIMEOUT` oldu.
- Bağlantı hatası diye yeniden deneme olmadı (`error_kind=connection` 0 kez). Sert sınır
  (`TimeLimitExceeded(600)`) hiç tetiklenmedi.
- REC-01 PASS oldu. Düzeltmenin hedefi, yani aktif kalan kayıt sorunu, gerçek stres deneyinde doğrulandı.

**Sınırlama:**
- Sert sınırla öldürülen bir görevin kaydı (başka bir nedenle) yine aktif kalabilir; bunu kapatan genel bir
  "takılı kayıt" toparlayıcısı yoktur (öneri 4).

### 7.3 CI'da bulunan test yalıtımı regresyonu (tur-1) — düzeltildi

İlk aşama süresi ölçümü `time.monotonic` kullanıyordu. İki zaman aşımı testi bu saati sahte bir diziyle
değiştirdiği için ek çağrılar diziyi tüketti; sonuç `EXECUTION_TIMEOUT` yerine `EXECUTION_ERROR` oldu. Ayrıca D-08
regresyon testi `_validate`'i tek argümanlı bir sahteyle değiştiriyordu.

Düzeltme (`244a6fb`):
- Yeni ölçümler `perf_counter` kullanır.
- `_validate` önceki çağrı biçimiyle çağrılır.

Test beklentileri değiştirilmedi. CI sonucu: backend 1511 → 1514 passed, 0 failed.

### 7.4 Deney altyapısı kusurları — düzeltildi, olumsuz sonuçlar korundu

| Bulgu | Etki | Düzeltme |
|---|---|---|
| CON-03 (tur-1 FAIL): "fixture verisi çıkarılmış" girdi hata üretmedi; koşu COMPLETED oldu | Kontrollü hata girdisi uygun değildi | Endpoint içermeyen proje (ürün bunu `AST_NO_ENDPOINTS` ile sınıflandırır). Tur-2/3: hatalı koşu FAILED/AST_NO_ENDPOINTS, diğer 4 koşu COMPLETED |
| INT-02 (tur-1 FAIL): iki log anlık görüntüsü birleştirilince her satır iki kez sayıldı | Sahte "zincir kopukluğu"; geçersiz geçiş yoktu | Birebir aynı satırlar bir kez sayılır. Tur-2: 186/186 koşu, geçersiz geçiş ve kopukluk yok |
| LLM aşaması (tur-1 ve tur-2; LLM-01 yanlışlıkla PASS) | 15 dk'lık token gerçek LLM bekleyişinde doldu: yoklamalar 401 aldı (tur-2: 367), eşzamanlı çift 401 ile başlamadı. Boşta kalan bağlantıya giden POST `connection_error` aldı: sıcak tekrarların ilki başlamadı | Token süresi dolunca aynı kullanıcı için yenilenir; boştaki bağlantı POST'tan önce yenilenir; LLM-01 planlanan koşu sayısını da şart koşar (`6112944`) |

Okuma, stres ve kuyruk aşamalarında iki turda da 401 veya bağlantı hatası yoktur. LLM dışındaki ölçümler bu
kusurlardan etkilenmemiştir.

### 7.5 Öneriler (uygulanmadı; ürün varsayılanı değiştirme yetkisi ekip kararıdır)

1. **Eşzamanlı gerçek-LLM analizleri:**
   - CPU Ollama'da analiz başına ~331 sn ölçüldü; görev sınırı 540 sn.
   - İki eşzamanlı analiz sınırı aşıyor. Şu seçenekler değerlendirilmeli: LLM analizlerini ayrı bir kuyrukta
     tek eşzamanlılıkla işlemek, görev sınırını yöntem/çağrı sayısına göre belirlemek, ya da kullanıcıya önceden
     süre uyarısı göstermek.
2. **Okuma kapasitesi:**
   - Gerçekçi yükte gerek yok.
   - Bekleme süresiz yükte throughput gunicorn worker sayısıyla sınırlı. Gerekirse `GUNICORN_WORKERS` ya da
     `gthread` + thread sayısı, aynı deneyle önce/sonra ölçülerek ayarlanmalı.
3. **Kuyruk sırası ve ETA:**
   - Kuyrukta bekleyen analiz için ETA yok.
   - Arayüzde "kuyrukta N. sırada" bilgisi (ölçülmüş, uydurma olmayan) kullanıcı deneyimini iyileştirir.
4. **Takılı kayıt toparlayıcısı:**
   - Sert süre sınırı veya worker çökmesi sonrası aktif kalan kayıtlar için periyodik bir denetim olmalı:
     `started_at` + sınır aşılmışsa kayıt `FAILED/TASK_TIMEOUT` yapılmalı.
   - Bu iş H9-05 (sağlamlık) kapsamında değerlendirilebilir.
5. **Statik tarama + güvenlik analizi (~1,8 sn/analiz):** RULE_BASED hattının en pahalı kalemleri.
   Önbellekleme/paralelleştirme ancak ölçümle ve güvenlik kapsamını daraltmadan düşünülmeli.

### 7.6 Düzeltme sonrası stres doğrulaması (tur-4) ve kalan LLM-01 sonucu

PR #133'ün son başı (`7520c09`) üzerinde `h9-03-stress` iş akışı kendiliğinden yeniden koştu: CI run
[51380291830](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51380291830).
- **Koşu bilgisi:** Pull request birleştirme ref'i, AMD EPYC 7763, 4 vCPU. Kod ve plan tur-3 ile aynıdır; ek olarak
  §7.2 düzeltmesini içerir.
- **Sonuç:** 32 adımın 31'i PASS. İş akışının sonucu **FAIL**'dir, çünkü LLM-01 başarısız oldu.
- **Zamanlama:** PR #133, bu koşu bitmeden birleştirildi. Bu bölüm o doğrulama açığını kapatır. Sonuçlar
  değiştirilmeden işlenmiştir.

| Adım | tur-3 (düzeltme öncesi) | tur-4 (düzeltme sonrası) | Açıklama |
|---|---|---|---|
| REC-01 | FAIL: 169, 170 ANALYZING'de kaldı | **PASS**: aktif analiz 0, kuyruk 0, sandbox artığı yok, plansız yeniden başlatma/OOM yok | §7.2 düzeltmesi doğrulandı |
| INT-01, INT-02 | PASS | PASS | Kayıp veya yinelenen kayıt yok; durum geçişleri izinli |
| Q-10, SBX-02 | PASS | PASS | §7.1 düzeltmesi bu turda da geçerli |
| LLM-01 | FAIL | **FAIL** | Eşzamanlı çift 540 sn sınırında `FAILED/TASK_TIMEOUT` ile bitti |

**LLM-01 neden hâlâ FAIL:**
- **Ölçütü değiştirmedik:** LLM-01 her gerçek çağrının başarılı olmasını ister ve bu ölçüt değiştirilmedi.
- **Sıcak tekil ölçümler:**
  - DIRECT_LLM: 164 ve 165 (334,8 sn ve 334,7 sn).
  - HYBRID: 166 ve 167 (336,9 sn ve 336,2 sn).
  - Her biri 17 çağrı, çağrı başına ~19,7 sn; fallback yok.
- **Eşzamanlı çift:** Aynı CPU'daki tek Ollama örneği çağrıları paylaşınca iki analizin süresi uzar ve
  540 sn'lik görev sınırını aşar.
- **Ürün davranışı doğrudur:**
  - Analiz temiz biçimde `TASK_TIMEOUT` ile biter.
  - Kayıt aktif kalmaz.
  - Kullanıcı yeniden deneyebilir.
  - Yük sonrası okuma P95'i 17,5 ms; yük öncesi 16,69 ms.

**Değerlendirme:** Bu bir kapasite sınırıdır, ayrı bir yazılım kusuru değildir. Varsayılan Compose yapılandırmasında
şu koşullar bir arada olunca iki gerçek-LLM analizi aynı anda tamamlanamaz:
- CPU'da çalışan Ollama;
- `qwen2.5-coder:1.5b` modeli;
- worker eşzamanlılığı 2;
- görev sınırı 540 sn.

Kapasite sınırının seçenekleri §7.5 öneri 1'dedir: ayrı LLM kuyruğu, çağrı sayısına göre süre sınırı veya
kullanıcıya süre uyarısı. Seçenekler ürün varsayılanlarını değiştirdiği için ekip kararına bırakıldı ve Hafta 10'a
taşındı. Bu sonuç bir darboğaz olarak raporlanır; başarılı gösterilmez.

Turlar arası okuma ve stres tekrarı (aynı CPU modeli, tur-3 → tur-4):
- R50: 49,76 → 49,71 istek/sn; P95 18,26 → 19,12 ms.
- S50: 251,4 → 244,5 istek/sn; P95 274,82 → 263,67 ms.
- Değerler aynı çalıştırıcı sınıfında %4 içinde tekrarlandı.

Teslim dizini: `veri/tur-4/` (`tablolar.md`, `h9-03-ozet.json`, ham dosyalar). Grafikler tur-3 verisinden
üretilmiştir ve değiştirilmedi.

## 8. Turlar ve CI bağlantıları

| Tur | Commit (PR başı) | CI run | Sonuç | Veri |
|---|---|---|---|---|
| tur-1 | `fd71290` (birleştirme `a308e71`) | [51333727686](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51333727686) | 28/31 PASS: Q-10 (ürün kusuru, §7.1), CON-03 ve INT-02 (altyapı, §7.4) FAIL | `veri/tur-1/` |
| tur-2 | `244a6fb` | [51346351446](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51346351446) | 31/31 PASS; LLM planı eksik koştu (§7.4) | `veri/tur-2/` |
| sonda-1 | `305b24e` (profil `probe`) | [51357927774](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51357927774) | SBX-02 FAIL: kusur gösterildi (§7.1) | `veri/sonda-1/` |
| tur-3 | `6112944` (birleştirme `744d9c7`) | [51360904131](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51360904131) | 30/32 PASS; LLM-01 ve REC-01 FAIL: yeni ürün kusuru (§7.2) | `veri/tur-3/` |
| tur-4 | `7520c09` (PR birleştirme ref'i; §7.2 düzeltmesi dahil) | [51380291830](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51380291830) | 31/32 PASS; REC-01 düzeldi, LLM-01 FAIL: eşzamanlı gerçek-LLM kapasite sınırı (§7.6). PR bu koşu bitmeden birleştirildi | `veri/tur-4/` |

Her `veri/<tur>/` dizini şunları içerir:
- `h9-03-ozet.json`: adımlar ve gözlenen değerler.
- `istekler.csv.gz`: istek başına ham gecikme.
- `okuma-ozeti.json`, `analizler.json(.gz)`, `kaynaklar.csv(.gz)`, `host.csv`, `kuyruk-ornekleri.csv`,
  `eta-ornekleri.csv`.
- `eta-analizi.json`, `ek.json`, `llm-stub.json`, `docker-olaylari.json(.gz)`.
- `olaylar.jsonl.gz`: H8-04 servis logları, `http.request` satırları hariç.
- `kurulum/`, `tablolar.md`.

Tam loglar CI artefaktında `h9-03-evidence` adıyla 30 gün saklanır.

## 9. Kabul kriterleri

| # | Kabul kriteri (#66) | Durum | Kanıt |
|---|---|---|---|
| 1 | Kontrollü Docker ortamında tekrarlanabilir yük ve stres testleri | ✅ | §1–2; aynı betik ve plan 3 tam turda koştu (§8). Aynı CPU'da sonuçlar %1–5 içinde (§4.1) |
| 2 | ≥ 3 eşzamanlı kullanıcı seviyesi + normal yük başlangıcı | ✅ | Taban 1 VU + 5/10/25/50 (okuma, 3 tekrar); stres 10/25/50; kuyruk 1/5/10/25/50 (§4.1–4.2) |
| 3 | Yanıt süresi, P95, throughput, başarı ve hata oranı gerçek çıktılardan | ✅ | `istekler.csv.gz` ham gecikmelerinden; birleşik P95 ham örneklemden (§2, §4.1) |
| 4 | Temel Docker servislerinin CPU/bellek sonuçları | ✅ | 9 servis, sınır oranlarıyla (§4.4, `kaynaklar.csv.gz`, grafik 03/07) |
| 5 | Celery kuyruğu, bekleme süreleri ve AnalysisRun tutarlılığı yük altında | ✅ | Q, CON, RST, INT-01/02 (§4.2, §6). Yük altında bulunan tutarsızlık (aktif kalan kayıt) §7.2'de düzeltildi |
| 6 | AST, üretim, doğrulama ve sandbox aşama süreleri | ✅ | Ürün içi ölçüm (§3) ve tablolar (§4.3, grafik 05) |
| 7 | Üç yöntemin karşılaştırması; gerçek ve simüle ayrı | ✅ | §4.5: gerçek Ollama (85 çağrı) ve stub ayrı tablo/panel; Groq/Gemini gerçek çağrısı yok |
| 8 | Sandbox sınırları, timeout ve canlı ilerleme yük altında | ✅ | SBX-01/02, ETA analizi (§4.6) |
| 9 | Zorlanma seviyeleri, darboğazlar, toparlanma | ✅ | §5 ve §6; zorlanma noktaları ölçüldü (okumada ~250–380 istek/sn doygunluk, LLM'de 1 eşzamanlı analiz) |
| 10 | Yalnızca kontrollü ortam; gerçek veri ve harici kotalar korunuyor | ✅ | Loopback koruması, ENV-02, sentetik kullanıcılar, gizli değer taraması (§1) |
| 11 | İyileştirme önerileri ve düzeltme sonrası ölçüm | ✅ | İki ürün düzeltmesi: sandbox (önce/sonra gerçek ölçüm 106/200 → 375/375) ve görev süre sınırı (regresyon testi + tur-4 gerçek stres ölçümü: REC-01 FAIL → PASS, §7.6). Öneriler §7.5. Eşzamanlı gerçek-LLM kapasite sınırı (LLM-01) açık darboğaz olarak kaldı |
| 12 | Betikler, ham veri, grafikler, yönergeler, commit/PR bağlantıları | ✅ | `e2e/h9-03/`, `veri/`, `grafikler/`, §11, §8; PR #133 |

## 10. Sınırlamalar

- CI çalıştırıcısı üretim ortamı değildir. Yük üreteci ve hedef aynı 4 vCPU'yu paylaşır (üretecin CPU payı §4.7'de
  ölçüldü). Turlar arasında CPU modeli değişebilir.
- Stres seviyeleri tur başına 1 tekrardır. Tekrar edilebilirlik, bağımsız turlar arasında karşılaştırılmıştır (§4.1).
  Tek koşudan istatistiksel kesinlik iddia edilmez.
- Stub ölçümleri **simüledir**. Gerçek Groq/Gemini ağ ve kota gecikmesini temsil etmez; yalnızca ürün hattının ek
  yükünü gösterir. Gerçek model ölçümü yalnızca yerel Ollama (CPU) ile yapılmıştır.
- Gerçek LLM ölçümü küçük örneklemdir: soğuk 1, sıcak 2+2. Eşzamanlı çift ürün süre sınırına takıldı ve ölçülemedi.
- Görev süre sınırı düzeltmesi (§7.2) önce gerçek LiteLLM istisna zinciri ve regresyon testleriyle, sonra tur-4
  stres deneyinde doğrulandı (§7.6).
- Tur-3 `h9-03-stress` sonucu FAIL'dir (LLM-01, REC-01); bu, düzeltmeden önceki ölçümün kaydıdır.
- Tur-4 (düzeltme sonrası) sonucu da FAIL'dir; yalnızca LLM-01 başarısızdır. Neden eşzamanlı gerçek-LLM kapasite
  sınırıdır (§7.6). Ölçütler sonradan değiştirilmedi.
- ETA yalnızca yürütme sırasında, en az 3 test süresi gözlendikten sonra verilir. Kuyrukta bekleyen koşu için ETA
  yoktur; bu tasarım gereğidir, uydurma değer gösterilmez (§4.6).

## 11. Çalıştırma yönergeleri

```bash
# Tam deney (CI ile aynı): temiz kurulum + deney
CLEAN_NO_CACHE=0 bash e2e/h8-06/clean_install.sh <klon-dizini> <dal> <çıktı>/kurulum
cd <klon-dizini>
python e2e/h9-03/run.py --base http://127.0.0.1:28080 --out <çıktı>/h9-03 --profile full   # smoke | probe
# Teslim dizini, tablolar ve grafikler
python docs/testing/h9-03/araclar/publish.py <çıktı> docs/testing/h9-03/veri/<tur>
python e2e/h9-03/charts.py <çıktı>/h9-03 docs/testing/h9-03/grafikler
python -m pytest e2e/h9-03/test_metrics.py
```

CI iş akışı: `.github/workflows/h9-03-stress.yml`. PR'da `e2e/h9-03/**` değişince tetiklenir; profil
`e2e/h9-03/ci-profile` dosyasından okunur. Ayrıca `workflow_dispatch` ile el ile tetiklenebilir.
