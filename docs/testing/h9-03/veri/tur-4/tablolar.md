### Adımlar

Toplam 32 adım, 31 PASS.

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
| REC-01 | PASS | Toparlanma: yük bittikten sonra Celery kuyruğu boş, aktif analiz yok, sandbox container'ı kalmadı, plansız yeniden başlatma/OOM yok, okuma yükü (5 kullanıcı) hatasız |
| INT-01 | PASS | Bütün deney analizlerinde (kuyruk, eşzamanlılık, sandbox, yeniden başlatma, karma, LLM) kayıt bütünlüğü: kayıp kayıt, yinelenen görev kimliği/yürütme satırı, açık satır, eksik yürütme ve sahiplik karışması yok |
| INT-02 | PASS | AnalysisRun durum geçişleri (H8-04 logları): yalnızca izin verilen geçişler, zincir kopukluğu yok, son durum veritabanıyla aynı |

### Okuma, stres ve karma akış (birleşik ham örneklem)

| Senaryo | Tekrar | İstek | Throughput (istek/sn) | Ortalama | P50 | P95 | P99 | Min | Max | Başarı | Beklenmeyen | 429 | 5xx | Zaman aşımı | Bağlantı hatası |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | pooled | 91 | 1.011 | 11.42 | 12.18 | 22.64 | — | 5.33 | 26.07 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R5 | pooled | 438 | 4.867 | 11.94 | 11.49 | 16.69 | 66.94 | 3.85 | 96.25 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R10 | pooled | 884 | 9.822 | 11.36 | 11.93 | 17.42 | 20.77 | 4.17 | 29.16 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R25 | pooled | 2220 | 24.667 | 11.67 | 11.91 | 17.62 | 21.65 | 4.02 | 110.89 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R50 | pooled | 4474 | 49.711 | 12.09 | 12.26 | 19.12 | 25.01 | 4.03 | 104.78 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S10 | pooled | 7115 | 237.167 | 42.12 | 39.72 | 64.97 | 92.52 | 16.14 | 276.04 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S25 | pooled | 7103 | 236.767 | 105.56 | 99.39 | 143.93 | 210.96 | 64.97 | 454.89 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S50 | pooled | 7336 | 244.533 | 204.31 | 195.32 | 263.67 | 316.85 | 147.41 | 430.89 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| MIX-read | 1 | 1774 | 19.711 | 20.35 | 18.7 | 37.77 | 81.22 | 5.83 | 201.79 | 100.00% | 0 | 0 | 0 | 0 | 0 |

### Okuma yükü tekrar değişkenliği

| Senaryo | Tekrar P95 değerleri (ms) | Tekrarlar arası P95 SD (ms) | Tekrar throughput |
|---|---|---|---|
| R1 | 23.59, 22.83, 15.21 | 4.63 | 1.0, 1.067, 0.967 |
| R5 | 16.33, 16.69, 17.75 | 0.74 | 4.9, 4.8, 4.9 |
| R10 | 17.68, 16.8, 17.6 | 0.49 | 9.7, 9.867, 9.9 |
| R25 | 17.93, 17.42, 17.54 | 0.27 | 24.4, 25.1, 24.5 |
| R50 | 18.71, 19.08, 19.7 | 0.50 | 49.833, 49.567, 49.733 |
| RL-read | [28.25] | — | — |
| REC5 | [17.5] | — | — |

### Analiz kuyruğu

| Seviye | Koşu | COMPLETED | Üretim kuyruk bekleme P50/P95 (sn) | Yürütme kuyruk bekleme P50/P95 (sn) | Toplam tamamlanma P50/P95/Max (sn) | Son koşunun bitişi (sn) |
|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 0.02 / 0.02 | 0.02 / 0.02 | 3.97 / 3.97 / 3.97 | 3.97 |
| 5 | 5 | 5 | 1.10 / 2.17 | 4.07 / 6.25 | 9.57 / 12.62 / 12.62 | 12.64 |
| 10 | 10 | 10 | 2.24 / 4.26 | 8.88 / 13.58 | 15.47 / 22.27 / 22.27 | 22.35 |
| 25 | 25 | 25 | 6.28 / 11.61 | 27.45 / 40.20 | 38.35 / 56.25 / 58.39 | 58.65 |
| 50 | 50 | 50 | 13.07 / 25.51 | 57.66 / 84.64 | 75.68 / 114.53 / 117.87 | 118.49 |

### Hat aşamaları

