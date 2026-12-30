"""Django ayarları — H4-01 / Issue #33.

Gizli değerler ve veritabanı bağlantısı ortam değişkenlerinden okunur (``backend/.env.example``).
Veritabanı yalnızca PostgreSQL'dir; şemadaki kısmi tekil indeks ve JSONB alanları PostgreSQL'e göre
tasarlanmıştır (docs/database/).
"""
import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

from .env import (database_config, env_bool, env_choice, env_int, env_list, env_log_level, env_str,
                  load_dotenv_file)

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv_file(BASE_DIR / ".env")

DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = env_str("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY tanımlı değil (DEBUG kapalıyken zorunludur)")
    SECRET_KEY = get_random_secret_key()  # yalnızca geliştirme: her süreçte yeni, kalıcı değil
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", ["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",  # H4-06 / Issue #38
    "axes",
    "drf_spectacular",  # H4-05 / Issue #37: OpenAPI 3 şeması
    "drf_spectacular_sidecar",  # Swagger UI/ReDoc dosyaları CDN yerine yerelden sunulur
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # CORS middleware olabildiğince üstte, CommonMiddleware'den önce olmalıdır (H4-06 / Issue #38).
    "corsheaders.middleware.CorsMiddleware",
    # H6-02 / #46: /api/ için istek kimliği (X-Request-ID) + doğrudan dönen hata yanıtlarının standart biçimi.
    "core.api.errors.StandardErrorMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # django-axes en sonda olmalıdır (kilitli istekleri yanıtlar).
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {"default": database_config()}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Kullanıcı modeli: Django'nun yerleşik ``auth.User`` modeli (veri sözlüğü K1). İlişkiler
# ``settings.AUTH_USER_MODEL`` üzerinden kurulur; özel kullanıcı modeli kullanılmaz (docs/database/README.md).
AUTH_USER_MODEL = "auth.User"

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Giriş kilidi kalıcı verisi (İST-10; Issue #33): django-axes tabloları.
# Üç başarısız denemede kullanıcı adı bazında 15 dakika kilit. Deneme sayısı
# ``axes_accessattempt.failures_since_start``, kilit bitiş zamanı ``axes_accessattemptexpiration.expires_at``.
# DRF/SimpleJWT giriş uç noktalarına entegrasyon H4-02 (#34) kapsamındadır.
# Deneme sınırı ve kilit süresi H4-06 (#38) ile ortam değişkenlerinden yapılandırılabilir
# (varsayılanlar H4-02/#33 davranışını korur: 3 deneme / 15 dakika).
AXES_FAILURE_LIMIT = env_int("AXES_FAILURE_LIMIT", 3, minimum=1)
AXES_COOLOFF_TIME = timedelta(minutes=env_int("AXES_COOLOFF_MINUTES", 15, minimum=1))
AXES_LOCKOUT_PARAMETERS = ["username"]
AXES_RESET_ON_SUCCESS = True
AXES_USE_ATTEMPT_EXPIRATION = True
AXES_ENABLE_ACCESS_FAILURE_LOG = True
# axes.W006 (IP parametresi yok) bilinçli olarak susturulur: gereksinim hesap (kullanıcı adı) bazında
# kilittir; IP bazlı istek sınırlaması H4-02 (#34) "temel istek sınırlaması" kapsamındadır.
SILENCED_SYSTEM_CHECKS = ["axes.W006"]

LANGUAGE_CODE = "tr"
TIME_ZONE = "Europe/Istanbul"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# H8-01 / #58: Docker imajında gunicorn statik dosya sunmaz; admin ve Swagger UI/ReDoc dosyaları (imaj
# oluşturulurken collectstatic ile toplanır) WhiteNoise ile sunulur. Geliştirmede kapalıdır (runserver sunar).
SERVE_STATIC = env_bool("DJANGO_SERVE_STATIC", False)
if SERVE_STATIC:
    MIDDLEWARE.insert(MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,
                      "whitenoise.middleware.WhiteNoiseMiddleware")
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "media/"

# --- Proje arşivi yükleme (H4-03 / Issue #35) ---
# Arşivler herkese açık olmayan ayrı bir kökte saklanır (core.storage.ProjectArchiveStorage); URL ile sunulmaz.
PROJECT_ARCHIVE_ROOT = Path(env_str("PROJECT_ARCHIVE_ROOT", str(BASE_DIR / "private_storage")))
# Sınırlar proje kararıdır (isterlerde sayısal değer tanımlı değildir); ortamdan değiştirilebilir.
PROJECT_UPLOAD_LIMITS = {
    "max_upload_bytes": env_int("PROJECT_UPLOAD_MAX_BYTES", 50 * 1024 * 1024, minimum=1),
    "max_total_uncompressed_bytes": env_int("PROJECT_UPLOAD_MAX_UNCOMPRESSED_BYTES", 200 * 1024 * 1024, minimum=1),
    "max_member_bytes": env_int("PROJECT_UPLOAD_MAX_MEMBER_BYTES", 20 * 1024 * 1024, minimum=1),
    "max_entries": env_int("PROJECT_UPLOAD_MAX_ENTRIES", 10_000, minimum=1),
    "max_depth": env_int("PROJECT_UPLOAD_MAX_DEPTH", 32, minimum=1),
    "max_path_length": env_int("PROJECT_UPLOAD_MAX_PATH_LENGTH", 240, minimum=16),
    "max_compression_ratio": env_int("PROJECT_UPLOAD_MAX_COMPRESSION_RATIO", 100, minimum=2),
    # Oran denetimi bu boyutun altındaki küçük girdilere uygulanmaz (yanlış pozitifleri önler).
    "ratio_check_min_bytes": env_int("PROJECT_UPLOAD_RATIO_MIN_BYTES", 1024 * 1024, minimum=0),
}
# PDQ-REPORT (İST-09): dışa aktarılan raporlar arşivler gibi URL ile sunulmayan özel bir kökte saklanır; yalnızca
# sahiplik denetimli indirme ucundan verilir. Sınırlar proje kararıdır (isterlerde sayısal değer yoktur).
REPORT_STORAGE_ROOT = Path(env_str("REPORT_STORAGE_ROOT", str(BASE_DIR / "private_reports")))
REPORT_LIMITS = {
    "max_reports_per_run": env_int("REPORT_MAX_PER_RUN", 20, minimum=1),
    "max_file_bytes": env_int("REPORT_MAX_FILE_BYTES", 25 * 1024 * 1024, minimum=1024),
}

# Desteklenen arşiv biçimleri (yalnızca ZIP); uzantı tek başına yeterli değildir, içerik de doğrulanır.
PROJECT_UPLOAD_ALLOWED_EXTENSIONS = [".zip"]

# H6-07 / #76: statik AST analizi. İzinli dizin kaynağı yalnızca bu kök altında okunur (boşsa kapalı).
PROJECT_SOURCE_DIRECTORY_ROOT = env_str("PROJECT_SOURCE_DIRECTORY_ROOT", "") or None
AST_ANALYSIS_LIMITS = {
    "max_python_files": env_int("AST_MAX_PYTHON_FILES", 3000, minimum=1),
    "max_file_bytes": env_int("AST_MAX_FILE_BYTES", 1024 * 1024, minimum=1024),
    "max_total_bytes": env_int("AST_MAX_TOTAL_BYTES", 30 * 1024 * 1024, minimum=1024),
    "max_fixture_bytes": env_int("AST_MAX_FIXTURE_BYTES", 2 * 1024 * 1024, minimum=1024),
}
# Üretim girdisi: "ast" (varsayılan, gerçek analiz) | "controlled_fixture" (yalnızca açıkça ayrılmış test/deney ortamı).
GENERATION_INPUT_SOURCE = env_str("GENERATION_INPUT_SOURCE", "ast")
if GENERATION_INPUT_SOURCE not in ("ast", "controlled_fixture"):
    raise ImproperlyConfigured("GENERATION_INPUT_SOURCE 'ast' veya 'controlled_fixture' olmalıdır.")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",  # H4-05 / Issue #37
    # H6-02 / #46: standart hata gövdesi (code/detail/errors), beklenmeyen hatalarda 500 JSON, maskeleme.
    "EXCEPTION_HANDLER": "core.api.errors.api_exception_handler",
}

