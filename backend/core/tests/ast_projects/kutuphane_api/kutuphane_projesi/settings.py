"""H6-06 kütüphane projesi ayarları (statik analiz girdisi; gizli değer ortamdan okunur)."""
import os

SECRET_KEY = os.environ.get("KUTUPHANE_SECRET_KEY", "")
DEBUG = False
ALLOWED_HOSTS = ["kutuphane.example.com"]
ROOT_URLCONF = "kutuphane_projesi.urls"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    "kutuphane",
]
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.BasicAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}
