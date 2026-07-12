"""Django settings for Push Relay — Phase 0 walking skeleton.

12-factor: everything environment-driven. No secrets in source. Phase 0 has no
database use (subscriptions + Postgres arrive in Phase 1), so this stays minimal.
"""

import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env for local dev only (Railway injects env vars directly, so no .env there).
_env_file = BASE_DIR / ".env"
if _env_file.exists():
    for _line in _env_file.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            os.environ.setdefault(_k.strip(), _v.strip())


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(int(default))).strip().lower() in ("1", "true", "yes", "on")


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-insecure-change-me")
DEBUG = env_bool("DEBUG", default=True)

# Host/CSRF config comes from PLAIN stored env vars (set on Railway), never from
# Railway's computed reference vars. This project sits behind the railway-hibernate
# gateway, whose API-triggered wake redeploy does NOT re-inject RAILWAY_PUBLIC_DOMAIN
# — so relying on it would make the app fail its healthcheck the first time it's woken.
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

# Railway's platform healthcheck always uses this Host; always allow it so the app
# stays healthy across every deploy, including hibernate wake redeploys.
if "healthcheck.railway.app" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("healthcheck.railway.app")

# Convenience for a normal (non-woken) deploy only — do NOT depend on it (see above).
_railway_domain = os.environ.get("RAILWAY_PUBLIC_DOMAIN")
if _railway_domain and _railway_domain not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(_railway_domain)
    CSRF_TRUSTED_ORIGINS.append(f"https://{_railway_domain}")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "procrastinate.contrib.django",
    "core",
]

# The DRF API stays unauthenticated + CSRF-exempt (single-user; @api_view is csrf_exempt and we
# register no SessionAuthentication). The Django admin uses its own session auth + CSRF, which is
# why the session/auth/csrf/message middleware below is present. Authenticated send API → Phase 4.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_THROTTLE_RATES": {"keygen": "10/hour"},
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

# OpenAPI schema (drf-spectacular). The interactive reference is our own page at /docs; this
# just powers the machine-readable schema served at /api/v1/schema/.
SPECTACULAR_SETTINGS = {
    "TITLE": "Push Relay API",
    "DESCRIPTION": (
        "Send Web Push notifications. Generate a demo key at /keys, authorize at /docs, and run "
        "any endpoint against the browser you subscribed."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    # Per-app CORS for the browser-direct register path (Phase 10b) — high up so it can answer
    # preflight before CSRF/Common.
    "core.middleware.AppCorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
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
            ]
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Postgres in prod/CI via DATABASE_URL; falls back to local SQLite when unset.
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Compressed (not manifest) so {% static %} resolves without collectstatic in dev/tests.
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Security — Push Relay always runs behind a TLS-terminating proxy (Railway's edge,
# and the hibernate gateway) that sets X-Forwarded-Proto. We trust that header for
# request.is_secure() but do NOT force an app-level HTTPS redirect: the edge already
# serves HTTPS (Web Push's secure-context requirement is met there), and an app-level
# redirect risks bouncing the platform healthcheck on the gateway's wake redeploy.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if not DEBUG:
    SECURE_HSTS_SECONDS = 3600
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# --- Web Push / VAPID ---
# PUBLIC key is sent to the browser (applicationServerKey). PRIVATE key + claims stay
# server-side only. Private key format: base64url(DER PKCS8), loadable by py_vapid.
VAPID_PUBLIC_KEY = os.environ.get("VAPID_PUBLIC_KEY", "")
VAPID_PRIVATE_KEY = os.environ.get("VAPID_PRIVATE_KEY", "")
VAPID_CLAIMS_SUB = os.environ.get("VAPID_CLAIMS_SUB", "mailto:admin@example.com")

# --- Send API auth (Phase 4) ---
# Static bearer key other apps present to POST /api/v1/send. Server-side only.
# Empty → the send API rejects everything (fail closed).
PUSH_RELAY_SEND_KEY = os.environ.get("PUSH_RELAY_SEND_KEY", "")