# --- Kimlik doğrulama / yetkilendirme (H4-02 / Issue #34) ---
# SimpleJWT token süreleri ve blacklist. Süreler ortamdan okunur (H4-06 #38 ile genişletilir).
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env_int("JWT_ACCESS_MINUTES", 15, minimum=1)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env_int("JWT_REFRESH_DAYS", 7, minimum=1)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,  # başarılı girişte last_login + axes sayaç sıfırlama sinyali
    # H7-05 (#56): rotasyon yarışı için kısa yeniden kullanım toleransı (core/auth/refresh.py).
    "TOKEN_REFRESH_SERIALIZER": "core.auth.refresh.GraceTokenRefreshSerializer",
}
# Döndürülmüş refresh token'ın aynı çifti yeniden alabileceği süre (sn). 0 = SimpleJWT varsayılanı (tolerans yok).
JWT_REFRESH_REUSE_GRACE_SECONDS = env_int("JWT_REFRESH_REUSE_GRACE_SECONDS", 10, minimum=0)
# Rotasyonu jti başına tekilleştiren kilit (core/auth/locks.py): kilidin kendiliğinden düşme süresi ve kilidi alamayan
# isteğin önbellekteki çifti bekleme üst sınırı (sn). Bekleme dolarsa 503 (ikinci rotasyon yapılmaz).
JWT_REFRESH_LOCK_TTL_SECONDS = env_int("JWT_REFRESH_LOCK_TTL_SECONDS", 10, minimum=1, maximum=60)
JWT_REFRESH_LOCK_WAIT_SECONDS = env_int("JWT_REFRESH_LOCK_WAIT_SECONDS", 3, minimum=0, maximum=30)

