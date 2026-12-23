### Adımlar

Toplam 31 adım, 31 PASS.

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
| INT-02 | PASS | AnalysisRun durum geçişleri (H8-04 logları): yalnızca izin verilen geçişler, zincir kopukluğu yok, son durum veritabanıyla aynı |

### Okuma, stres ve karma akış (birleşik ham örneklem)

| Senaryo | Tekrar | İstek | Throughput (istek/sn) | Ortalama | P50 | P95 | P99 | Min | Max | Başarı | Beklenmeyen | 429 | 5xx | Zaman aşımı | Bağlantı hatası |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | pooled | 91 | 1.011 | 9.68 | 10.09 | 14.72 | — | 4.94 | 18.75 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R5 | pooled | 441 | 4.9 | 9.51 | 9.29 | 13.58 | 20.75 | 3.47 | 63.18 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R10 | pooled | 889 | 9.878 | 9.21 | 9.01 | 13.1 | 19.69 | 3.42 | 79.4 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R25 | pooled | 2221 | 24.678 | 8.48 | 8.65 | 12.76 | 15.30 | 2.95 | 64.98 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| R50 | pooled | 4494 | 49.933 | 8.52 | 8.48 | 13.11 | 16.32 | 3.07 | 105.27 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S10 | pooled | 11032 | 367.733 | 27.17 | 25.93 | 39.94 | 58.17 | 10.22 | 255.38 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S25 | pooled | 10752 | 358.4 | 69.74 | 65.88 | 96.95 | 126.99 | 40.71 | 362.21 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| S50 | pooled | 11346 | 378.2 | 132.22 | 126.95 | 167.75 | 206.14 | 95.67 | 296.47 | 100.00% | 0 | 0 | 0 | 0 | 0 |
| MIX-read | 1 | 1790 | 19.889 | 13.82 | 12.59 | 23.8 | 61.09 | 3.59 | 204.23 | 100.00% | 0 | 0 | 0 | 0 | 0 |

### Okuma yükü tekrar değişkenliği

| Senaryo | Tekrar P95 değerleri (ms) | Tekrarlar arası P95 SD (ms) | Tekrar throughput |
|---|---|---|---|
| R1 | 16.23, 16.5, 13.29 | 1.78 | 1.0, 1.067, 0.967 |
| R5 | 12.94, 13.57, 14.11 | 0.59 | 4.9, 4.833, 4.967 |
| R10 | 13.14, 14.43, 12.74 | 0.88 | 9.767, 9.867, 10.0 |
| R25 | 12.49, 12.79, 12.89 | 0.21 | 24.433, 25.067, 24.533 |
| R50 | 13.04, 13.14, 13.06 | 0.05 | 50.1, 49.667, 50.033 |
| RL-read | [14.21] | — | — |
| REC5 | [13.49] | — | — |

### Analiz kuyruğu

| Seviye | Koşu | COMPLETED | Üretim kuyruk bekleme P50/P95 (sn) | Yürütme kuyruk bekleme P50/P95 (sn) | Toplam tamamlanma P50/P95/Max (sn) | Son koşunun bitişi (sn) |
|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 0.01 / 0.01 | 0.01 / 0.01 | 2.74 / 2.74 / 2.74 | 2.74 |
| 5 | 5 | 5 | 0.83 / 1.57 | 2.40 / 4.17 | 6.38 / 8.67 / 8.67 | 8.68 |
| 10 | 10 | 10 | 1.44 / 2.86 | 5.93 / 9.01 | 10.26 / 14.80 / 14.80 | 14.85 |
| 25 | 25 | 25 | 4.70 / 8.12 | 17.68 / 27.04 | 25.57 / 38.14 / 39.48 | 39.68 |
| 50 | 50 | 50 | 8.69 / 16.88 | 38.19 / 56.55 | 50.34 / 76.72 / 78.96 | 79.35 |

### Hat aşamaları

