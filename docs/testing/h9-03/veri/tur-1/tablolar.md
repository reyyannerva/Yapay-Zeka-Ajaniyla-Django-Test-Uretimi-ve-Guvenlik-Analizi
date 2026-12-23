### Adımlar

Toplam 31 adım, 28 PASS.

| Adım | Sonuç | Başlık |
|---|---|---|
| ENV-01 | PASS | Test ortamı, sürümler, Docker kaynak sınırları ve servis yapılandırması kaydedildi |
| ENV-02 | PASS | Harici kota koruması: Groq/Gemini anahtarı yığında tanımlı değil; hedef yalnızca yerel loopback |
| SET-01 | PASS | Sentetik hesaplar (kullanılamaz parola, JWT yalnızca bellekte) ve kontrollü destek_api projeleri yüklendi (10 eşzamanlı yükleme) |
| PIPE-01 | PASS | Tek analiz taban çizgisi (yük yok): AST, üretim, doğrulama, kayıt, sandbox hazırlığı, yürütme ve güvenlik analizi süreleri ölçüldü |
| Q-01 | PASS | 1 farklı kullanıcının eşzamanlı RULE_BASED analizi (worker kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik karışması yok, sonuçlar tek koşuyla aynı |
| Q-05 | PASS | 5 farklı kullanıcının eşzamanlı RULE_BASED analizi (worker kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik karışması yok, sonuçlar tek koşuyla aynı |
| Q-10 | FAIL | 10 farklı kullanıcının eşzamanlı RULE_BASED analizi (worker kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik karışması yok, sonuçlar tek koşuyla aynı |
| Q-25 | PASS | 25 farklı kullanıcının eşzamanlı RULE_BASED analizi (worker kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik karışması yok, sonuçlar tek koşuyla aynı |
| Q-50 | PASS | 50 farklı kullanıcının eşzamanlı RULE_BASED analizi (worker kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik karışması yok, sonuçlar tek koşuyla aynı |
| Q-ISO | PASS | Yük sonrası kullanıcı izolasyonu: başka kullanıcının analizine ve yürütmelerine erişim 404 |
| CON-01 | PASS | Aynı kullanıcının farklı projelerdeki eşzamanlı analizleri: hepsi kabul edildi ve tamamlandı |
| CON-02 | PASS | Aynı projeye 10 eşzamanlı analiz isteği: tam olarak bir 201, diğerleri 409 (eşzamanlı çalışma kısıtı korunuyor); tek kayıt tamamlandı |
| CON-03 | FAIL | Kontrollü görev hatası (fixture verisi olmayan proje) eşzamanlı analizler arasında: hatalı kayıt sınıflandırılmış koda sahip FAILED, diğerleri etkilenmeden COMPLETED |
| SBX-01 | PASS | Yük altında sandbox sınırları: bellek aşımı OOM (137), süre aşımı host tarafından öldürüldü, PID/CPU/bellek cgroup sınırları uygulandı, container/çalışma alanı temizlendi; aynı anda koşan analizler etkilenmedi |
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
| LLM-01 | PASS | Gerçek Ollama ölçümü (soğuk yükleme ayrı, sıcak tekrarlar, eşzamanlı çift; fallback kapalı): her çağrı gerçek ve başarılı, istenen/kullanılan model aynı, fallback yok |
| STUB-01 | PASS | Groq yerine container içi STUB istemci (gerçek çağrı değil) ile üç yöntemin üretim hattı süresi; aynı AST girdisi |
| REC-01 | PASS | Toparlanma: yük bittikten sonra Celery kuyruğu boş, aktif analiz yok, sandbox container'ı kalmadı, plansız yeniden başlatma/OOM yok, okuma yükü (5 kullanıcı) hatasız |
| INT-01 | PASS | Bütün deney analizlerinde (kuyruk, eşzamanlılık, sandbox, yeniden başlatma, karma, LLM) kayıt bütünlüğü: kayıp kayıt, yinelenen görev kimliği/yürütme satırı, açık satır, eksik yürütme ve sahiplik karışması yok |
| INT-02 | FAIL | AnalysisRun durum geçişleri (H8-04 logları): yalnızca izin verilen geçişler, zincir kopukluğu yok, son durum veritabanıyla aynı |

### Okuma, stres ve karma akış (birleşik ham örneklem)

| Senaryo | Tekrar | İstek | Throughput (istek/sn) | Ortalama | P50 | P95 | P99 | Min | Max | Başarı | Beklenmeyen | 429 | 5xx | Zaman aşımı | Bağlantı hatası |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | pooled | 91 | 1.011 | 9.38 | 9.58 | 13.22 | — | 5.07 | 18.36 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R5 | pooled | 440 | 4.889 | 9.09 | 9.12 | 12.77 | 15.66 | 3.6 | 58.79 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R10 | pooled | 887 | 9.856 | 9.07 | 8.88 | 12.6 | 20.92 | 3.36 | 59.96 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R25 | pooled | 2223 | 24.7 | 8.38 | 8.47 | 12.79 | 15.03 | 3.1 | 53.73 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R50 | pooled | 4498 | 49.978 | 8.21 | 8.15 | 12.63 | 17.61 | 2.85 | 74.49 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S10 | pooled | 11520 | 384.0 | 26.02 | 24.86 | 38.34 | 53.97 | 9.18 | 171.29 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S25 | pooled | 10997 | 366.567 | 68.13 | 64.89 | 96.9 | 130.11 | 41.94 | 215.06 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S50 | pooled | 11427 | 380.9 | 131.25 | 125.1 | 171.22 | 198.87 | 96.71 | 278.06 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| MIX-read | 1 | 1791 | 19.9 | 13.83 | 12.83 | 24.16 | 47.03 | 3.89 | 106.03 | 100.00% | 0 | 0 | 0 | 0 | 0 |

### Okuma yükü tekrar değişkenliği

| Senaryo | Tekrar P95 değerleri (ms) | Tekrarlar arası P95 SD (ms) | Tekrar throughput |
|---|---|---|---|
| R1 | 12.29, 13.96, 12.88 | 0.85 | 1.0, 1.067, 0.967 |
| R5 | 13.31, 12.89, 12.3 | 0.51 | 4.9, 4.833, 4.933 |
| R10 | 12.5, 12.56, 13.41 | 0.51 | 9.767, 9.867, 9.933 |
| R25 | 13.01, 12.68, 12.9 | 0.17 | 24.433, 25.1, 24.567 |
| R50 | 12.46, 12.39, 13.06 | 0.37 | 50.133, 49.7, 50.1 |
| RL-read | [15.56] | — | — |
| REC5 | [12.75] | — | — |

### Analiz kuyruğu

| Seviye | Koşu | COMPLETED | Üretim kuyruk bekleme P50/P95 (sn) | Yürütme kuyruk bekleme P50/P95 (sn) | Toplam tamamlanma P50/P95/Max (sn) | Son koşunun bitişi (sn) |
|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 0.01 / 0.01 | 0.01 / 0.01 | 2.80 / 2.80 / 2.80 | 2.80 |
| 5 | 5 | 5 | 0.96 / 1.75 | 2.70 / 4.23 | 6.76 / 8.91 / 8.91 | 8.92 |
| 10 | 10 | 8 | 1.42 / 2.77 | 5.90 / 8.41 | 9.37 / 14.10 / 14.10 | 14.17 |
| 25 | 25 | 25 | 4.24 / 7.87 | 17.86 / 27.02 | 25.25 / 37.82 / 39.33 | 39.55 |
| 50 | 50 | 50 | 8.70 / 17.04 | 38.09 / 55.52 | 49.87 / 75.62 / 78.19 | 78.57 |

### Hat aşamaları

| Aşama | Taban (yük yok) (n=3) medyan / P95 / max (ms) | 10 eşzamanlı (n=10) medyan / P95 / max (ms) | 50 eşzamanlı (n=50) medyan / P95 / max (ms) |
|---|---|---|---|
| AST analizi | 40 / 122 / 122 | 32 / 60 / 60 | 31 / 43 / 95 |
| Statik güvenlik taraması | 522 / 667 / 667 | 528 / 577 / 577 | 540 / 789 / 807 |
| Test üretimi (doğrulama dahil) | 64 / 71 / 71 | 67 / 75 / 75 | 72 / 109 / 148 |
|   └ doğrulama | 53 / 53 / 53 | 54 / 63 / 63 | 58 / 91 / 127 |
|   └ model çağrıları | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Kayıt (DB) | 26 / 27 / 27 | 27 / 31 / 31 | 30 / 41 / 48 |
| Sandbox hazırlığı | 26 / 28 / 28 | 30 / 38 / 38 | 31 / 42 / 55 |
| Sandbox yürütmesi | 1264 / 1293 / 1293 | 1355 / 1420 / 1420 | 1382 / 1549 / 1828 |
| Güvenlik analizi (yürütme sonrası) | 766 / 774 / 774 | 813 / 858 / 858 | 857 / 952 / 1081 |

### Kaynak kullanımı

| Servis | Örnek | CPU ort. (%) | CPU tepe (%) | Bellek ort. (MiB) | Bellek tepe (MiB) | Sınır (MiB) | Tepe / sınır |
|---|---|---|---|---|---|---|---|
| backend | 828 | 19.6 | 312.2 | 390 | 464 | 1024 | 0.453 |
| worker | 828 | 10.6 | 264.7 | 409 | 609 | 2048 | 0.297 |
| postgres | 828 | 4.3 | 67.2 | 58 | 68 | 1024 | 0.067 |
| redis | 828 | 0.9 | 5.3 | 5 | 8 | 512 | 0.015 |
| frontend | 828 | 0.7 | 46.8 | 6 | 13 | 256 | 0.051 |
| ollama | 828 | 74.9 | 204.9 | 840 | 1419 | 4096 | 0.346 |
| sandbox | 1 | 97.4 | 97.4 | 50 | 50 | 768 | 0.066 |
| sandbox-gate | 828 | 2.4 | 31.0 | 19 | 33 | 128 | 0.255 |
| socket-proxy | 828 | 0.3 | 4.5 | 5 | 9 | 64 | 0.133 |

Host: en düşük kullanılabilir bellek oranı 0.757; en yüksek load1 5.15; yük üretecinin toplam CPU süresi 21.7 sn.

### Gerçek Ollama

Model: `qwen2.5-coder:1.5b` (Ollama, CPU). Planlanan koşu: —, başlayan: —. Toplam gerçek çağrı: 51.

| Koşu | Etiket | Yöntem | Durum | Çağrı | Model çağrıları (sn) | Çağrı başına (sn) | Doğrulama (ms) | Üretim toplam (sn) | Fallback |
|---|---|---|---|---|---|---|---|---|---|
| 184 | cold | DIRECT_LLM | COMPLETED | 17 | 371.7 | 21.9 | 14 | 376.4 | False |
| 185 | warm | DIRECT_LLM | COMPLETED | 17 | 364.8 | 21.5 | 14 | 364.8 | False |
| 186 | warm | HYBRID | COMPLETED | 17 | 364.1 | 21.4 | 25 | 364.1 | False |

### Stub (simüle)

Etiket: `STUB (groq/openai/gpt-oss-120b)` — SİMÜLE; gerçek Groq/Gemini çağrısı yok.

| Yöntem | Stub gecikmesi (sn/çağrı) | n | Üretim medyan (ms) | Doğrulama medyan (ms) | Çağrı |
|---|---|---|---|---|---|
| RULE_BASED | — | 3 | 63 | 51 | 0 |
| DIRECT_LLM | 0.0 | 3 | 13 | 11 | 17 |
| HYBRID | 0.0 | 3 | 24 | 11 | 17 |
| DIRECT_LLM | 0.5 | 3 | 8516 | 11 | 17 |
| HYBRID | 0.5 | 3 | 8528 | 11 | 17 |

### SBX-02 stdin sondası

SBX-02 bu turda yok.