# E-posta (şifre sıfırlama). Testte ve varsayılan geliştirmede konsol/locmem; üretimde SMTP (#38).
EMAIL_BACKEND = env_str("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = env_str("DEFAULT_FROM_EMAIL", "noreply@localhost")
# Şifre sıfırlama bağlantısının yönlendirileceği frontend adresi (uid/token eklenir).
FRONTEND_PASSWORD_RESET_URL = env_str(
    "FRONTEND_PASSWORD_RESET_URL", "http://localhost:5173/reset-password"
)
# Sıfırlama token geçerlilik süresi (saniye); Django PASSWORD_RESET_TIMEOUT.
PASSWORD_RESET_TIMEOUT = env_int("PASSWORD_RESET_TIMEOUT", 3600, minimum=60)

# Giriş denemelerine temel istek sınırlaması (İST-10): anonim login çağrıları için.
REST_FRAMEWORK.setdefault("DEFAULT_THROTTLE_CLASSES", [])
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
    "login": env_str("LOGIN_THROTTLE_RATE", "10/min"),
    # H4-03: kullanıcı başına arşiv yükleme sınırı (kaynak tüketimine karşı).
    "project_upload": env_str("PROJECT_UPLOAD_THROTTLE_RATE", "30/hour"),
    # H6-02 / #46: kullanıcı başına analiz/test üretimi başlatma sınırı (LLM kotası ve kaynak koruması).
    "analysis_create": env_str("ANALYSIS_CREATE_THROTTLE_RATE", "60/hour"),
    # PDQ-REPORT: kullanıcı başına rapor oluşturma (PDF üretimi CPU kullanır).
    "report_create": env_str("REPORT_CREATE_THROTTLE_RATE", "30/hour"),
}
# H8-02 / #59: X-Forwarded-For'a varsayılan olarak güvenilmez (istemci yazabilir; sınır atlatılırdı). DRF'nin kendi
# kimliklendirmesi REMOTE_ADDR kullanır; kimlik uçlarının sınırı (core/auth/client_ip.py) başlığı yalnızca isteği
# doğrudan ileten güvenilen ters vekilden kabul eder. Compose'da: TRUSTED_PROXY_HOSTS=frontend.
REST_FRAMEWORK["NUM_PROXIES"] = 0
TRUSTED_PROXY_HOSTS = env_list("TRUSTED_PROXY_HOSTS", [])

# =====================================================================
# Ortam yapılandırması ve backend güvenlik kontrolleri (H4-06 / Issue #38)
# =====================================================================

# --- CORS / CSRF (frontend erişimi) ---
# İzin verilen frontend adresleri ortamdan yapılandırılır (yıldız izin kullanılmaz).
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", ["http://localhost:5173", "http://127.0.0.1:5173"])
CORS_ALLOW_CREDENTIALS = env_bool("CORS_ALLOW_CREDENTIALS", True)
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", CORS_ALLOWED_ORIGINS)

