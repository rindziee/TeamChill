import os
from pathlib import Path

import dj_database_url

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # di Vercel env var diisi lewat dashboard, .env gak dipakai
    pass

BASE_DIR = Path(__file__).resolve().parent.parent


def _csv(name, default=""):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


# ---------- keamanan dasar ----------
# DEBUG default MATI. Buat dev lokal, tambahin DJANGO_DEBUG=1 di file .env kamu.
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-only-ganti-di-production"
    else:
        raise RuntimeError("DJANGO_SECRET_KEY wajib diisi kalau DEBUG mati (isi di dashboard Vercel).")

ALLOWED_HOSTS = _csv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
# contoh: https://nama-project.vercel.app
CSRF_TRUSTED_ORIGINS = _csv("DJANGO_CSRF_TRUSTED_ORIGINS")

# ---------- apps ----------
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
    "accounts.middleware.ProfileRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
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
                "accounts.context_processors.profile_status",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------- database ----------
# Production: isi DATABASE_URL (connection string Neon).
# Lokal: DATABASE_URL di .env, atau DJANGO_DEBUG=1 buat pakai SQLite.
_db_url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")

if _db_url:
    DATABASES = {
        "default": dj_database_url.parse(
            _db_url,
            conn_max_age=0,  # serverless: jangan tahan koneksi
            ssl_require=True,
        )
    }
elif DEBUG:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    raise RuntimeError("DATABASE_URL belum diisi di environment (dashboard Vercel).")

# ---------- auth ----------
# PENTING: custom user harus di-set SEBELUM migrate pertama kali
AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",  # buat /admin
]

SSO_SERVER_URL = "https://sso.ui.ac.id/cas2/"

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:landing"  # landing yang nentuin: profil kosong -> isi profil, else -> home
LOGOUT_REDIRECT_URL = "core:landing"

# ---------- i18n ----------
LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

# ---------- static & media ----------
# Di Vercel: collectstatic jalan otomatis pas build, file disajikan dari CDN.
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# Foto upload (MEDIA): lokal pakai disk biasa, di Vercel pakai Cloudinary
# (aktif otomatis kalau CLOUDINARY_URL diisi di dashboard Vercel).
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
if os.getenv("CLOUDINARY_URL"):
    INSTALLED_APPS += ["cloudinary_storage", "cloudinary"]
    STORAGES["default"] = {"BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage"}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------- keamanan production ----------
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # Vercel ada di depan app
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 3600
print("DEBUG-STORAGE:", bool(os.getenv("CLOUDINARY_URL")), STORAGES["default"]["BACKEND"])