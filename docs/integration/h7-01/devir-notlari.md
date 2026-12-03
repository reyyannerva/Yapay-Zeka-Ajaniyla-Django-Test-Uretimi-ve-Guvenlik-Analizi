# H7-01 / #52 — Devir notları (H7-02 … H7-06)

H7-01 arayüzü, yürütme ve bulgu verisi geldiğinde değişiklik gerektirmeden bağlanabilecek biçimde hazırlandı. Aşağıdaki sözleşme mevcut modellere (`core/models/execution.py`, `core/models/security.py`, `core/progress.py`) dayanır. H7-02 farklı bir biçim seçerse yalnızca `frontend/src/lib/api/` ve `frontend/src/types/mvp.ts` uyarlanır.

## 1. Test yürütmesi (H7-02 → frontend)

**Mevcut bağlantı noktaları:**

- `ApiGeneratedTestDetail.executions: ApiTestExecution[]`: test ayrıntı panelinde yürütme yoksa "Çalıştırılmadı" gösterilir.
- `run.progress` (`execution_progress`): aşama 3, ancak `progress.total > 0` olduğunda "Henüz yok" durumundan çıkar.
- `ExecutionResultsLivePage` (`live/PendingResultsPages.tsx`): gerçek yürütme kaydı varsa tabloya dönüştürülecek tek ekran.

**Beklenen veri:**

| Alan | Kaynak | Not |
|---|---|---|
| `status` | `TestExecution.status` | PENDING, RUNNING, PASS, FAIL, ERROR, TIMEOUT, STOPPED, NOT_RUN. Yalnızca PASS başarı tonunda gösterilmeli |
| `duration_ms` | `TestExecution.duration_ms` | Yoksa `null` (0 ile doldurulmaz) |
| `observed_status` | `TestExecution.observed_status` | Beklenen durumla birlikte gösterilir |
| Güvenli log özeti | `output_excerpt`, `error_summary` | Backend sınırlamalı ve sırları temizlemeli; frontend ham çıktı göstermez |
| İlerleme | `run.progress.{total, completed, running, pending, by_status}` | Mevcut |
| ETA | **Backend hesaplamalı** (ör. `progress.eta_seconds`, `null` olabilir) | Frontend tahmin üretmez; alan yoksa ETA gösterilmez |

**Durum makinesi:** EXECUTING ve COMPLETED durumlarını H7-02 üretmeli. Frontend etiketleri (`lib/analysis-status.ts`) ve polling'in etkin durumları (`ACTIVE_STATUSES` içinde EXECUTING) hazırdır. COMPLETED uç durumdur ve polling'i durdurur.

## 2. Güvenlik bulguları (H7-02 → frontend)

Önerilen uç: `GET /api/analysis-runs/{id}/findings/`. Sahiplik `get_object` ile denetlenmeli; `ast/` ucuyla aynı desen.

| Alan | Model | Arayüz |
|---|---|---|
| `source` | AUTH_TEST, BANDIT, CHECK_DEPLOY | Bulgu türü |
| `severity` | HIGH, MEDIUM, LOW, UNKNOWN | Önem |
| `classification` | VERIFIED, POSSIBLE, UNCERTAIN | Doğrulanmış, olası veya belirsiz rozeti. Yalnızca VERIFIED "doğrulanmış" olarak sunulmalı |
| OWASP sınıfı | `details` içinde (ör. `owasp`) | Model alanı yok; H7-02 karar vermeli |
| `recommendation_key` | Öneri kataloğu anahtarı | Düzeltme önerisi metni katalogdan gelmeli |
| `file_path`, `line_number`, `evidence_excerpt` | Kanıt | Kısaltılmış ve sırları temizlenmiş olmalı |

AST ayar gözlemleri (`settings_findings`, `verified_vulnerability: false`) bulgu **değildir**. Kaynak kod analizi sekmesinde "Doğrulanmamış gözlem" olarak kalmalı, bulgu sayısına eklenmemelidir.

## 3. Bilinen konular ve öneriler (H7-05 adayları)

1. **Refresh token rotasyonu ve hızlı yenileme yarışı.** Tam sayfa yüklemesi açılışta refresh token'ı döndürür (rotation + blacklist). Önceki yüklemenin refresh yanıtı gelmeden ikinci bir yenileme yapılırsa eski token tekrar gönderilir ve oturum "süresi doldu" ekranına düşer. E2E'de gözlendi; test yüklemenin bitmesini bekleyecek şekilde yazıldı. Bu H7-01 değişikliği değildir.
   - Öneri: backend'de kısa bir yeniden kullanım toleransı (grace period), ya da frontend'de refresh sonucunun `sessionStorage`'a yanıttan önce kilitlenmesi.
2. **Groq kota aşımı.** Gerçek Groq koşusu `quota` hata sınıfıyla fallback'e düştü (ekran 16). Arayüz bunu doğru gösterdi. Başarılı LLM koşusu kanıtı için kota yenilendikten sonra şu komut çalıştırılmalı:

   ```bash
   E2E_REAL_GROQ=1 bash e2e/h7-01/run.sh
   ```

3. **Gemini ve Ollama** yalnızca yapılandırma ve hata yollarıyla doğrulandı (H6-02'deki durumla aynı). Gerçek Gemini/Ollama erişimi bu ortamda yok.
4. **AST "partial".** Demo projede `django.contrib.admin.site.urls` dış sembol olarak çözümlenemez ve "Çözümlenemeyen yapılar" altında gösterilir. Beklenen ve dürüst davranıştır.
5. **Paket boyutu.** Kod vurgulayıcıyı içeren tembel yüklenen parça (`PendingResultsPages-*.js`, yaklaşık 400 kB, gzip ile yaklaşık 112 kB) yalnızca analiz sekmelerinde yüklenir. Vite parçaya paylaşılan ilk içe aktaranın adını verir. İstenirse `manualChunks` ile ayrılabilir.

## 4. H7-04 (kanıt) ve H7-06 (demo) için

- Kanıt yolları: `docs/integration/h7-01/evidence/` (`e2e-sonuclari.json`, `api-ornekleri.json`, `ekran-goruntuleri/01…16`).
- Demo akışı (yaklaşık 5 dk):
  1. `docs/demo/h5-06/demo-verileri/ornek-proje.zip` yükle.
  2. `referans-gereksinimler.json` yükle.
  3. Kural tabanlı analiz başlat ve özetin kendiliğinden "Testler üretildi (çalıştırılmadı)" durumuna geçmesini göster.
  4. Kaynak kod analizi sekmesinde 5 metot filtresini göster.
  5. Üretilen testler sekmesinde Pytest kodu ve doğrulamayı göster.
  6. Hibrit + Groq ile fallback panelini göster.
  7. Test sonuçları sekmesinde H7-02 bağımlılığını açıkça söyle.
- Komutlar: `README.md` → "Çalıştırma".
