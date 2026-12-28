from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY", default="insecure-dev-key-do-not-use-in-production")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# Change this in production (set the ADMIN_URL env var) to cut down on
# automated bots hammering the well-known /admin/ path. This is defense in
# depth, not a substitute for a strong password and the login throttle below.
ADMIN_URL = env("ADMIN_URL", default="admin")

# The one public host name; requests for any other allowed host (the onrender.com address,
# www) are permanently redirected there. Leave empty to serve every allowed host as is.
CANONICAL_HOST = env("CANONICAL_HOST", default="")

# Believe Cloudflare's CF-Connecting-IP header when working out a visitor's address for
# the login and form limits. Only safe where every request passes through Cloudflare, as
# on Render (which sets RENDER=true itself). Anywhere else a visitor could forge it.
TRUST_CLOUDFLARE_HEADERS = env.bool(
    "TRUST_CLOUDFLARE_HEADERS", default=env.bool("RENDER", default=False)
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.CanonicalHostMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "core.middleware.AdminLoginThrottleMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.company_info",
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

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Caching, used for the admin login throttle and contact-form rate limit ---
# LocMemCache is correct for the current single-worker, single-instance
# deployment. If this is ever scaled to multiple workers/instances, switch
# to a shared backend (e.g. Redis) or these protections become per-process.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "nabec-site-cache",
    }
}

# --- Cookie / session hardening ---
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8  # 8 hours — this app only has admin sessions
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"

# --- Email / contact form ---
EMAIL_BACKEND = env(
    "EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
# Without a timeout, an unreachable mail server would hang the customer's order or enquiry.
EMAIL_TIMEOUT = env.int("EMAIL_TIMEOUT", default=10)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="Nabec Networks Connection <info@nabec.co.ke>")
CONTACT_NOTIFY_EMAIL = env("CONTACT_NOTIFY_EMAIL", default="")

# --- Nabec Networks Connection company info, used by templates via a context processor ---
COMPANY_NAME = "Nabec Networks Connection"
COMPANY_LOCATION = "Nairobi, Kenya"
COMPANY_TAGLINE = "Websites, business email and backups, set up for you"
COMPANY_EMAIL = env("CONTACT_NOTIFY_EMAIL", default="info@nabec.co.ke")
COMPANY_PHONES = ["+254 702 857 036", "+81 70-5659-9911"]
# WhatsApp number in international format without "+" (used for wa.me chat links).
COMPANY_WHATSAPP = env("COMPANY_WHATSAPP", default="254702857036")
# Lipa na M-Pesa Buy Goods Till number shown on order pages.
MPESA_TILL = env("MPESA_TILL", default="1790136")

LOGIN_URL = "admin:login"
