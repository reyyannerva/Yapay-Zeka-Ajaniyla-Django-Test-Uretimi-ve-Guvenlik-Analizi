# Hafta 1–9 Bütünleşik Ürün Denetimi ve Final Teslim Hazırlığı

| | |
|---|---|
| Denetlenen taban | `main` @ `9345db4` (H9-06 / PR #139 birleştirilmiş hâli) |
| Denetim dalı / PR | `quality/final-readiness-audit` / #140 |
| Kapsam | Hafta 1–9 issue'ları, kanonik 16 ister matrisi, öneri uyumu, ürün bileşenleri, bilimsel hesaplamalar, güvenlik, performans, test kalitesi, depo hijyeni, belgeler, temiz kurulum ve canlı demo |
| Kapsam dışı | Hafta 10 görevleri (#70–#75) başlatılmadı; v1.0 sürümü/etiketi oluşturulmadı; bağımsız nihai değerlendirme yapılmadı (H10-02 / #71) |

**Yöntem.** Önceki geçerli kanıtlar yeniden kullanıldı (H9-01…H9-06, H8-06, H7-04 matrisi). Uzun deneyler yeniden
koşulmadı. Bilimsel metrikler, CI'da saklanan ham mutasyon çıktılarından deterministik olarak yeniden hesaplandı.
Kod değişiklikleri yalnızca gerçek kusurlar için yapıldı ve her biri, eski kodda başarısız olan bir regression
testiyle doğrulandı. Mutlak hatasızlık iddia edilmez: bu rapor, denetlenen kapsamda bulunan ve bulunamayan
sorunları kaydeder.

---

## A. Hafta 1–9 denetimi

### A.1 İncelenen milestone ve issue'lar

| Milestone | Issue | Durum |
|---|---|---|
| Hafta 1–8 | #17–#63, #76 ve ara görevler | Bütün issue'lar kapalı. Milestone'lar GitHub'da hâlâ "open" (yalnızca kayıt düzeni; kapatma H10-05 / #74 kapsamındadır) |
| Hafta 9 | #64–#69 kapalı (**6/6**); milestone kapalı | #69'un karşılanmayan 3., 4., 5. kabul kriterleri ve 8. kriterin bağımsız kısmı, Reyyan'ın onayıyla H10-02 (#71) görevine **resmen aktarıldı** (gerekçeleriyle iki issue'da kayıtlı). Aktarım, kriterlerin karşılandığı anlamına gelmez |
| Hafta 10 | #70–#75 açık | Başlatılmadı |
| Milestone'suz | #114 açık (süreç dışı gözlemci); #1–#16 ister kayıtları açık | #114 Hafta 10 güvenlik takibi; ister kayıtları kanonik matristen izlenir |

### A.2 Kabul kriteri durumu

Kabul kriterleri her haftanın teslim raporunda kanıtla eşlenmiştir (H7-04 kanonik matris, H8-06 §, H9-06 §15).
Bu denetimde bu eşlemeler örneklenerek yeniden kontrol edildi:

- **Hafta 9:** #64–#68 kriterleri kendi raporlarında kanıtlı. #69'da 3/4/5 karşılanmadı (bağımsız değerlendirme
  engelli), 8 kısmen. Bu kriterler onaylı kapsam aktarımıyla H10-02 (#71) görevine taşındı ve hâlâ karşılanmamış
  olarak kayıtlıdır.
- **Hafta 1–7 denetim kaydı** ([`../../audit/week-01-07/bulgu-kaydi.csv`](../../audit/week-01-07/bulgu-kaydi.csv))
  34 bulgunun 22'sini "Açık" gösteriyordu. Tarihî kayıt değiştirilmedi; güncel durumları aşağıda kanıtla eşlendi.

### A.3 Hafta 1–7 denetim bulgularının güncel durumu

| Bulgu | Öncelik | Konu | Güncel durum | Kanıt |
|---|---|---|---|---|
| F-002 | P0 | Bağımsız nihai küme | **Açık** — H10-02 (#71) | H9-06 §6 |
| F-003 / F-023 | P1 | İstem rol çakışması, talimat cümleleri | Giderildi (iskelet istem `pytest_v5_scaffold`, pytest_v2) | mut5 `49760319601` (scaffold-v5r F1 0,962) |
| F-004 | P1 | Üretilen kod politikası | Giderildi | `agent/test_generation/validation/policy.py`; H9-04 8/8 engelleme; `48f9d8c` atlatma kapatma |
| F-005 | P0 | Doğrudan LLM karşılaştırma tanımı | Giderildi | `GENERATION_DIRECT_LLM_REFERENCE_FILTER`, bilimsel protokol (mut6 direct-v2-scientific) |
| F-006 | P0 | Senaryo puanlayıcısı | Giderildi | `agent/evaluation/scenario_scoring.py`, `experiments/security_eval/score_security.py` |
| F-008 | P1 | Mutasyon testi | Giderildi | `experiments/mutation`, mut5/mut6 |
| F-009 | P2 | slug rotaları | Giderildi | `project_reference.py` `lookup_field` eşlemesi |
| F-010 | P2 | Bağımlılık kilidi | Giderildi | `backend/requirements-runtime.lock.txt` |
| F-011 | P1 | PyGoat değerlendirmesi | Kısmen — geliştirme koşuları var; bağımsız sonuç H10-02 | `benchmarks/pygoat/`, H9-06 §7 |
| F-012 | P1 | Rapor servisi | Giderildi | PDQ-REPORT, PR #121, K-55; PR #138 |
| F-013 | P1 | Dağıtım | Giderildi | H8-01…H8-06 Compose |
| F-014 | P2 | Gerçek sağlayıcı doğrulaması | Giderildi | H8-03 Koşu 1 (Groq/Gemini/Ollama) |
| F-015 | P2 | Sürüm izlenebilirliği | Kısmen — istem/ayar kaydı var; uygulama sürümü G-18 → #74 | H7-04 G-18 |
| F-016 / F-017 | P2 | Sandbox istatistikleri, performans | Giderildi | H9-03 |
| F-018 | P3 | Issue kontrol listesi işaretleri | Açık (süreç) — kriterler raporlarda kanıtla eşlendi, GitHub onay kutuları işaretlenmedi | — |
| F-019 | P2 | Süreç dışı gözlemci | Açık — #114 | H9-05 |
| F-020 | P2 | Endpoint ve kod kapsamı | Kısmen — endpoint kapsamı raporda var; hedef kod `coverage.py` ölçümü yok | PDQ-REPORT bölümleri |
| F-021 | P2 | `.env.example` eksik değişkenler | **Bu denetimde giderildi** (AUD-03) | `test_env_example_coverage.py` |
| F-022 | P3 | Beklenen atlamanın başarı sayılması | Giderildi — senaryo puanlaması üretim başarısından ayrı | `score_security.py` (unsupported / not_attempted ayrı) |
| F-026 | P3 | REJECTED_POLICY iki nedeni kapsıyor | Açık (düşük) — `validation_errors` türüyle ayrılabiliyor; ayrı durum migrasyonu yapılmadı | — |
| F-031 | P2 | Aktör denetimi engelleyici değil | Kapandı (H10-02): `GENERATION_ACTOR_CHECK_BLOCKING` varsayılan açık; referans süzgeci kapalı bilimsel protokol etkilenmez | K-2 kararı verildi |
| F-032 | P3 | Kısa SCANNING geçişinin kaçırılması | Giderildi (Merve, `4e3d800`) | — |

### A.4 Eksik veya güncelliğini kaybetmiş kanıtlar

| Belge | Sorun | Düzeltme |
|---|---|---|
| Kök `README.md` | Durum "Hafta 8"; Hafta 9 çıktıları hızlı erişim tablosunda yok; hedef tablosundan ölçüm sonuçlarına bağlantı yok | Güncellendi (AUD-04). Öneri metni (gelecek zaman kipindeki proje tanımı) bilinçli olarak korundu |
| `backend/.env.example` | 21 ayar belgelenmemişti | Güncellendi (AUD-03) |
| Hafta 1–7 bulgu kaydı | 22 bulgu "Açık" görünüyor | Tarihî kayıt korunarak A.3'te güncel durum verildi |

---

## B. Tespit edilen sorunlar

### B.1 Dağılım

| Öncelik | Bulunan | Giderilen | Açık (gerekçeli) |
|---|---|---|---|
| P0 | 0 yeni (F-002 devreden) | 0 | 1 (bağımsız değerlendirme, #71) |
| P1 | 1 | 1 | 0 |
| P2 | 2 | 2 | 0 yeni (devreden: #114, F-031, LLM kapasitesi) |
| P3 | 4 | 2 | 2 |

Gerçek kusur sayısı (ürün davranışını veya teslim kalitesini bozan): **4**; hepsi giderildi.

### B.2 Bulgular

| ID | Öncelik | Bileşen | Yeniden üretme | Kök neden | Düzeltme | Regression testi | Issue / PR | Artık risk |
|---|---|---|---|---|---|---|---|---|
| AUD-01 | P1 | Frontend / raporlama | Rapor oluşturulduktan hemen sonra liste 1 satır gösteriyordu (main `af0ba62` Compose E2E R-UI-04/05 kırmızı) | Oluşturma sonrası liste yalnızca yeniden yüklemeye bağlıydı; yavaş yanıtta eski önbellek görünüyordu | Yeni rapor sorgu önbelleklerine hemen eklenir; yeniden doğrulama bloklamaz | `Reports.test.tsx` "oluşan rapor, liste yeniden yüklenmesi beklenmeden…" (eski kodda başarısız); E2E `settledRowCount` | PR #138 | Yok |
| AUD-02 | P2 | Test kalitesi | H7-04 izlenebilirlik testi, EK-08 tamamlandıktan sonra kırmızı oldu | Test, kuralı güncel matris verisine (EK-08 kısmen) bağlı olarak sınıyordu | Test kendi kopyasında koşulu kurar; kural gevşetilmedi | `test_requirement_cannot_be_complete_while_linked_supplementary_feature_is_open` | PR #139 | Yok |
| AUD-03 | P2 | Yapılandırma / belge | `config/settings.py` 21 ortam değişkenini okuyor, örnek dosyalarda yoktu (arşiv sınırları, AST sınırları, yöntem bayrakları, Celery süreleri, `SANDBOX_DOCKER_BINARY`) | Yeni ayarlar eklenirken örnek dosya güncellenmedi; bunu yakalayan test yoktu (F-021 tekrarı) | Değişkenler, settings.py'deki varsayılanlarla `backend/.env.example`'a yorum satırı olarak eklendi; yöntem bayrakları "ekip onayı gerekir" notuyla | `core/tests/test_env_example_coverage.py` (eski dosyada 21 eksikle başarısız) | Bu PR | Yok |
| AUD-04 | P3 | Belgeler | Kök README durumu "Hafta 8" | Hafta 9 kapanışında güncellenmedi | Durum, Hafta 9 satırları, ölçüm sonuçlarına bağlantı | — (belge) | Bu PR | Yok |
| AUD-05 | P3 | Frontend / UX | Canlı bulgular sekmesinde `check --deploy` bulgularında aynı metin hem açıklama hem "Kanıt" olarak iki kez görünüyordu | Backend bu kaynakta kanıtı açıklamadan türetir (`evidence = msg[:600]`) | Kanıt metni açıklamayla aynıysa tekrar gösterilmez; farklı kanıt gösterilmeye devam eder. PDF rapor değişmedi | `LiveAnalysis.test.tsx` "açıklamayla aynı olan kanıt metni…" (eski kodda başarısız) | Bu PR | Yok |
| AUD-06 | P3 | Kod temizliği | pyflakes: `loaders.py:73` kullanılmayan `op`, `reporting.py:159` yer tutucusuz f-string, `e2e/h8-04/run.py:251` kullanılmayan `refs` | — | **Değiştirilmedi**: ilk ikisi dondurulmuş H3 deney kodunda, üçüncüsü yan etkili çağrı; davranış etkisi yok | — | — | Yok |
| AUD-07 | P3 | GitHub düzeni | Hafta 1–8 milestone'ları açık | — | **Değiştirilmedi**: H10-05 (#74) kapsamı | — | #74 | Yok |

Diğer pyflakes uyarıları (yan etkili import'lar, fixture import'ları, e2e `PROBE_SOURCE`) bilinçlidir.

---

## C. Teknik ürün durumu

| Bileşen | Durum | Kanıt | Not |
|---|---|---|---|
| Backend | Çalışıyor | H9-01; CI backend 1628 test: 1616 PASS, 12 SKIPPED (gerekçeli; H9-06 §3), 0 FAIL, 0 ERROR | Sahiplik, kilitleme, sıfırlama, hız sınırları test altında |
| Frontend | Çalışıyor | H9-02; CI frontend 431/431 PASS; typecheck ve production build başarılı | Mobil kenar çubuğu, atlama bağlantısı, odak çerçeveleri, tablo taşması |
| Veritabanı | Çalışıyor | PostgreSQL 16; migration'lar CI'da sıfırdan; H9-01 kısıt testleri | Proje silme aktif analizde engelli (testli) |
| AI | Çalışıyor (sınırlı) | H8-03 gerçek üretim; H9-04; her PR'da gerçek Ollama iş akışı | Eşzamanlı gerçek LLM analizi CPU'da kapasite sınırında (H9-03 LLM-01) |
| Docker sandbox | Çalışıyor | Gerçek Docker CI işi; H9-05 izolasyon | #114 (protokol bütünlüğü) açık |
| Güvenlik | Kritik bulgu yok | H9-05 | Orta: #114, R1, R2, R10 |
| Performans | Hedefler içinde | H9-03 tur-3/tur-4 | S50 P95 ~264–275 ms, hata 0 |
| Raporlama | Çalışıyor | PDQ-REPORT, PR #138 | Seçilebilir bölümlü PDF/JSON |
| Entegrasyon | Çalışıyor | Compose temiz kurulum + E2E | — |

---

## D. Bilimsel değerlendirme

### D.1 Metrik doğruluğu (deterministik yeniden hesaplama)

Ham veri: CI artefaktları mut5 (`49760319601`, commit `b3d484c`) ve mut6 (`49766345575`, commit `1549f4c`)
`mutation.json`. Güvenlik metrikleri `experiments/security_eval/score_security.py` ile, mutasyon sayıları her
mutantın `outcome` alanı tek tek sayılarak yeniden hesaplandı. Hiçbir deney yeniden koşulmadı.

| Yöntem | Yayımlanan TP/FP/FN/TN | Yeniden hesaplanan | Denenmeyen | F1 (yayımlanan → yeniden) | Mutasyon (yayımlanan → yeniden sayım) |
|---|---|---|---|---|---|
| Kural tabanlı | 51/2/2/45 | 51/2/2/45 | 0 | 0,962 → 0,9623 | 59/64 → 59 KILLED, 5 SURVIVED |
| Doğrudan LLM (direct-v2) | 36/4/2/37 | 36/4/2/37 | 23 | 0,923 → 0,9231 | 57/64 → 57 / 7 |
| Doğrudan LLM (bilimsel) | 38/2/2/40 | 38/2/2/40 | 18 | 0,950 → 0,9500 | 56/64 → 56 / 8 |
| Hibrit (v2) | 51/4/2/44 | 51/4/2/44 | 1 | 0,944 → 0,9444 | 59/64 → 59 / 5 |

**Sonuç: yayımlanan bütün değerler ham veriyle birebir uyumlu.** `totals` alanı mutant bazlı sayımla aynı.
Etiketleme `reference_roles`; daha katı `route_kwargs` etiketlemesinde F1 0,82–0,87 aralığındadır ve H9-06'da ayrıca
raporlanır.

### D.2 Veri kümesi bağımsızlığı

H3-03 kümesi geliştirme sırasında üretici girdisi olarak kullanıldığından bağımsız değildir (H9-06 §6, F-002). Mühür
hash'leri doğrulandı (`6e69549e…`, `b5114e74…`). Bağımsız nihai küme depoda yoktur; uydurulmadı.

### D.3 Hedefler

| Hedef | Geliştirme verisinde | Kabul kriteri olarak |
|---|---|---|
| F1 ≥ 0,80 | 4 yöntemde de sağlanıyor (0,923–0,962) | **Doğrulanmadı** — bağımsız küme yok |
| İlk geçiş ≥ %70 | %83,8–%96,0 (99 senaryo); gerçek Ollama %76,5 | **Doğrulanmadı** |
| Mutasyon ≥ %50 | %87,5–%92,2 | **Doğrulanmadı** |

**Ölçülemeyen metrikler:** bağımsız kümede F1, ilk geçiş ve mutasyon; hedef kodda `coverage.py` kapsamı (F-020).
Denenmeyen senaryolar (direct-v2'de 23) paydadan çıkarılmış değil, ayrı raporlanmıştır.

### D.4 Değerlendirme commit'i ile güncel ürün ilişkisi

Ölçümler `b3d484c` / `1549f4c` (2026-12-16) üzerinde yapıldı. Sonrasında ölçümü etkileyebilecek iki değişiklik oldu:

- `48f9d8c` — üretilen kod politikasında atlatma kapatma (daha katı; ilk geçiş oranını düşürebilir, yükseltemez).
- `f3028b8` — bulgu öneri kataloğu (G-17); bulgu tespitini değil önerinin metnini değiştirir.

Bu nedenle geliştirme sonuçları güncel ürünün **yaklaşık** davranışını gösterir; bağımsız nihai koşu güncel
yapılandırmayla yapılmalıdır (H9-06 §7.1 yapılandırma kaydı → #71).

---

## E. Test sonuçları

Kaynak: denetim PR'ı CI koşusu `51422841546` (`ccb91bd`, 4/4 iş başarılı). Karşılaştırma tabanı: denetim öncesi main
koşusu `51422684991` (`9345db4`, 4/4 başarılı; backend 1626, frontend 430). Fark, bu PR'daki 2 backend ve 1 frontend
regression testidir. Birimler farklıdır;
toplanmaz.

| Tür | Sonuç | Kanıt türü |
|---|---|---|
| Backend (pytest, PostgreSQL) | 1628 test: 1616 PASS, 12 SKIPPED (gerekçeli; H9-06 §3), 0 FAIL, 0 ERROR | Gerçek DB |
| Frontend (Vitest) | 431/431 PASS; typecheck ve production build başarılı | jsdom, sahte API |
| Veritabanı | Migration'lar sıfırdan; kısıt/sahiplik testleri backend paketinde | Gerçek PostgreSQL 16 |
| API | Backend paketindeki DRF uç nokta testleri; Compose E2E'de gerçek HTTP | Gerçek |
| Gerçek tarayıcı | Compose E2E Playwright adımları (PDQ-REPORT R-UI-01…06, H9-02) | Gerçek Chromium |
| Gerçek Docker | 6/6 PASS; ayrıca gerçek Docker + tarayıcı E2E 78/78 adım | Gerçek Docker sandbox |
| AI | H9-04 mock matrisi (24+9+12+5+8+3); gerçek Ollama üretimi Compose işinde; H8-03 üç sağlayıcı | Mock ve gerçek ayrı |
| Güvenlik | H9-05 (sahiplik 19→404, JWT, sandbox izolasyonu, Bandit, pip-audit) | Gerçek, izole, sentetik veri |
| Temiz kurulum | Compose işi: boş hacimlerle `docker compose up`, sağlık kontrolleri, H8-06 akışları — 37/37 adım PASS | Gerçek |
| Canlı demo | Aynı işte kullanıcı senaryosu: giriş → proje yükleme → analiz → testler → bulgular → PDF rapor | Gerçek |

---

## F. Teslim hazırlığı

| Alan | Durum |
|---|---|
| README ve kurulum | Güncel (AUD-04); Compose kurulum, yedekleme, sorun giderme bölümleri mevcut |
| API dokümantasyonu | `/api/docs/`, `/api/redoc/` (drf-spectacular); şema her CI koşusunda `spectacular --validate --fail-on-warn` ile doğrulanıyor |
| Sistem mimarisi | `docs/diagrams/`, `docs/architecture/` |
| Kullanıcı kılavuzu | **Henüz yok** — H10-03 (#72) |
| Bilimsel raporlar | H3-06, H5-04/05, H9-06 (geliştirme verisi); nihai rapor #70/#71 |
| Demo dosyaları | Video #73, sunum #75 (Hafta 10) |
| GitHub | Açık PR yok (bu PR hariç); Hafta 9 milestone'u 6/6 kapalı |
| 16 ister | **13 tamamlandı / 3 kısmen** (İST-04, İST-11, İST-16) — kanonik matris [`../../integration/h7-04/`](../../integration/h7-04/README.md) |
| Zorunlu ürün özellikleri | H9-06 §12: kilitleme, SMTP sıfırlama, üç model, canlı ilerleme, ETA, sınıflandırma, öneriler, PDF tamamlandı; beş HTTP metodu kısmen (G-14/G-19) |

---

## G. Hafta 10 kalan işleri

| Öncelik | İş | Kapsam | Bağımlılık | Issue | Final teslim engeli |
|---|---|---|---|---|---|
| 1 | Bağımsız nihai değerlendirme (küme hazırlama, mühürleme, çapraz denetim, tek koşu) | Büyük | İki ekip üyesi; protokol | #71 | **Akademik teslim için evet** |
| 2 | Nihai rapor bölümleri | Orta | 1 | #70, #71 | Evet (teslim belgesi) |
| 3 | Kullanıcı kılavuzu, veri paylaşım politikası (G-07) | Orta | — | #72 | Evet (teslim belgesi) |
| 4 | Süreç dışı sandbox gözlemcisi | Orta | Mimari karar | #114 | Hayır |
| 5 | Eşzamanlı LLM kapasite kararı (GPU / sınır / bulut) | Ekip kararı | — | #70 | Hayır |
| 6 | Gövdeli POST/PUT senaryoları (G-14/G-19) | Orta | — | #70 | Hayır |
| 7 | v1.0 sürümü, milestone düzeni, G-18 | Küçük | 1–3 | #74 | Evet (teslim adımı) |
| 8 | Demo videosu, sunum | Orta | 7 | #73, #75 | Evet (teslim adımı) |

**Bekleyen insan kararları:** K-1 bağımsız küme sorumlusu ve çapraz denetçi (#71); K-2 `GENERATION_ACTOR_CHECK_BLOCKING`
(F-031; H10-02'de karar verildi: varsayılan açık); K-3 LLM kapasite seçeneği; K-4 H9-06 raporunun ayrıntılı incelemesi (PR #139 onayı yalnızca birleştirme içindi).

---

## H. Nihai karar

**2. Küçük ve açıkça belgelenmiş eksiklerle koşullu hazır** (yazılım ürünü olarak).

- Ürün bütün bileşenleriyle temiz kurulumdan uçtan uca çalışıyor; kritik güvenlik veya veri bütünlüğü kusuru
  bulunmadı; bu denetimde bulunan gerçek kusurlar regression testleriyle giderildi.
- Koşullar: bağımsız nihai bilimsel değerlendirme (#71) yapılmadan proje önerisindeki deneysel hedefler **kabul
  kriteri olarak doğrulanmış sayılamaz**; kullanıcı kılavuzu, nihai rapor, sürüm ve demo Hafta 10 teslim adımlarıdır.
- Final teslimi için **akademik olarak henüz hazır değil**; teknik olarak koşullu hazır.

## Yeniden üretim

```bash
# Bilimsel metrikler (CI artefaktı indirildikten sonra)
python experiments/security_eval/score_security.py <mutation.json>
# Örnek ortam dosyası kapsamı
cd backend && python -m pytest core/tests/test_env_example_coverage.py
```
