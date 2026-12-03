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
- Nonce stdin ile verilir ve eklenti import edilirken okunur (fd 0 sonra `/dev/null` olur); ortam değişkeninde veya `/proc`'ta yoktur.
- Nonce'suz veya şemaya uymayan satırlar, bilinmeyen nodeid'ler ve sıra dışı olaylar ihlal sayılır.
- Sonucu olmayan test **PASS sayılmaz**, NOT_RUN olarak kaydedilir.
- Container'ın host tarafından gözlenen çıkış kodu, eklentinin bildirdiği `session_end.exitstatus` ile uyuşmalıdır (`EXIT_MISMATCH`).

### Güven sınırı (protokol kurcalamaya karşı dayanıklı DEĞİLDİR)

Eklenti, test kodu ve hedef uygulama **aynı Python sürecinde** çalışır. Gerçek Docker koşusunda doğrulandı:
test kodu `sys.modules["tk_pytest_plugin"]._NONCE`/`_emit` ile nonce'u kullanıp **kendi** sonucunu yazabilir
(`test_h7_02_real_docker.py::test_real_result_categories_collection_error_and_event_forgery`). Bu nedenle:

| Durum | Host davranışı |
|---|---|
| Yanlış nonce'lu satır (sonuç kanalına doğrudan yazılsa bile) | Reddedilir (`BAD_NONCE`); kurcalama sayılmaz, çünkü nonce sızmamıştır |
| Doğru nonce ile kural dışı olay (çift start/result, `EXIT_MISMATCH` vb.) | `integrity.tamper_suspected = true` |
| Çelişkili olay alan test | Bildirilen sonuç kabul edilmez → `ERROR` + `PROTOCOL` + `INFRASTRUCTURE`, `reason=CONFLICTING_EVENTS` |
| Akış şüpheli iken davranışsal güvenlik bulgusu | `VERIFIED` değil `POSSIBLE`; `tools.behavioural.status = DEGRADED` |

Kalan sınır: çelişki üretmeden yalnızca sahte sonuç yazıp gerçek olayı bastıran (ör. `os._exit`) hedef kod
kısmen `session_end`/çıkış kodu tutarlılığıyla yakalanır; tam garanti yoktur. **Kontrollü fixture'larda** sonuçlar
güvenilirdir. **Güvenilmeyen hedef kodun** bildirdiği sonuçlar, özellikle "açık yok" yönündeki PASS sonuçları,
sınırlı kanıt değeri taşır. Güçlü bütünlük için sonuçların süreç dışı bir gözlemciden (ayrı süreç/ayrı container
ve salt-yazılır kanal) toplanması gerekir. Bu H7-05/H8 kapsamında bir mimari değişikliktir.

### Kaynak sınırı sonlandırması (OOM)

GitHub Actions'taki gerçek Docker 28 / cgroup v2 ortamında, çekirdek OOM ile öldürülen container için
`docker inspect` bazı koşularda `OOMKilled=false` döndürdü. Host container'ı kendisi öldürmediyse (süre veya
çıktı sınırı) 137 (SIGKILL) çıkışı da kaynak sınırı sonlandırması sayılır (`oom_inferred_from_exit_137`). Çalışma
`FAILED / EXECUTION_ERROR` olur, yarım kalan test `ERROR/OOM` kaydedilir, bitmiş sonuçlar korunur.

## 2. Bulgu sınıflandırması (önem ve güvenden ayrı)

| Sınıf | Ne zaman | Örnek |
|---|---|---|
| **VERIFIED** | Güvenilir dinamik kanıt: sandbox'ta `manage.py check --deploy` uyarısı **veya** güvenlik testinin gözlenen HTTP durumunun beklenenden farklı olduğu FAIL | `security.W018`, `AUTHZ_OBJECT_ACCESS` (expected=404 observed=200) |
| **POSSIBLE** | Statik gösterge var, kesin doğrulama yok | Literal `DEBUG = True`, hardcoded SECRET_KEY, DRF varsayılanı AllowAny, Bandit (güven HIGH/MEDIUM), AST'de yazma işleminde AllowAny |
| **UNCERTAIN** | Analiz sınırı veya eksik bilgi | DEBUG ortam değişkenine bağlı; Bandit LOW güven |

- Yüksek önem derecesi tek başına VERIFIED yapmaz.
- AST çıktısı tek başına en fazla POSSIBLE olur.
- Birleştirmede en güçlü sınıf ve önem korunur; kanıtlar ve kaynaklar `details` içinde birikir.
- Sınıf yükselirse görünen başlık, açıklama, kanıt ve güven değeri de güçlü kaynağa geçer. Böylece VERIFIED bir kayıtta statik "doğrulanmış açık değildir" ifadesi kalmaz; önceki kanıt `details.evidence` içinde durur.

### Tekilleştirme anahtarları (aynı sorun = aynı anahtar)

| Sorun | Birleşen kaynaklar |
|---|---|
| DEBUG açık | checklist `DEBUG_ENABLED` + `check --deploy` `security.W018` |
| Güvenli çerez / SSL yönlendirme | checklist `*_DISABLED` + `security.W012`, `W016`, `W008` |
| Eksik Security/XFrame/CSRF middleware'i | checklist `MIDDLEWARE_MISSING:<ad>` + `security.W001`, `W002`, `W003` |
| Kaynak kodda sabit SECRET_KEY | checklist `SECRET_KEY_HARDCODED*` + Bandit `B105/B106/B107`. Yalnızca **aynı dosya ve satırda** birleşir |
| Zayıf SECRET_KEY | yalnızca `security.W009` (`SECRET_KEY_WEAK`). Sabit kodlanmış anahtarla birleştirilmez; W009 "sabit kodlanmış" iddiasını doğrulamaz |
| Davranışsal erişim | endpoint + metot + kural + rol |

Farklı sorunlar, önem veya OWASP kategorisi aynı olsa da birleştirilmez. Yeniden tarama ve Celery yeniden
teslimi kayıt çoğaltmaz: fingerprint benzersiz kısıtı ve `select_for_update` ile güncellenir. Bu, gerçek E2E
`H702D-07`'de doğrulandı.

## 3. OWASP eşleştirmesi

- Yalnızca **OWASP API Security Top 10 2023** (`API1:2023` … `API10:2023`) kullanılır. Issue #53 metni "OWASP Top 10" der. Projenin yerleşik taksonomisi ise H3 bağımsız referansından (`benchmarks/drf_fixtures/scenarios`, ör. "BOLA/IDOR, OWASP API1:2023") ve veri modelindeki `OWASP_API_2023_REGEX` kısıtından beri API Security Top 10 2023'tür. Web uygulaması listesi (OWASP Top 10 2021) **kullanılmaz**; iki taksonomi karıştırılmaz.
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
