# MVP Doğrulama Raporu (H7-06)

**Yeni canlı prova:** `e2e/h7-06/run.sh`, PR başı `77df7f9`, CI
[47345231947](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47345231947)
(GitHub Actions ubuntu; gerçek PostgreSQL 16, Redis, Celery worker, Docker 28.0.4, Chromium). **13/13 adım PASS**,
konsol hatası 0. Kanıt: [evidence/demo-sonuclari.json](evidence/demo-sonuclari.json),
[evidence/api-ornekleri.json](evidence/api-ornekleri.json),
[evidence/ilerleme-anlik-goruntuleri.json](evidence/ilerleme-anlik-goruntuleri.json),
[evidence/ekran-goruntuleri/](evidence/ekran-goruntuleri/).

Sınıf sütunu: **Yeni** (bu provada yeni çalıştırıldı), **Güncel CI** (aynı commit'in diğer CI adımları),
**Kayıtlı** (önceki gerçek koşu; yeniden çalıştırılmadı).

| Doğrulama | Sonuç | Kanıt | Sınıf |
|---|---|---|---|
| Giriş | Kontrollü hesapla giriş; gösterge paneli | DEMO-01, `01`, `02` | Yeni |
| Proje yükleme | `destek_api` ZIP'i arayüzden; kaynak türü ARCHIVE | DEMO-02, `03` | Yeni |
| Bağımsız referans | 13 kayıt (9 erişim kuralı + 4 rol) arayüzden doğrulandı; beş metot | DEMO-03, `04` | Yeni |
| AST | Beş metot (DELETE, GET, PATCH, POST, PUT) AST çıktısında | DEMO-05, `06` | Yeni |
| Beş HTTP metodu yürütme | 17 test: GET 6, POST 4, PUT 2, PATCH 2, DELETE 3; gerçek yürütmede GET 6 PASS, POST 4 PASS, PUT 2 PASS, PATCH 1 PASS + 1 FAIL, DELETE 3 PASS. Başarılı (2xx) yanıt: GET, POST (`kapat` eylemi), PATCH, DELETE (sahip 204). PUT yalnızca olumsuz beklentilerle (403/405) | DEMO-06/07 | Yeni |
| Kural tabanlı üretim | 17 test, 17 VALID, düzeltme 0; 8 güvenlik testi | DEMO-06, `07` | Yeni |
| Doğrudan LLM ve hibrit (gerçek model) | Aynı projede Ollama `qwen2.5-coder:1.5b`: DIRECT_LLM ve HYBRID sonuçları; HYBRID'de yürütülemeyen adaylar kural tabanlıyla değiştirildi | H7-05 `evidence/h703-post/method_comparison.csv` (`cec3124`) | Kayıtlı |
| Gerçek LLM E2E | LLM-OLLAMA adımı PASS (istenen = kullanılan model) | H7-05 CI 47307622119 | Kayıtlı |
| Sağlayıcı durumu | Ollama güncel doğrulandı; Groq tarihsel (H6-06); Gemini canlı doğrulanmadı (yalnızca yapılandırma ve kontrollü hata) | H7-04 EK-04 | — |
| Kontrollü fallback | HYBRID + Ollama (erişilemez port) + fallback açık → kullanılan yöntem RULE_BASED, `fallback_applied=true`, `llm_error_code=LLM_CONNECTION`; arayüzde "Hibrit → Kural tabanlı (fallback)" ve "bu testler LLM çıktısı değildir" uyarısı | DEMO-11, `11` | Yeni |
| Pytest doğrulama ve sınırlı düzeltme | Bu provada 17/17 VALID (düzeltme gerekmedi); geçersiz/doğrulanamayan kod yürütülmez, en fazla bir düzeltme | DEMO-06; H6-04 testleri; H7-05 regresyonları | Yeni + Güncel CI |
| Celery + Redis, AnalysisRun durumları | Gözlenen durumlar: ANALYZING → EXECUTING → SCANNING → COMPLETED (zaman damgalı API anlık görüntüleri); görev kimliği kayıtlı | DEMO-04, `11` (görev kimliği) | Yeni |
| Docker sandbox | Gerçek Docker yürütmesi; izolasyon testleri 6/6 (ağ yok, root değil, salt okunur, yetki yok, PID/bellek/CPU sınırı, soket yok) | DEMO-04/07; `cleanup.json` (artık container 0) | Yeni + Güncel CI |
| PASS / FAIL | 16 PASS, 1 FAIL (DST-04-USER: beklenen 403, gözlenen 200 — gerçek kusur) | DEMO-07, `08` | Yeni |
| ERROR / TIMEOUT / SKIPPED | Kontrollü sandbox testleri: çağrı/kurulum/teardown hatası ERROR, süre aşımı TIMEOUT, atlanan test SKIPPED | H7-02 `real-docker/result_categories.json`; aynı testler her CI'da | Güncel CI |
| Canlı ilerleme ve ETA | Yeterli veri yokken ETA `null` ("hesaplanamıyor"), tamamlanmada 0; tamamlanan/toplam 0/17 → 17/17. Bu projede yürütme ≈1 sn sürdüğünden yürütme ortasında pozitif ETA gözlenmedi; pozitif ETA'lı ilerleme kanıtı kontrollü yavaş projede (gözcü, 117 anlık görüntü) | DEMO-04, `05-canli-ilerleme-1`; H7-05 `h703-post/metrics.json` (`progress_gozcu`) | Yeni + Kayıtlı |
| Güvenlik bulguları | 7 bulgu: 6 VERIFIED, 1 UNCERTAIN; kaynaklar AUTH_TEST 1, CHECK_DEPLOY 5, DJANGO_CHECKLIST 1; tekrarlı parmak izi 0 | DEMO-08, `09` | Yeni |
| Davranışsal bulgu | AUTHZ_OBJECT_ACCESS, API1:2023, VERIFIED, kanıt `expected=403 observed=200` | DEMO-08 | Yeni |
| Bulguya özel öneri | BOLA, SECRET_KEY, CSRF/SESSION çerezi, SSL yönlendirmesi için özel öneri; `security.W004` (HSTS) genel metin alır (EK-08 kısmen) | `09` | Yeni |
| Kalıcılık | Sayfa yenilemede durum COMPLETED ve 17 test korunur; oturum düşmez | DEMO-09, `10` | Yeni |
| Sahiplik | İkinci kullanıcı 7 uçta 404 (proje, analiz, AST, yürütmeler, bulgular, test ve referans filtreleri); anonim 401 | DEMO-10 | Yeni |
| Hesap kilidi | 3 hatalı denemede 15 dk kilit; süre sunucudan; süre sonu sunucu zamanıyla | H5-03 E2E LOCK-1…4 (30/30) | Güncel CI |
| SMTP şifre sıfırlama | Yerel SMTP yakalayıcıya gerçek SMTP ile gönderim; token; yeni parola; kullanılmış/geçersiz bağlantı reddi | H5-03 E2E RESET-1…5 | Güncel CI |
| JWT yenileme yarışı | Hızlı ardışık yenilemelerde oturum düşmez | H7-01 E2E JWT-RACE (21/21) | Güncel CI |

**Bu provada gerçek LLM çağrısı yapılmadı.** LLM kanıtı kayıtlı gerçek Ollama koşularıdır; fallback adımı
kontrollü sağlayıcı hatasıdır (kapalı port).