| Aşama | Taban (yük yok) (n=3) medyan / P95 / max (ms) | 10 eşzamanlı (n=10) medyan / P95 / max (ms) | 50 eşzamanlı (n=50) medyan / P95 / max (ms) |
|---|---|---|---|
| AST analizi | 51 / 174 / 174 | 49 / 120 / 120 | 50 / 71 / 112 |
| Statik güvenlik taraması | 716 / 892 / 892 | 747 / 988 / 988 | 833 / 1024 / 1219 |
| Test üretimi (doğrulama dahil) | 113 / 117 / 117 | 107 / 152 / 152 | 131 / 190 / 267 |
|   └ doğrulama | 85 / 99 / 99 | 88 / 123 / 123 | 106 / 159 / 242 |
|   └ model çağrıları | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Kayıt (DB) | 34 / 35 / 35 | 43 / 55 / 55 | 44 / 56 / 57 |
| Sandbox hazırlığı | 44 / 56 / 56 | 57 / 69 / 69 | 56 / 75 / 88 |
| Sandbox yürütmesi | 1798 / 1851 / 1851 | 2009 / 2096 / 2096 | 2095 / 2504 / 2824 |
| Güvenlik analizi (yürütme sonrası) | 1097 / 1120 / 1120 | 1191 / 1398 / 1398 | 1283 / 1479 / 1576 |

### Kaynak kullanımı

| Servis | Örnek | CPU ort. (%) | CPU tepe (%) | Bellek ort. (MiB) | Bellek tepe (MiB) | Sınır (MiB) | Tepe / sınır |
|---|---|---|---|---|---|---|---|
| backend | 1092 | 19.0 | 320.5 | 371 | 450 | 1024 | 0.440 |
| worker | 1092 | 16.1 | 222.7 | 472 | 921 | 2048 | 0.450 |
| postgres | 1092 | 4.7 | 71.5 | 59 | 68 | 1024 | 0.067 |
| redis | 1092 | 1.3 | 7.9 | 5 | 8 | 512 | 0.017 |
| frontend | 1092 | 0.5 | 11.8 | 6 | 10 | 256 | 0.039 |
| ollama | 1092 | 114.4 | 208.2 | 899 | 1477 | 4096 | 0.360 |
| sandbox | 38 | 87.0 | 101.6 | 43 | 52 | 768 | 0.068 |
| sandbox-gate | 1092 | 4.4 | 64.9 | 20 | 33 | 128 | 0.256 |
| socket-proxy | 1092 | 0.8 | 13.2 | 6 | 10 | 64 | 0.155 |

Host: en düşük kullanılabilir bellek oranı 0.738; en yüksek load1 14.32; yük üretecinin toplam CPU süresi 27.2 sn.

### Gerçek Ollama

Model: `qwen2.5-coder:1.5b` (Ollama, CPU). Planlanan koşu: 7, başlayan: 7. Toplam gerçek çağrı: 85.

| Koşu | Etiket | Yöntem | Durum | Çağrı | Model çağrıları (sn) | Çağrı başına (sn) | Doğrulama (ms) | Üretim toplam (sn) | Fallback |
|---|---|---|---|---|---|---|---|---|---|
| 163 | cold | DIRECT_LLM | COMPLETED | 17 | 344.6 | 20.3 | 22 | 351.5 | False |
| 164 | warm | DIRECT_LLM | COMPLETED | 17 | 334.8 | 19.7 | 21 | 334.9 | False |
| 165 | warm | DIRECT_LLM | COMPLETED | 17 | 334.7 | 19.7 | 22 | 334.8 | False |
| 166 | warm | HYBRID | COMPLETED | 17 | 336.9 | 19.8 | 41 | 337.0 | False |
| 167 | warm | HYBRID | COMPLETED | 17 | 336.2 | 19.8 | 42 | 336.3 | False |
| 168 | concurrent | HYBRID | FAILED | 0 | — | — | — | — | — |
| 169 | concurrent | HYBRID | FAILED | 0 | — | — | — | — | — |

### Stub (simüle)

Etiket: `STUB (groq/openai/gpt-oss-120b)` — SİMÜLE; gerçek Groq/Gemini çağrısı yok.

| Yöntem | Stub gecikmesi (sn/çağrı) | n | Üretim medyan (ms) | Doğrulama medyan (ms) | Çağrı |
|---|---|---|---|---|---|
| RULE_BASED | — | 3 | 109 | 86 | 0 |
| DIRECT_LLM | 0.0 | 3 | 27 | 23 | 17 |
| HYBRID | 0.0 | 3 | 39 | 19 | 17 |
| DIRECT_LLM | 0.5 | 3 | 8524 | 19 | 17 |
| HYBRID | 0.5 | 3 | 8542 | 19 | 17 |

### SBX-02 stdin sondası

| Kip | Eşzamanlı başlangıç (k) | Container | Teslim | Çıktı hiç gelmedi | Boş stdin |
|---|---|---|---|---|---|
| close_now | 1 | 25 | 25 | 0 | 0 |
| hold | 1 | 25 | 25 | 0 | 0 |
| product | 1 | 25 | 25 | 0 | 0 |
| close_now | 2 | 50 | 50 | 0 | 0 |
| hold | 2 | 50 | 50 | 0 | 0 |
| product | 2 | 50 | 50 | 0 | 0 |
| close_now | 4 | 100 | 96 | 4 | 0 |
| hold | 4 | 100 | 100 | 0 | 0 |
| product | 4 | 100 | 100 | 0 | 0 |
| close_now | 8 | 200 | 104 | 96 | 0 |
| hold | 8 | 200 | 200 | 0 | 0 |
| product | 8 | 200 | 200 | 0 | 0 |

Geride kalan container: 0

