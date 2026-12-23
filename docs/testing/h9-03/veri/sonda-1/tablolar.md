### Adımlar

Toplam 3 adım, 2 PASS.

| Adım | Sonuç | Başlık |
|---|---|---|
| ENV-01 | PASS | Test ortamı, sürümler, Docker kaynak sınırları ve servis yapılandırması kaydedildi |
| ENV-02 | PASS | Harici kota koruması: Groq/Gemini anahtarı yığında tanımlı değil; hedef yalnızca yerel loopback |
| SBX-02 | FAIL | Eşzamanlı sandbox başlangıcında nonce'un stdin ile teslimi (ürün kipi: close_now): her container nonce'u almalı |

### Okuma, stres ve karma akış (birleşik ham örneklem)

| Senaryo | Tekrar | İstek | Throughput (istek/sn) | Ortalama | P50 | P95 | P99 | Min | Max | Başarı | Beklenmeyen | 429 | 5xx | Zaman aşımı | Bağlantı hatası |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

### Okuma yükü tekrar değişkenliği

| Senaryo | Tekrar P95 değerleri (ms) | Tekrarlar arası P95 SD (ms) | Tekrar throughput |
|---|---|---|---|

### Analiz kuyruğu

| Seviye | Koşu | COMPLETED | Üretim kuyruk bekleme P50/P95 (sn) | Yürütme kuyruk bekleme P50/P95 (sn) | Toplam tamamlanma P50/P95/Max (sn) | Son koşunun bitişi (sn) |
|---|---|---|---|---|---|---|

### Hat aşamaları

| Aşama | Taban (yük yok) (n=0) medyan / P95 / max (ms) | 10 eşzamanlı (n=0) medyan / P95 / max (ms) | 50 eşzamanlı (n=0) medyan / P95 / max (ms) |
|---|---|---|---|
| AST analizi | — / — / — | — / — / — | — / — / — |
| Statik güvenlik taraması | — / — / — | — / — / — | — / — / — |
| Test üretimi (doğrulama dahil) | — / — / — | — / — / — | — / — / — |
|   └ doğrulama | — / — / — | — / — / — | — / — / — |
|   └ model çağrıları | — / — / — | — / — / — | — / — / — |
| Kayıt (DB) | — / — / — | — / — / — | — / — / — |
| Sandbox hazırlığı | — / — / — | — / — / — | — / — / — |
| Sandbox yürütmesi | — / — / — | — / — / — | — / — / — |
| Güvenlik analizi (yürütme sonrası) | — / — / — | — / — / — | — / — / — |

### Kaynak kullanımı

| Servis | Örnek | CPU ort. (%) | CPU tepe (%) | Bellek ort. (MiB) | Bellek tepe (MiB) | Sınır (MiB) | Tepe / sınır |
|---|---|---|---|---|---|---|---|
| backend | 27 | 3.1 | 40.0 | 226 | 254 | 1024 | 0.248 |
| worker | 27 | 60.5 | 139.7 | 254 | 327 | 2048 | 0.160 |
| postgres | 27 | 1.1 | 7.1 | 36 | 37 | 1024 | 0.036 |
| redis | 27 | 0.9 | 3.7 | 4 | 4 | 512 | 0.009 |
| frontend | 27 | 0.1 | 2.5 | 5 | 5 | 256 | 0.020 |
| ollama | 27 | 0.4 | 5.2 | 42 | 42 | 4096 | 0.010 |
| sandbox-gate | 27 | 14.2 | 52.9 | 20 | 29 | 128 | 0.228 |
| socket-proxy | 27 | 5.5 | 10.9 | 8 | 9 | 64 | 0.137 |

Host: en düşük kullanılabilir bellek oranı 0.854; en yüksek load1 11.60; yük üretecinin toplam CPU süresi 0.4 sn.

### Gerçek Ollama

LLM-01 yok.

### Stub (simüle)

(bu turda veri yok: FileNotFoundError)

### SBX-02 stdin sondası

| Kip | Eşzamanlı başlangıç (k) | Container | Teslim | Çıktı hiç gelmedi | Boş stdin |
|---|---|---|---|---|---|
| close_now | 1 | 25 | 25 | 0 | 0 |
| hold | 1 | 25 | 25 | 0 | 0 |
| close_now | 2 | 50 | 50 | 0 | 0 |
| hold | 2 | 50 | 50 | 0 | 0 |
| close_now | 4 | 100 | 92 | 8 | 0 |
| hold | 4 | 100 | 100 | 0 | 0 |
| close_now | 8 | 200 | 91 | 109 | 0 |
| hold | 8 | 200 | 200 | 0 | 0 |

Geride kalan container: 0

