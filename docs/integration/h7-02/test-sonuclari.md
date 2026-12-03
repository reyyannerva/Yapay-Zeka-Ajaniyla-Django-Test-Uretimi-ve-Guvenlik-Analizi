# H7-02 Test Sonuçları

Tarih: 2026-12-03.

**Ortam:**
- Python 3.13, Django 5.2.19, DRF 3.18.3, pytest 9.2.0, Bandit 1.8.6.
- PostgreSQL 16 ve Redis (geçici).
- Node ve Vite; Playwright Chromium.

> **Docker: YOK.** `docker version` → `failed to connect to the docker API at unix:///var/run/docker.sock`.
> Daemon başlatma izni verilmedi. Bu yüzden gerçek sandbox testleri **çalıştırılmadı (SKIP)**.
> Aşağıda mock sonuçlar ile gerçek sonuçlar **ayrı** gösterilmiştir. Mock sonuçlar gerçek Docker kanıtı değildir.

## 1. Gerçek (mock içermeyen) sonuçlar

| Kapsam | Sonuç | Ne kanıtlar |
|---|---|---|
| Gerçek Bandit 1.8.6 (`test_h7_02_security.py`, 16 test) | 16 PASS | Güvenilir yapılandırma, proje ayarlarının yok sayılması, TOOL_ERROR/TIMEOUT ayrımı, literal maskeleme, checklist, OWASP, dedup, gerçek `sample_app` taraması |
| Gerçek pytest eklentisi (`test_h7_02_plugin.py`) | PASS | PASS/FAIL/ERROR/TIMEOUT/SKIPPED/xfail/xpass sınıflandırması, sahte stdout olayının reddi, collection hatası. **Not:** güvenilir sentetik testlerle host üzerinde çalışır; izolasyon kanıtı DEĞİLDİR |
| Protokol, yapılandırma, çalışma alanı (`protocol`, `sandbox_config`, `workspace_runner`) | PASS | Sabit Docker argv'si, env allowlist, limitler, güvenli kopyalama ve temizlik. Runner bölümünde `FakeExecutor` (mock) kullanılır |
| **Gerçek E2E `e2e/h7-02`** (PostgreSQL + Redis + Celery + Vite + Chromium, sandbox KAPALI) | **8 PASS / 0 FAIL**, konsol sorunu 0 | Statik güvenlik akışı uçtan uca gerçek; yürütme UNAVAILABLE ve sahte sonuç yok; 503 `sandbox_unavailable`; gövde parametresi 400; sahiplik 404, anonim 401; ekranlar |
| `test_h7_02_real_docker.py` (gerçek izolasyon probları) | **1 SKIPPED** | Gerçek Docker yok. ENGELLİ |

Gerçek E2E ayrıntısı: [evidence/e2e-sonuclari.json](evidence/e2e-sonuclari.json). Gerçek demo projesinde
(`ornek-proje.zip`) 9 bulgu çıktı:
- 8 Django checklist + 1 Bandit B105;
- tümü POSSIBLE;
- OWASP değerlerinin tümü `API8:2023`;
- SECRET_KEY değeri hiçbir yanıtta, kanıtta veya ekranda görünmüyor (`***`, `<maskelendi>`).

Ekranlar:
- [01-sonuclar-sandbox-yok.png](evidence/ekran-goruntuleri/01-sonuclar-sandbox-yok.png)
- [02-guvenlik-bulgulari.png](evidence/ekran-goruntuleri/02-guvenlik-bulgulari.png)

## 2. Mock runner ile (gerçek Docker DEĞİL)

`test_h7_02_execution.py` (23 test) ve `test_h7_02_api.py` (11 test) yürütme yolunu `FakeExecutor` ile sınar.
Container çıktısı betikle verilir; protokol, kayıt, durum makinesi ve API gerçek kodla çalışır. Tümü PASS.

Kapsanan senaryolar:
- tam akış;
- collection hatası;
- protokol ihlali;
- eksik sonuç;
- toplam zaman aşımı;
- yeniden teslim ve idempotency;
- bayat çalışma;
- kuyruk hatası;
- davranışsal bulgu;
- `check --deploy` → VERIFIED;
- `check --deploy` araç hatası;
- ETA.

## 3. Toplamlar

| Paket | Sonuç |
|---|---|
| H7-02 backend testleri (`core/tests/test_h7_02_*.py`) | **117 passed, 1 skipped** (gerçek Docker) |
| Tüm backend (`python -m pytest`, tek nihai koşu) | **1023 passed, 1 failed, 4 skipped**. 1 FAIL: H6-02 sözleşme testi yeni eklemeli alanları (`execution`, `security`) bilmiyordu. Test, H7-01'deki gibi açıkça güncellendi ve dosya yeniden koşturuldu (7 passed) |
| `makemigrations --check` | Değişiklik yok |
| Frontend vitest | **40 dosya, 310 test passed** (H7-02 bloğu: 6 test) |
| Frontend `tsc -b` + `vite build` | Hatasız |
| Ruff (H7-02 dosyaları, `--select F,E9`) | Temiz. Kalan 3 F811 önceden var olan H6-02 fixture kalıbı |

ESLint projede yapılandırılmamış (`npm run lint` betiği yok).

## 4. Tek nihai regresyon (gerçek)

| Paket | Sonuç | Kanıt |
|---|---|---|
| E2E H7-02 | 8/8 PASS | `evidence/e2e-sonuclari.json` |
| E2E H7-01 | 20/20 PASS (MVP-11 güncellendi: bulgular sekmesi artık "Araç durumları" gösterir) | `evidence/regresyon/h7-01-e2e-sonuclari.json` |
| E2E H5-03 | 30/30 PASS | `evidence/regresyon/h5-03-e2e-sonuclari.json` |
| H6-02 betiği (Groq yok) | 12/12 PASS | `evidence/regresyon/h6-02-*.json` |
| H6-06 betiği (Groq yok) | 16/16 PASS (ground truth ve kaynak SHA-256 değişmedi) | `evidence/regresyon/h6-06-*.json` |
| H6-07 betiği (Groq yok) | 13/13 PASS (referanslar değişmedi) | `evidence/regresyon/h6-07-*.json` |

Regresyon koşularının üzerine yazdığı H5-03, H6 ve H7-01 kanıt dosyaları `git checkout` ile özgün hâllerine
döndürüldü. Yeni çıktıların kopyaları `evidence/regresyon/` altında.

Gerçek Groq çağrısı yapılmadı (yeniden deneme yasak; gerek yok).

## 5. E2E sırasında bulunan ve düzeltilen sorun

- **Belirti:** İlk E2E koşusunda `/findings/` 500 döndü ve statik tarama "başarısız" kaydedildi.
- **Neden:** Geliştirme veritabanında `0007` migration'ı uygulanmamıştı (`column security_findings.confidence does not exist`). Kod hatası değil, ortam eksikliği.
- **Çözüm:** `migrate` çalıştırıldı.
- **Doğrulama:** Bu koşu, tarama çökmesinin "bulgu yok" gibi görünmediğini de gösterdi: araç durumu `static_scan: TOOL_ERROR` olarak kaydedildi.
- **Kalan eksik:** Sunucunun yanıtı 500 idi. Ayrıntı: [devir-notlari.md §3](devir-notlari.md).