| Aşama | Taban (yük yok) (n=3) medyan / P95 / max (ms) | 10 eşzamanlı (n=10) medyan / P95 / max (ms) | 50 eşzamanlı (n=50) medyan / P95 / max (ms) |
|---|---|---|---|
| AST analizi | 28 / 119 / 119 | 35 / 56 / 56 | 32 / 57 / 92 |
| Statik güvenlik taraması | 517 / 653 / 653 | 538 / 559 / 559 | 554 / 708 / 803 |
| Test üretimi (doğrulama dahil) | 63 / 72 / 72 | 72 / 111 / 111 | 72 / 131 / 163 |
|   └ doğrulama | 51 / 52 / 52 | 56 / 90 / 90 | 56 / 91 / 110 |
|   └ model çağrıları | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Kayıt (DB) | 23 / 27 / 27 | 28 / 45 / 45 | 29 / 40 / 50 |
| Sandbox hazırlığı | 27 / 37 / 37 | 28 / 38 / 38 | 30 / 45 / 69 |
| Sandbox yürütmesi | 1241 / 1253 / 1253 | 1349 / 1385 / 1385 | 1395 / 1516 / 1552 |
| Güvenlik analizi (yürütme sonrası) | 774 / 786 / 786 | 799 / 833 / 833 | 870 / 1046 / 1119 |

### Kaynak kullanımı

| Servis | Örnek | CPU ort. (%) | CPU tepe (%) | Bellek ort. (MiB) | Bellek tepe (MiB) | Sınır (MiB) | Tepe / sınır |
|---|---|---|---|---|---|---|---|
| backend | 817 | 18.9 | 320.4 | 387 | 488 | 1024 | 0.477 |
| worker | 817 | 10.4 | 292.2 | 410 | 632 | 2048 | 0.309 |
| postgres | 817 | 4.3 | 72.8 | 58 | 68 | 1024 | 0.067 |
| redis | 817 | 0.9 | 5.2 | 5 | 8 | 512 | 0.016 |
| frontend | 817 | 0.7 | 48.8 | 6 | 11 | 256 | 0.044 |
| ollama | 817 | 75.3 | 205.3 | 844 | 1422 | 4096 | 0.347 |
| sandbox | 2 | 0.0 | 0.0 | 10 | 10 | 768 | 0.013 |
| sandbox-gate | 817 | 2.6 | 31.4 | 19 | 32 | 128 | 0.253 |
| socket-proxy | 817 | 0.3 | 4.4 | 5 | 9 | 64 | 0.144 |

Host: en düşük kullanılabilir bellek oranı 0.756; en yüksek load1 5.99; yük üretecinin toplam CPU süresi 22.0 sn.

### Gerçek Ollama

Model: `qwen2.5-coder:1.5b` (Ollama, CPU). Planlanan koşu: —, başlayan: —. Toplam gerçek çağrı: 51.

| Koşu | Etiket | Yöntem | Durum | Çağrı | Model çağrıları (sn) | Çağrı başına (sn) | Doğrulama (ms) | Üretim toplam (sn) | Fallback |
|---|---|---|---|---|---|---|---|---|---|
| 184 | cold | DIRECT_LLM | COMPLETED | 17 | 366.6 | 21.6 | 14 | 371.0 | False |
| 185 | warm | DIRECT_LLM | COMPLETED | 17 | 355.8 | 20.9 | 13 | 355.8 | False |
| 186 | warm | HYBRID | COMPLETED | 17 | 366.4 | 21.6 | 25 | 366.4 | False |

### Stub (simüle)

Etiket: `STUB (groq/openai/gpt-oss-120b)` — SİMÜLE; gerçek Groq/Gemini çağrısı yok.

| Yöntem | Stub gecikmesi (sn/çağrı) | n | Üretim medyan (ms) | Doğrulama medyan (ms) | Çağrı |
|---|---|---|---|---|---|
| RULE_BASED | — | 3 | 63 | 52 | 0 |
| DIRECT_LLM | 0.0 | 3 | 13 | 11 | 17 |
| HYBRID | 0.0 | 3 | 24 | 11 | 17 |
| DIRECT_LLM | 0.5 | 3 | 8516 | 11 | 17 |
| HYBRID | 0.5 | 3 | 8528 | 11 | 17 |

### SBX-02 stdin sondası

SBX-02 bu turda yok.

