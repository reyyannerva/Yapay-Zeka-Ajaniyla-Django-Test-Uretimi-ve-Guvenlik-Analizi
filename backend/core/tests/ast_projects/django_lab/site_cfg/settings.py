"""H6-07 AST test fixture'ı — bilerek güvensiz yapılandırma (statik analiz girdisi; çalıştırılmaz)."""
SECRET_KEY = "fixture-not-a-real-secret-0000"
DEBUG = True
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "site_cfg.urls"
SESSION_COOKIE_SECURE = False
DATABASE_PASSWORD = "fixture-not-a-real-password"
MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]