# --- E-posta / SMTP (şifre sıfırlama) ---
# EMAIL_BACKEND SMTP değilse (varsayılan konsol) aşağıdaki değerler kullanılmaz; gizli bilgi .env'dedir.
EMAIL_HOST = env_str("EMAIL_HOST", "localhost")
EMAIL_PORT = env_int("EMAIL_PORT", 587, minimum=1, maximum=65535)
EMAIL_HOST_USER = env_str("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env_str("EMAIL_HOST_PASSWORD", "")  # yalnızca ortamdan; repoya yazılmaz
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)
EMAIL_TIMEOUT = env_int("EMAIL_TIMEOUT", 10, minimum=1)

# --- Paylaşılan önbellek (deploy öncesi kalite çalışması, PDQ-AUTH) ---
# İstek sınırları (throttle), JWT refresh grace önbelleği ve rotasyon kilidi önbellek üzerinden çalışır. Çok süreçli
# dağıtımda (gunicorn worker'ları + Celery) bu durumun PAYLAŞILMASI gerekir; aksi halde hız sınırları worker sayısıyla
# çarpılır ve refresh yarışı süreçler arasında korunamaz. CACHE_URL verilirse Django'nun yerleşik Redis arka ucu
# kullanılır; verilmezse süreç içi önbellek yalnızca DEBUG/test içindir — üretimde sistem kontrolü (core/checks.py)
# başlatmayı durdurur (ALLOW_PROCESS_LOCAL_CACHE=true ile yalnızca tek süreçli kurulumda bilerek açılabilir).
CACHE_URL = env_str("CACHE_URL", "")
if CACHE_URL:
    if not CACHE_URL.startswith(("redis://", "rediss://")):
        raise ImproperlyConfigured("CACHE_URL redis:// veya rediss:// ile başlamalıdır")
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": CACHE_URL,
            "KEY_PREFIX": "tk",
            "OPTIONS": {"socket_connect_timeout": 2, "socket_timeout": 2},
        }
    }
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "testkalkan-local"}}
ALLOW_PROCESS_LOCAL_CACHE = env_bool("ALLOW_PROCESS_LOCAL_CACHE", False)

# --- Redis / Celery (asenkron analiz/test üretimi — H6-01 / #45) ---
CELERY_BROKER_URL = env_str("CELERY_BROKER_URL", "redis://127.0.0.1:6379/0")
CELERY_RESULT_BACKEND = env_str("CELERY_RESULT_BACKEND", CELERY_BROKER_URL)
# Testlerde broker olmadan senkron çalıştırma (True) — CI/birim testleri için.
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_TASK_EAGER_PROPAGATES = env_bool("CELERY_TASK_EAGER_PROPAGATES", True)
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TIMEZONE = TIME_ZONE
# Görev zaman aşımları: uzun LLM üretimi için üst sınır; soft limit önce tetiklenir.
CELERY_TASK_SOFT_TIME_LIMIT = env_int("CELERY_TASK_SOFT_TIME_LIMIT", 540, minimum=1)
CELERY_TASK_TIME_LIMIT = env_int("CELERY_TASK_TIME_LIMIT", 600, minimum=2)
# H6-02 / #46: broker erişilemezken API isteğinin uzun süre asılı kalmaması için yayınlama denemeleri sınırlı
# tutulur; sonuç 503 + QUEUE_ERROR olarak döner (yanıltıcı başarı yok).
CELERY_BROKER_CONNECTION_TIMEOUT = env_int("CELERY_BROKER_CONNECTION_TIMEOUT", 3, minimum=1)
# H6-02 / #46: Celery worker kök logger'ı devralmasın; Django LOGGING'deki RedactingFilter worker'da da
# geçerli kalır (aksi hâlde LLM hataları worker loguna maskelenmeden yazılırdı).
CELERY_WORKER_HIJACK_ROOT_LOGGER = False
# Bayat aktif analiz (hard time limit, worker çökmesi, kaybolan mesaj): bu süreden uzun süredir
# güncellenmeyen aktif kayıt, yeni istek geldiğinde TASK_LOST ile sonlandırılır (kalıcı 409 önlenir).
ANALYSIS_STALE_AFTER_SECONDS = env_int("ANALYSIS_STALE_AFTER_SECONDS", CELERY_TASK_TIME_LIMIT + 300, minimum=60)

