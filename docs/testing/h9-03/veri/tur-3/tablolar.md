### Adımlar

Toplam 32 adım, 30 PASS.

| Adım | Sonuç | Başlık |
|---|---|---|
| ENV-01 | PASS | Test ortamı, sürümler, Docker kaynak sınırları ve servis yapılandırması kaydedildi |
| ENV-02 | PASS | Harici kota koruması: Groq/Gemini anahtarı yığında tanımlı değil; hedef yalnızca yerel loopback |
| SET-01 | PASS | Sentetik hesaplar (kullanılamaz parola, JWT yalnızca bellekte) ve kontrollü destek_api projeleri yüklendi (10 eşzamanlı yükleme) |
| PIPE-01 | PASS | Tek analiz taban çizgisi (yük yok): AST, üretim, doğrulama, kayıt, sandbox hazırlığı, yürütme ve güvenlik analizi süreleri ölçüldü |
| Q-01 | PASS | 1 farklı kullanıcının eşzamanlı RULE_BASED analizi (worker kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik karışması yok, sonuçlar tek koşuyla aynı |
| Q-05 | PASS | 5 farklı kullanıcının eşzamanlı RULE_BASED analizi (worker kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik karışması yok, sonuçlar tek koşuyla aynı |
| Q-10 | PASS | 10 farklı kullanıcının eşzamanlı RULE_BASED analizi (worker kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik karışması yok, sonuçlar tek koşuyla aynı |
| Q-25 | PASS | 25 farklı kullanıcının eşzamanlı RULE_BASED analizi (worker kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik karışması yok, sonuçlar tek koşuyla aynı |
| Q-50 | PASS | 50 farklı kullanıcının eşzamanlı RULE_BASED analizi (worker kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik karışması yok, sonuçlar tek koşuyla aynı |
| Q-ISO | PASS | Yük sonrası kullanıcı izolasyonu: başka kullanıcının analizine ve yürütmelerine erişim 404 |
| CON-01 | PASS | Aynı kullanıcının farklı projelerdeki eşzamanlı analizleri: hepsi kabul edildi ve tamamlandı |
| CON-02 | PASS | Aynı projeye 10 eşzamanlı analiz isteği: tam olarak bir 201, diğerleri 409 (eşzamanlı çalışma kısıtı korunuyor); tek kayıt tamamlandı |
| CON-03 | PASS | Kontrollü görev hatası (endpoint içermeyen proje → AST_NO_ENDPOINTS) eşzamanlı analizler arasında: hatalı kayıt sınıflandırılmış koda sahip FAILED, diğerleri etkilenmeden COMPLETED |
| SBX-01 | PASS | Yük altında sandbox sınırları: bellek aşımı OOM (137), süre aşımı host tarafından öldürüldü, PID/CPU/bellek cgroup sınırları uygulandı, container/çalışma alanı temizlendi; aynı anda koşan analizler etkilenmedi |
| SBX-02 | PASS | Eşzamanlı sandbox başlangıcında nonce'un stdin ile teslimi (ürün kipi: product): her container nonce'u almalı |
| RST-01 | PASS | Kuyrukta 10 analiz varken worker kontrollü yeniden başlatıldı (SIGTERM, sıcak kapanış): kabul edilen görev kaybolmadı, yinelenen/açık kayıt yok, her kayıt terminal durumda |
| R-01 | PASS | Okuma yükü 1 eşzamanlı kullanıcı × 3 tekrar (ısınma 10 sn, ölçüm 30 sn, bekleme [0.5, 1.5] sn): beklenmeyen hata yok |
| R-05 | PASS | Okuma yükü 5 eşzamanlı kullanıcı × 3 tekrar (ısınma 10 sn, ölçüm 30 sn, bekleme [0.5, 1.5] sn): beklenmeyen hata yok |
| R-10 | PASS | Okuma yükü 10 eşzamanlı kullanıcı × 3 tekrar (ısınma 10 sn, ölçüm 30 sn, bekleme [0.5, 1.5] sn): beklenmeyen hata yok |
| R-25 | PASS | Okuma yükü 25 eşzamanlı kullanıcı × 3 tekrar (ısınma 10 sn, ölçüm 30 sn, bekleme [0.5, 1.5] sn): beklenmeyen hata yok |
| R-50 | PASS | Okuma yükü 50 eşzamanlı kullanıcı × 3 tekrar (ısınma 10 sn, ölçüm 30 sn, bekleme [0.5, 1.5] sn): beklenmeyen hata yok |
| S-10 | PASS | Bekleme süresiz stres 10 eşzamanlı kullanıcı (ölçüm 30 sn, tek tekrar): beklenmeyen hata yok |
| S-25 | PASS | Bekleme süresiz stres 25 eşzamanlı kullanıcı (ölçüm 30 sn, tek tekrar): beklenmeyen hata yok |
| S-50 | PASS | Bekleme süresiz stres 50 eşzamanlı kullanıcı (ölçüm 30 sn, tek tekrar): beklenmeyen hata yok |
| MIX-01 | PASS | Karma akış (20 okuyucu + 5 analiz başlatıp arayüz gibi 3 sn aralıkla izleyen kullanıcı, 90 sn): okuma ve izleme isteklerinde beklenmeyen hata yok, başlatılan analizler tamamlandı |
| RL-01 | PASS | Giriş hız sınırı yük altında (ürün varsayılanı 10/dk, IP/kullanıcı/token rotasyonu yok): sınır aşımı 429 + Retry-After ile reddedildi (sistem hatası değil); arka plandaki okuyucular etkilenmedi |
| REP-01 | PASS | 5 kullanıcı aynı anda PDF ve JSON rapor üretti: hepsi 201, indirmeler 200 ve boş değil |
| LLM-01 | FAIL | Gerçek Ollama ölçümü (soğuk yükleme ayrı, sıcak tekrarlar, eşzamanlı çift; fallback kapalı): her çağrı gerçek ve başarılı, istenen/kullanılan model aynı, fallback yok |
| STUB-01 | PASS | Groq yerine container içi STUB istemci (gerçek çağrı değil) ile üç yöntemin üretim hattı süresi; aynı AST girdisi |
| REC-01 | FAIL | Toparlanma: yük bittikten sonra Celery kuyruğu boş, aktif analiz yok, sandbox container'ı kalmadı, plansız yeniden başlatma/OOM yok, okuma yükü (5 kullanıcı) hatasız |
| INT-01 | PASS | Bütün deney analizlerinde (kuyruk, eşzamanlılık, sandbox, yeniden başlatma, karma, LLM) kayıt bütünlüğü: kayıp kayıt, yinelenen görev kimliği/yürütme satırı, açık satır, eksik yürütme ve sahiplik karışması yok |
| INT-02 | PASS | AnalysisRun durum geçişleri (H8-04 logları): yalnızca izin verilen geçişler, zincir kopukluğu yok, son durum veritabanıyla aynı |

### Okuma, stres ve karma akış (birleşik ham örneklem)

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

### Okuma yükü tekrar değişkenliği

| Senaryo | Tekrar P95 değerleri (ms) | Tekrarlar arası P95 SD (ms) | Tekrar throughput |
|---|---|---|---|
| R1 | 18.97, 15.92, 15.88 | 1.77 | 1.0, 1.067, 0.967 |
| R5 | 16.79, 16.94, 16.59 | 0.18 | 4.9, 4.8, 4.867 |
| R10 | 17.36, 16.36, 16.49 | 0.54 | 9.733, 9.833, 9.9 |
| R25 | 16.9, 16.57, 18.68 | 1.14 | 24.4, 25.067, 24.533 |
| R50 | 18.09, 17.93, 18.97 | 0.56 | 49.8, 49.633, 49.833 |
| RL-read | [25.05] | — | — |
| REC5 | [15.94] | — | — |

### Analiz kuyruğu

| Seviye | Koşu | COMPLETED | Üretim kuyruk bekleme P50/P95 (sn) | Yürütme kuyruk bekleme P50/P95 (sn) | Toplam tamamlanma P50/P95/Max (sn) | Son koşunun bitişi (sn) |
|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 0.01 / 0.01 | 0.02 / 0.02 | 3.84 / 3.84 / 3.84 | 3.84 |
| 5 | 5 | 5 | 1.15 / 2.25 | 3.53 / 5.81 | 9.08 / 12.08 / 12.08 | 12.12 |
| 10 | 10 | 10 | 2.06 / 4.96 | 9.36 / 13.89 | 16.08 / 23.03 / 23.03 | 23.11 |
| 25 | 25 | 25 | 7.04 / 12.13 | 26.44 / 39.56 | 38.38 / 56.37 / 58.58 | 58.85 |
| 50 | 50 | 50 | 13.65 / 25.34 | 57.51 / 84.73 | 75.60 / 114.64 / 117.88 | 118.58 |

### Hat aşamaları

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

### Kaynak kullanımı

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

### Gerçek Ollama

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

### Stub (simüle)

Etiket: `STUB (groq/openai/gpt-oss-120b)` — SİMÜLE; gerçek Groq/Gemini çağrısı yok.

| Yöntem | Stub gecikmesi (sn/çağrı) | n | Üretim medyan (ms) | Doğrulama medyan (ms) | Çağrı |
|---|---|---|---|---|---|
| RULE_BASED | — | 3 | 107 | 85 | 0 |
| DIRECT_LLM | 0.0 | 3 | 21 | 19 | 17 |
| HYBRID | 0.0 | 3 | 39 | 19 | 17 |
| DIRECT_LLM | 0.5 | 3 | 8527 | 22 | 17 |
| HYBRID | 0.5 | 3 | 8543 | 20 | 17 |

### SBX-02 stdin sondası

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

