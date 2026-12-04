import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-ganti-di-production")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # --- app kita (1 fitur = 1 app) ---
    "core",
    "accounts",
    "matching",
    "teams",
    "chat",
    "competitions",
    "notifications",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.dev_login.DevAutoLoginMiddleware",  # DEV ONLY, hapus sebelum deploy
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "accounts.middleware.ProfileRequiredMiddleware",  # paksa isi profil dulu
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "competitions.context_processors.active_competition",
                "notifications.context_processors.unread",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# PENTING: custom user harus di-set SEBELUM migrate pertama kali
AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",  # buat /admin
]

# --- SSO UI: DITUNDA dulu, login pakai username+password Django ---
# TODO: error terakhir = ParseError saat validasi ticket (django-cas-ng).
# Opsi nanti: lihat response mentah SSO UI, atau pakai library django-sso-ui.
# CAS_SERVER_URL = "https://sso.ui.ac.id/cas2/"
# CAS_VERSION = "2"
# CAS_CREATE_USER = True

# Wajib isi profil sebelum akses fitur lain? Dimatiin dulu selama dev.
REQUIRE_PROFILE = False

# DEV ONLY: auto-login sebagai user "dev" biar bisa buka halaman mana pun tanpa login (hanya jalan kalau DEBUG=True)
DEV_AUTO_LOGIN = False

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:landing"  # landing yang nentuin: profil kosong -> isi profil, else -> home
LOGOUT_REDIRECT_URL = "core:landing"

LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