# --- H7-02 / #53: izole test yürütme (Docker sandbox) ve güvenlik analizi ---
# Sandbox varsayılan KAPALIDIR: Docker daemon erişimi olmayan ortamda testler çalıştırılmaz, sahte sonuç
# üretilmez (kayıt GENERATED kalır, nedeni processing_metadata["execution"]'da). Image/komut/mount/ortam API'den
# belirlenemez; sınırlar yalnızca daraltılabilir (core.sandbox.config.HARD_CAPS).
SANDBOX = {
    "ENABLED": env_bool("SANDBOX_ENABLED", False),
    "AUTO_EXECUTE": env_bool("SANDBOX_AUTO_EXECUTE", True),
    "IMAGE": env_str("SANDBOX_IMAGE", "testkalkan-sandbox:h7-02"),
    "DOCKER_BINARY": env_str("SANDBOX_DOCKER_BINARY", "docker"),
    # H8-01 / #58, H8-05 / #62: Compose dağıtımında worker daemon'a yalnızca sandbox-gate (istek gövdesi politika
    # kapısı) → socket proxy zinciriyle ulaşır (tcp://sandbox-gate:2375). Boşsa Docker CLI varsayılanı kullanılır (geliştirme makinesi).
    "DOCKER_HOST": env_str("SANDBOX_DOCKER_HOST", ""),
    "WORK_ROOT": env_str("SANDBOX_WORK_ROOT", ""),
    "LIMITS": {
        "total_timeout_s": env_int("SANDBOX_TOTAL_TIMEOUT_S", 300, minimum=10),
        "per_test_timeout_s": env_int("SANDBOX_PER_TEST_TIMEOUT_S", 30, minimum=1),
        "memory_mb": env_int("SANDBOX_MEMORY_MB", 768, minimum=128),
        "pids": env_int("SANDBOX_PIDS", 256, minimum=32),
    },
}
SECURITY_STATIC_SCAN = env_bool("SECURITY_STATIC_SCAN", True)
CELERY_TASK_PUBLISH_RETRY = True
CELERY_TASK_PUBLISH_RETRY_POLICY = {
    "max_retries": env_int("CELERY_PUBLISH_MAX_RETRIES", 2, minimum=0),
    "interval_start": 0, "interval_step": 0.5, "interval_max": 1,
}

# --- Uygulama sürümü (H10-03 / G-18, İST-13) ---
# İmaj derlemesinde APP_VERSION / APP_COMMIT derleme argümanlarıyla verilir (backend/Dockerfile); her analiz
# kaydının üretim özetine yazılır. Verilmezse "dev" ve commit yok (null) olarak kaydedilir; değer uydurulmaz.
APP_VERSION = env_str("APP_VERSION", "dev")
APP_COMMIT = env_str("APP_COMMIT", "")

