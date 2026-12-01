"""Configurações do Shopping das Impressoras.

Tudo que é sensível vem de variáveis de ambiente (ver .env.example).
Sem DATABASE_URL/POSTGRES_* o projeto usa SQLite, para desenvolvimento rápido.
"""
import importlib.util
import os
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    return env(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = [h for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",") if h]
CSRF_TRUSTED_ORIGINS = [o for o in env("DJANGO_CSRF_TRUSTED_ORIGINS").split(",") if o]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "rest_framework",
    "apps.core",
    "apps.catalog",
    "apps.inventory",
    "apps.sales",
    "apps.orders",
    "apps.integrations",
    "apps.dashboard",
    "apps.agents",
    "apps.storefront",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    *(["whitenoise.middleware.WhiteNoiseMiddleware"] if importlib.util.find_spec("whitenoise") else []),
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
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.storefront.context_processors.store",
            ]
        },
    }
]

if env("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB"),
            "USER": env("POSTGRES_USER", "postgres"),
            "PASSWORD": env("POSTGRES_PASSWORD"),
            "HOST": env("POSTGRES_HOST", "localhost"),
            "PORT": env("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True
FORMS_URLFIELD_ASSUME_HTTPS = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

LOGIN_URL = "panel:login"
LOGIN_REDIRECT_URL = "panel:dashboard"
LOGOUT_REDIRECT_URL = "store:home"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "apps.integrations.api.auth.ConnectorTokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_RATES": {"connector": "120/min", "anon": "60/min"},
}

# --- Integração SisPrinter (seção 11 do planejamento) ---
SISPRINTER = {
    "ADAPTER": env("SISPRINTER_ADAPTER", "mock"),  # mock | api | firebird | csv
    "API_BASE_URL": env("SISPRINTER_API_BASE_URL"),
    "API_TOKEN": env("SISPRINTER_API_TOKEN"),
    "FIREBIRD_DSN": env("SISPRINTER_FIREBIRD_DSN"),
    "FIREBIRD_USER": env("SISPRINTER_FIREBIRD_USER"),
    "FIREBIRD_PASSWORD": env("SISPRINTER_FIREBIRD_PASSWORD"),
    "CSV_DIR": env("SISPRINTER_CSV_DIR", str(BASE_DIR / "fixtures" / "csv")),
    "CONNECTOR_TOKEN": env("SISPRINTER_CONNECTOR_TOKEN"),
    "WRITE_ENABLED": env_bool("SISPRINTER_WRITE_ENABLED", False),
    "STOCK_MAX_AGE_SECONDS": int(env("SISPRINTER_STOCK_MAX_AGE_SECONDS", "300")),
    "COMPANY_ID": env("SISPRINTER_COMPANY_ID", "1"),
    "MAX_BATCH_ITEMS": int(env("SISPRINTER_MAX_BATCH_ITEMS", "5000")),
}

STORE = {
    "NAME": "Shopping das Impressoras",
    "RESERVATION_MINUTES": int(env("STORE_RESERVATION_MINUTES", "60")),
    "SAFETY_MARGIN": int(env("STORE_SAFETY_MARGIN", "0")),
    "LOW_STOCK_THRESHOLD": Decimal(env("STORE_LOW_STOCK_THRESHOLD", "3")),
    "WHATSAPP": env("STORE_WHATSAPP", ""),
}

# Agente de IA (docs/AGENTE.md): "offline" (determinístico, sem chave) ou "claude".
AGENT = {
    "PROVIDER": env("AGENT_PROVIDER", "offline"),
    "ANTHROPIC_API_KEY": env("ANTHROPIC_API_KEY"),
    "MODEL": env("AGENT_MODEL", "claude-haiku-5-5"),
    "TIMEOUT": float(env("AGENT_TIMEOUT", "20")),
    "MAX_STEPS": int(env("AGENT_MAX_STEPS", "6")),
    "MAX_TOKENS": int(env("AGENT_MAX_TOKENS", "1024")),
    "HISTORY": int(env("AGENT_HISTORY", "6")),  # falas enviadas ao LLM
    "HISTORY_STORED": int(env("AGENT_HISTORY_STORED", "60")),  # falas guardadas para a tela
    "RETENTION_DAYS": int(env("AGENT_RETENTION_DAYS", "90")),
}

CELERY_BROKER_URL = env("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 3600
