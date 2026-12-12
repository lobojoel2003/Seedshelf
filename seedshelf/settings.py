"""Django settings for Seedshelf.

Every deploy-specific value comes from the environment (or a ``.env`` file in
the project root during development), so the same code and container image run
on a volunteer's laptop, a branch library's mini-PC or a hosted server.
See ``.env.example`` for the full list.
"""

from __future__ import annotations

import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

PACKAGE_DIR = Path(__file__).resolve().parent
BASE_DIR = PACKAGE_DIR.parent


def _load_dotenv(path: Path) -> None:
    """Load ``KEY=value`` lines from ``path`` without overriding the real environment."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


_load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name, "").strip()
    return int(value) if value else default


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# --- Core -------------------------------------------------------------------

DEBUG = env_bool("SEEDSHELF_DEBUG", False)

SECRET_KEY = os.environ.get("SEEDSHELF_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "django-insecure-seedshelf-development-key-do-not-use-in-production"  # noqa: S105
    else:
        raise ImproperlyConfigured(
            "SEEDSHELF_SECRET_KEY is not set. Generate one with "
            "`python -c 'import secrets; print(secrets.token_urlsafe(50))'` "
            "or set SEEDSHELF_DEBUG=1 for local development."
        )

ALLOWED_HOSTS = env_list("SEEDSHELF_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]")
CSRF_TRUSTED_ORIGINS = env_list("SEEDSHELF_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "seedshelf.core",
    "seedshelf.catalog",
    "seedshelf.circulation",
    "seedshelf.germination",
    "seedshelf.labels",
    "seedshelf.reports",
    "seedshelf.integrations",
]

MIDDLEWARE = [
    "seedshelf.middleware.HealthCheckMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "seedshelf.middleware.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "seedshelf.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [PACKAGE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "seedshelf.context_processors.seedshelf",
            ],
        },
    },
]

WSGI_APPLICATION = "seedshelf.wsgi.application"

# --- Database ---------------------------------------------------------------
# PostgreSQL in production (DATABASE_URL=postgres://...); SQLite is the
# zero-configuration default for trying Seedshelf out.

DATABASES = {
    "default": dj_database_url.parse(
        os.environ.get("DATABASE_URL", "").strip() or f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=env_int("SEEDSHELF_DB_CONN_MAX_AGE", 60),
        conn_health_checks=True,
    )
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Auth -------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "core:dashboard"
LOGOUT_REDIRECT_URL = "core:home"

# --- Internationalisation ---------------------------------------------------

LANGUAGE_CODE = os.environ.get("SEEDSHELF_LANGUAGE_CODE", "en-us")
TIME_ZONE = os.environ.get("SEEDSHELF_TIME_ZONE", "UTC")
USE_I18N = True
USE_TZ = True

# --- Static files -----------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = Path(os.environ.get("SEEDSHELF_STATIC_ROOT", BASE_DIR / "staticfiles"))
STATICFILES_DIRS = [PACKAGE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

# --- Security ---------------------------------------------------------------

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = env_bool("SEEDSHELF_SECURE_COOKIES", not DEBUG)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SECURE_SSL_REDIRECT = env_bool("SEEDSHELF_SSL_REDIRECT", False)
SECURE_HSTS_SECONDS = env_int("SEEDSHELF_HSTS_SECONDS", 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("SEEDSHELF_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("SEEDSHELF_HSTS_PRELOAD", False)
if env_bool("SEEDSHELF_BEHIND_PROXY", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = True

# --- Logging ----------------------------------------------------------------

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": os.environ.get("SEEDSHELF_LOG_LEVEL", "INFO")},
    "loggers": {"django": {"handlers": ["console"], "level": "WARNING", "propagate": False}},
}

# --- Seedshelf --------------------------------------------------------------

# Base URL printed inside label QR codes, e.g. https://seeds.example-library.org
# Leave blank to use the address the label was printed from.
SEEDSHELF_PUBLIC_URL = os.environ.get("SEEDSHELF_PUBLIC_URL", "").rstrip("/")

# Kiosk pages only work on devices a signed-in volunteer has enrolled.
SEEDSHELF_KIOSK_REQUIRE_ENROLLMENT = env_bool("SEEDSHELF_KIOSK_REQUIRE_ENROLLMENT", True)

# Public demo mode: shows a banner with the demo login on every page and lets
# `seedshelf_demo --create-login` add a (non-admin) demo account in production.
SEEDSHELF_PUBLIC_DEMO = env_bool("SEEDSHELF_PUBLIC_DEMO", False)

# Optional TrueType font for labels (needed for scripts outside Latin-1).
SEEDSHELF_LABEL_FONT = os.environ.get("SEEDSHELF_LABEL_FONT", "")
SEEDSHELF_LABEL_FONT_BOLD = os.environ.get("SEEDSHELF_LABEL_FONT_BOLD", "")

# Optional Koha ILS integration (patron card validation + MARCXML export).
KOHA = {
    "API_URL": os.environ.get("KOHA_API_URL", "").rstrip("/"),
    "CLIENT_ID": os.environ.get("KOHA_CLIENT_ID", ""),
    "CLIENT_SECRET": os.environ.get("KOHA_CLIENT_SECRET", ""),
    "USERNAME": os.environ.get("KOHA_USERNAME", ""),
    "PASSWORD": os.environ.get("KOHA_PASSWORD", ""),
    "TIMEOUT": float(os.environ.get("KOHA_TIMEOUT", "5")),
    # If Koha cannot be reached, let the borrower check out anyway.
    "FAIL_OPEN": env_bool("KOHA_FAIL_OPEN", True),
    "ITEM_TYPE": os.environ.get("KOHA_ITEM_TYPE", "SEED"),
}