# --- AI model sağlayıcıları (İST-05, İST-11) ---
# Anahtarlar/servis adresleri ortamdan okunur. Eksik anahtar veya erişilemeyen yerel servis
# backend başlangıcını ENGELLEMEZ; sağlayıcı gerçekten kullanıldığında anlaşılır hata döndürülür
# (bkz. core.providers.require_llm_provider). Gizli anahtarlar hiçbir çıktıya yazılmaz.
LLM_DEFAULT_PROVIDER = env_str("LLM_DEFAULT_PROVIDER", "groq")
LLM_REQUEST_TIMEOUT = env_int("LLM_REQUEST_TIMEOUT", 60, minimum=1)
# H8-03 / #60: geçici sağlayıcı hatalarında (dakikalık hız sınırı, 5xx, bağlantı; zaman aşımı en fazla 1 kez)
# sınırlı yeniden deneme. Sağlayıcının önerdiği bekleme LLM_RETRY_MAX_WAIT_S'yi aşarsa beklenmez, hata hemen döner.
# 0 yeniden denemeyi kapatır. Günlük kota, kimlik doğrulama ve model hataları hiçbir zaman denenmez.
LLM_TRANSIENT_RETRIES = env_int("LLM_TRANSIENT_RETRIES", 2, minimum=0)
# 60 sn bir dakikalık hız penceresini kapsar (Gemini ücretsiz katmanı: 15 istek/dk, öneri ~59 sn). Celery görev
# süre sınırı (CELERY_TASK_SOFT_TIME_LIMIT) bekleme dahil tüm üretimi kapsar; aşılırsa kayıt TASK_TIMEOUT olur.
LLM_RETRY_MAX_WAIT_S = env_int("LLM_RETRY_MAX_WAIT_S", 60, minimum=0)
# Hafta 1–7 denetimi: istem sürümü (boş: ürün varsayılanı) ve bilimsel doğrudan LLM protokolü (F-005).
LLM_PROMPT_VERSION = env_str("LLM_PROMPT_VERSION", "")
GENERATION_DIRECT_LLM_REFERENCE_FILTER = env_bool("GENERATION_DIRECT_LLM_REFERENCE_FILTER", True)
# Aktör denetimi (F-031): kimliği doğrulanmış rolde isteği anonim gönderen ya da anonim rolde kimlik doğrulayan
# test INVALID sayılır (yürütülmez; hibritte kural tabanlı eşdeğeriyle değiştirilir). H10-02 ekip kararı (K-2
# revize): varsayılan AÇIK — geliştirme verisinde kural tabanlı 99 testte yanlış alarm yok. Referans süzgeci kapalı
# bilimsel doğrudan LLM protokolünü etkilemez. "false" ile yalnızca kayıt moduna (actor_match) döner.
GENERATION_ACTOR_CHECK_BLOCKING = env_bool("GENERATION_ACTOR_CHECK_BLOCKING", True)
LLM_PROVIDERS = {
    "groq": {
        "requires": "api_key",
        "api_key": env_str("GROQ_API_KEY", ""),
        # NOT: #45 önerisi "Llama 3.3 70B" idi; Groq bu modeli kaldırdı. Varsayılan, hesapta mevcut ve
        # projenin H3-05/H5-05 gerçek koşularında kullanılan açık-ağırlıklı modeldir. GROQ_MODEL ile
        # değiştirilebilir (bkz. docs/architecture ve PR notu).
        "model": env_str("GROQ_MODEL", "openai/gpt-oss-120b"),
    },
    "gemini": {
        "requires": "api_key",
        "api_key": env_str("GEMINI_API_KEY", ""),
        # H8-03 / #60 (2026-12-22 gerçek çağrı): gemini-1.5-flash listede yok, gemini-2.5-flash(-lite) yeni
        # kullanıcılara kapalı (404). 3.5+ modeller bu LiteLLM sürümünde temperature'ı reddediyor; tekrarlanabilirlik
        # protokolü temperature=0 sabitlediği için onu kabul eden kalıcı (preview olmayan) model seçildi.
        "model": env_str("GEMINI_MODEL", "gemini-3.1-flash-lite"),
    },
    "ollama": {
        # Yerel servis; API anahtarı gerektirmez.
        "requires": "base_url",
        "base_url": env_str("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        "model": env_str("OLLAMA_MODEL", "llama3"),
    },
}
# H6-02 / #46: API'de seçilebilecek modellerin sunucu tarafı izin listesi (sağlayıcı başına). İstemci
# yalnızca bu listedeki bir modeli seçebilir; API anahtarı / servis adresi istemciden ASLA alınmaz.
# Varsayılan liste yalnızca yapılandırılmış modeldir. İsterlerdeki Groq Llama 3.3 70B
# (`llama-3.3-70b-versatile`) Groq model listesinde (2026-12-02 kontrolü) artık bulunmadığından varsayılan
# listeye alınmadı; gerekirse GROQ_ALLOWED_MODELS ile eklenebilir (bkz. docs/integration/h6-02).
LLM_ALLOWED_MODELS = {
    "groq": env_list("GROQ_ALLOWED_MODELS", [LLM_PROVIDERS["groq"]["model"]]),
    "gemini": env_list("GEMINI_ALLOWED_MODELS", [LLM_PROVIDERS["gemini"]["model"]]),
    "ollama": env_list("OLLAMA_ALLOWED_MODELS", [LLM_PROVIDERS["ollama"]["model"]]),
}
# LiteLLM sağlayıcı soyutlaması (opsiyonel ayarlar).
LITELLM_SETTINGS = {
    "default_provider": LLM_DEFAULT_PROVIDER,
    "request_timeout": LLM_REQUEST_TIMEOUT,
}
# LiteLLM, token sayımı için tiktoken `cl100k_base` önbelleğini kullanır ve varsayılan olarak paket
# içindeki klasöre yazar. OneDrive gibi senkronlanan/uzun yollarda geçici dosya yeniden adlandırması
# başarısız olur (FileNotFoundError). Önbelleği kararlı, senkronlanmayan bir dizine yönlendiririz;
# litellm bu ortam değişkenini import anında okur, bu yüzden burada (herhangi bir litellm import'undan
# önce) ayarlanır. CUSTOM_TIKTOKEN_CACHE_DIR ile geçersiz kılınabilir.
LITELLM_TIKTOKEN_CACHE_DIR = env_str(
    "CUSTOM_TIKTOKEN_CACHE_DIR", os.path.join(os.path.expanduser("~"), ".cache", "litellm_tiktoken")
)
os.environ["CUSTOM_TIKTOKEN_CACHE_DIR"] = LITELLM_TIKTOKEN_CACHE_DIR
os.makedirs(LITELLM_TIKTOKEN_CACHE_DIR, exist_ok=True)

# --- Üretim güvenlik sertleştirmesi (DEBUG kapalıyken; check --deploy uyarıları) ---
SECURE_CONTENT_TYPE_NOSNIFF = True
# H8-01 / #58: container healthcheck'leri servis içinden düz HTTP ile yapılır; sağlık uçları HTTPS
# yönlendirmesinden muaftır (yanıtlarında gizli veya kullanıcıya ait bilgi yoktur).
SECURE_REDIRECT_EXEMPT = [r"^api/health/"]
if not DEBUG:
    SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", True)
    CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", True)
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", 31_536_000, minimum=0)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", True)
    SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", True)
    # Ters vekil sunucu arkasında HTTPS'i doğru algılamak için (yalnızca güvenilen proxy ile).
    if env_bool("SECURE_PROXY_SSL_HEADER", True):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# --- API dokümantasyonu (H4-05 / Issue #37) ---
