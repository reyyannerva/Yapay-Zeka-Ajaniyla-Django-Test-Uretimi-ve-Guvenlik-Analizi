# H7-02 Güvenlik Kuralları

## 1. Sandbox (değiştirilemez sözleşme)

`backend/core/sandbox/config.py::docker_run_argv` tek yerde, sabit argv üretir. Kullanıcı ve API yalnızca
analiz kimliğini seçer; image, komut, mount, env ve shell argümanı API'den **verilemez** (`execute/` gövde kabul
etmez → 400).

| Kısıt | Değer |
|---|---|
| Ağ | `--network none` |
| Kullanıcı | `--user 10001:10001` (image'da setuid bitleri kaldırıldı) |
| Yetkiler | `--cap-drop ALL`, `--security-opt no-new-privileges`, varsayılan seccomp, `--privileged` YOK |
| Dosya sistemi | `--read-only` kök; çalışma alanı **salt okunur** bind; yazma yalnızca `tmpfs` (`/tmp`, `$HOME`; `noexec,nosuid,nodev`) |
| Kaynak | `--cpus`, `--memory` = `--memory-swap`, `--pids-limit`, `--ulimit nofile/core`, log boyutu sınırı |
| Süre | Toplam süre: host tarafı zamanlayıcı → `docker kill`. Test başına süre: eklenti içinde `SIGALRM` ile TIMEOUT |
| Çıktı | Bayt sınırı aşılırsa container öldürülür; kuyruk redakte edilir |
| IPC/PID | `--ipc private`; host PID ad alanı yok |
| Socket | `/var/run/docker.sock` **hiçbir zaman** bağlanmaz (`FORBIDDEN_DOCKER_OPTIONS` testi) |
| Env | Sabit allowlist (`PYTHONPATH`, `DJANGO_SETTINGS_MODULE=tk_sandbox_settings`, `HOME`, …). Backend env'i, SECRET_KEY, DB, SMTP ve API anahtarları aktarılmaz |
| Ayarlar | `tk_sandbox_settings` shim'i: `/tmp` içinde SQLite, rastgele SECRET_KEY, e-posta `locmem` |
| Limitler | Ortam değişkeniyle yalnızca `[minimum, HARD_CAPS]` aralığında; bilinmeyen anahtar hata verir |
| Temizlik | Container her durumda `inspect` + `rm -f` edilir. Çalışma alanı `finally` ile silinir. `sandbox_cleanup` yalnızca `testkalkan-run-<id>-*` / `tk-run-*` öğelerine dokunur; **global prune yok** |

Docker izolasyonu çekirdeği paylaşır, mutlak garanti değildir. Üretimde güvenilmeyen projeler ayrı bir host/VM
üzerinde, gVisor/Kata gibi ek izolasyonla çalıştırılmalıdır. Daemon'a erişen worker root eşdeğeri yetki taşır.

### Çalışma alanı

- Yalnızca izin verilen uzantılar kopyalanır.
- VCS, venv ve medya dizinleri atlanır.
- Projenin `pytest.ini`, `conftest.py`, `setup.cfg`, `tox.ini`, `pyproject.toml`, `.bandit` ve `sitecustomize` dosyaları kopyalanmaz. Bunlar test toplama veya araç davranışını ele geçirmesin diye.
- Sembolik bağlar ve yol aşımı (`..`, mutlak yol) atlanır ve raporlanır.
- Dosya sayısı ve boyut sınırları uygulanır; aşılırsa `RESOURCE_LIMIT` hatası verilir.
- Yüklenen özgün arşiv değiştirilmez.

### Protokol

- Container'dan yalnızca `\n@@TK1 <nonce> <json>` satırları olay olarak kabul edilir.
- Nonce stdin ile verilir ve eklenti import edilirken okunur; test kodu onu göremez (fd 0 `/dev/null` olur).
- Nonce'suz veya şemaya uymayan satırlar, bilinmeyen nodeid'ler ve sıra dışı olaylar ihlal sayılır.
- Sonucu olmayan test **PASS sayılmaz**, NOT_RUN olarak kaydedilir.

## 2. Bulgu sınıflandırması (önem ve güvenden ayrı)

| Sınıf | Ne zaman | Örnek |
|---|---|---|
| **VERIFIED** | Güvenilir dinamik kanıt: sandbox'ta `manage.py check --deploy` uyarısı **veya** güvenlik testinin gözlenen HTTP durumunun beklenenden farklı olduğu FAIL | `security.W018`, `AUTHZ_OBJECT_ACCESS` (expected=404 observed=200) |
| **POSSIBLE** | Statik gösterge var, kesin doğrulama yok | Literal `DEBUG = True`, hardcoded SECRET_KEY, DRF varsayılanı AllowAny, Bandit (güven HIGH/MEDIUM), AST'de yazma işleminde AllowAny |
| **UNCERTAIN** | Analiz sınırı veya eksik bilgi | DEBUG ortam değişkenine bağlı; Bandit LOW güven |

- Yüksek önem derecesi tek başına VERIFIED yapmaz.
- AST çıktısı tek başına en fazla POSSIBLE olur.
- Birleştirmede en güçlü sınıf ve önem korunur; kanıtlar ve kaynaklar `details` içinde birikir.

## 3. OWASP eşleştirmesi

- Yalnızca **OWASP API Security Top 10 2023** (`API1:2023` … `API10:2023`) kullanılır.
- Eşleşmeyen kurallar `null` kalır. Örneğin Bandit B602 (shell injection): 2023 listesinde "Injection" kategorisi yoktur, zorla atanmaz.
- Tam tablo: `backend/core/security_analysis.py::OWASP_MAP`.

## 4. Araç durumu: "bulgu yok" ile "araç çalışmadı" asla karışmaz

`processing_metadata.security.tools.<araç>.status` değerleri şunlardır:

| Durum | Anlam |
|---|---|
| `OK` | Araç çalıştı |
| `TOOL_ERROR` | Bandit 0/1 dışında bir kodla çıktı veya rapor üretmedi |
| `TIMEOUT` | Süre aşıldı |
| `SKIPPED_LIMIT` | Boyut sınırı nedeniyle atlandı |
| `NOT_INSTALLED` | Araç kurulu değil |
| `NOT_AVAILABLE` | AST yok |
| `UNAVAILABLE` | Sandbox yok |

Arayüz, OK dışındaki her durum için uyarı gösterir.

## 5. Gizlilik

- Bandit B105/B106/B107 kanıt ve açıklamalarında literaller `<maskelendi>` ile değiştirilir.
- Checklist kanıtlarında SECRET_KEY değeri yazılmaz (`***`).
- Tüm kanıt, mesaj ve çıktı kuyrukları `core.security.redaction.redact` filtresinden geçer.
- Dosya yolları proje köküne göre görelidir; mutlak yol veya `..` içeren yol saklanmaz.
- İzolasyon kanıtında (`execution.isolation`) host yolları yoktur.
