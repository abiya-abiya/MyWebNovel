"""Django settings. Everything secret or machine-specific comes from .env."""

import sys
from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

# DEBUG is off unless .env turns it on, so a missing setting is safe in production.
DEBUG = env.bool("DEBUG", default=False)
TESTING = "test" in sys.argv
SECRET_KEY = env("SECRET_KEY")
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "apps.core",
    "apps.accounts",
    "apps.novels",
    "apps.community",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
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

DATABASES = {"default": env.db("DATABASE_URL")}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Proof of rights. No address on the website opens this folder.
PRIVATE_ROOT = BASE_DIR / "private"
# Covers and profile pictures. Everybody can open this folder.
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    # Tests must not leave files on the computer.
    "default": {"BACKEND": f"django.core.files.storage.{'InMemoryStorage' if TESTING else 'FileSystemStorage'}"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Request limits are counted here. In production every Django process must share one cache (Redis).
CACHES = {"default": env.cache_url("CACHE_URL", default="locmemcache://" if DEBUG else env.NOTSET)}

# Celery: Django writes a job into Redis, and a separate program (the worker) does it.
CELERY_BROKER_URL = env("REDIS_URL", default="redis://127.0.0.1:6379/0" if DEBUG else env.NOTSET)
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_ALWAYS_EAGER = TESTING  # Tests do each job at once, without Redis.
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# When Redis is down, a visitor must not wait long for an answer.
CELERY_BROKER_TRANSPORT_OPTIONS = {"socket_connect_timeout": 2, "socket_timeout": 10}
CELERY_TASK_PUBLISH_RETRY = False

# Login tokens. In production .env must give a key; it is not the same as SECRET_KEY.
JWT_SECRET_KEY = env("JWT_SECRET_KEY", default=f"{SECRET_KEY}-jwt-for-development" if DEBUG else env.NOTSET)
ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
REFRESH_TOKEN_LIFETIME = timedelta(days=30)
# Two open tabs may refresh with the same token within this time.
REFRESH_TOKEN_REUSE_GRACE = timedelta(seconds=10)

# Links in emails.
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:3000" if DEBUG else env.NOTSET)
VERIFY_EMAIL_LIFETIME = timedelta(days=3)
CHANGE_EMAIL_LIFETIME = timedelta(days=1)
PASSWORD_RESET_TIMEOUT = 60 * 60  # seconds

# In development, emails are printed in the terminal of the Celery worker.
vars().update(env.email_url("EMAIL_URL", default="consolemail://" if DEBUG else env.NOTSET))
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="MyWebNovel <noreply@localhost>")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.JWTAuthentication"],
    # Closed by default: each public endpoint must say that it is public.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    # JSON only. Other websites cannot send us a form in a visitor's name.
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "EXCEPTION_HANDLER": "apps.core.errors.exception_handler",
    # How many of our own servers stand in front of Django. With 0, the
    # X-Forwarded-For header is ignored, so visitors cannot fake their address.
    "NUM_PROXIES": env.int("NUM_PROXIES", default=0),
    "DEFAULT_THROTTLE_RATES": {
        "register": "20/hour",
        "login": "30/minute",
        "login-email": "5/minute",
        "refresh": "60/minute",
        "send-email": "10/hour",
        "forgot-email": "3/hour",
        "email-link": "30/minute",
        "check-password": "10/minute",
        "create": "30/hour",
        "upload": "60/hour",
        "comment": "20/minute",
        "like": "60/minute",
        "report": "10/hour",
    },
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "MyWebNovel API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "ENUM_NAME_OVERRIDES": {
        "NovelStatusEnum": "apps.novels.models.Novel.Status",
        "EditionStateEnum": "apps.novels.models.Edition.State",
        "ChapterStateEnum": "apps.novels.models.Chapter.State",
        "ReportReasonEnum": "apps.community.models.Report.Reason",
        "NotificationTypeEnum": "apps.community.models.Notification.Type",
    },
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
}

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