# Şema ve Swagger UI erişimi: API_DOCS_PUBLIC=true iken herkese açık (geliştirme varsayılanı = DEBUG);
# false iken yalnızca personel (is_staff) kullanıcılar (yönetici oturumu veya JWT) erişebilir.
API_DOCS_PUBLIC = env_bool("API_DOCS_PUBLIC", DEBUG)
SPECTACULAR_SETTINGS = {
    "TITLE": "Yapay Zekâ Ajanıyla Django Test Üretimi ve Güvenlik Analizi API",
    "DESCRIPTION": (
        "Hafta 4 backend API'si: SimpleJWT kimlik doğrulama, hesap kilidi ve şifre sıfırlama (H4-02), "
        "proje yönetimi ve güvenli ZIP yükleme (H4-03), analiz çalıştırmaları ve referans gereksinimler "
        "(H4-04). Korumalı uç noktalar `Authorization: Bearer <access token>` ister. Ayrıntılı kılavuz: "
        "docs/api/README.md."
    ),
    "VERSION": "0.4.0",
    "OAS_VERSION": "3.0.3",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": ["core.api.docs.ApiDocsPermission"],
    "SERVE_AUTHENTICATION": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    # İstek ve yanıt bileşenleri ayrılır: salt okunur alanlar istek şemasında, write_only alanlar yanıtta görünmez;
    # dosya alanları istek şemasında ikili (binary) olarak gösterilir.
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/",
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": False, "displayOperationId": False, "filter": True},
    "TAGS": [
        {"name": "Kimlik Doğrulama", "description": "SimpleJWT giriş, token yenileme, çıkış ve oturum bilgisi."},
        {"name": "Parola İşlemleri", "description": "E-posta ile şifre sıfırlama talebi ve yeni parola belirleme."},
        {"name": "Proje Yükleme", "description": "multipart/form-data ile ZIP arşivi yükleyerek proje oluşturma."},
        {"name": "Proje Yönetimi", "description": "Kullanıcının projelerini listeleme, görüntüleme, güncelleme, silme."},
        {"name": "Analiz İşlemleri", "description": "Analiz çalıştırması oluşturma (QUEUED), listeleme ve detay."},
        {"name": "Referans Gereksinimler", "description": "Bağımsız referans gereksinim JSON'u (ROLE, ACCESS_RULE, "
                                                         "DEPLOY_EXPECTATION) CRUD."},
        {"name": "Raporlar", "description": "Analiz raporu (PDF/JSON, seçilebilir bölümler) oluşturma, listeleme, "
                                            "sahiplik denetimli indirme ve silme."},
    ],
    "ENUM_NAME_OVERRIDES": {
        "AnalysisRunStatusEnum": "core.models.analysis.AnalysisRunStatus",
        "AnalysisMethodEnum": "core.models.analysis.AnalysisMethod",
        "LlmProviderEnum": "core.models.analysis.LlmProvider",
        "ProjectSourceTypeEnum": "core.models.project.ProjectSourceType",
        "ProjectValidationStatusEnum": "core.models.project.ProjectValidationStatus",
        # H6-03 / #47: GeneratedTest.validation_status, Project.validation_status ile aynı alan adını
        # taşıdığından enum adı çakışmasını önlemek için açıkça adlandırılır.
        "TestValidationStatusEnum": "core.models.generation.TestValidationStatus",
        "RequirementCategoryEnum": "core.models.requirement.RequirementCategory",
        "RequirementSourceEnum": "core.models.requirement.RequirementSource",
        "HttpMethodEnum": "core.choices.HttpMethod",
        "ArchiveErrorCodeEnum": "core.api.schema.ARCHIVE_ERROR_CODES",
        "ArchiveEntryReasonEnum": "core.api.schema.ARCHIVE_ENTRY_REASONS",
        # H7-02 / #53: yürütme durumu ve bulgu önem/güven seviyeleri (Severity ile Confidence aynı değer kümesi).
        "TestExecutionStatusEnum": "core.models.execution.ExecutionStatus",
        "FindingLevelEnum": "core.models.security.Severity",
    },
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
    ],
}


# =====================================================================
# Loglama, hata izleme ve hassas bilgi maskeleme (H6-02 / #46, H8-04 / #61)
# =====================================================================
# Bütün loglar stdout'a (Docker log sürücüsü) gider. Ortak biçim ve alanlar core/observability.py'dedir:
# ts, level, service, logger, event, message, request_id, analysis_run_id, task_id, fields, exc.
# Gizli değerler RedactingFilter ile maskelenir (mesaj, yığın izi ve olay alanları).
#   LOG_FORMAT        json (dağıtım varsayılanı) | text (DEBUG=true iken varsayılan; okunur tek satır)
#   LOG_LEVEL         kök logger (üçüncü taraf kütüphaneler), varsayılan WARNING
#   CORE_LOG_LEVEL    uygulama olayları (core.*), varsayılan INFO; DEBUG test bazında sonuçları da yazar
#   DJANGO_LOG_LEVEL  django.* logger'ları, varsayılan WARNING (django.request 4xx/5xx ayrıntıları)
#   CELERY_LOG_LEVEL  celery.* logger'ları, varsayılan INFO (görev alındı/tamamlandı satırları)
from core.observability import LOG_FORMATS, build_logging_config  # noqa: E402

LOG_FORMAT = env_choice("LOG_FORMAT", "text" if DEBUG else "json", LOG_FORMATS)
LOGGING = build_logging_config(
    log_format=LOG_FORMAT,
    root_level=env_log_level("LOG_LEVEL", "WARNING"),
    core_level=env_log_level("CORE_LOG_LEVEL", "INFO"),
    extra_loggers={
        "django": env_log_level("DJANGO_LOG_LEVEL", "WARNING"),
        "celery": env_log_level("CELERY_LOG_LEVEL", "INFO"),
        # Bandit eklenti yükleyicisi, kullanılmayan isteğe bağlı biçimlendiricinin (sarif) bağımlılığı yokken her
        # yeni worker sürecinde ERROR yazar; bu sahte hata kaydı hata izlemeyi yanıltır. Bandit'in gerçek hataları
        # araç durumu olarak ayrıca loglanır (security.tool.failed).
        "stevedore.extension": "CRITICAL",
    },
)
