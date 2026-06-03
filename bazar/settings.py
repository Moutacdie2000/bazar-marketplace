"""
Configuration Django du projet « Bazar ».

Approche 12-factor : tous les réglages sensibles ou dépendants de
l'environnement sont lus via des variables d'environnement, avec des
valeurs par défaut raisonnables pour que `docker compose up` fonctionne
sans configuration manuelle.
"""

from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

import os

# Racine du projet (dossier contenant manage.py).
BASE_DIR = Path(__file__).resolve().parent.parent

# Charge un éventuel fichier .env présent à la racine (sans écraser
# les variables déjà définies dans l'environnement, ex. via Docker).
load_dotenv(BASE_DIR / ".env")


# ---------------------------------------------------------------------------
# Petits utilitaires de lecture d'environnement
# ---------------------------------------------------------------------------
def env(key: str, default: str = "") -> str:
    """Lit une variable d'environnement sous forme de chaîne."""
    return os.environ.get(key, default)


def env_bool(key: str, default: bool = False) -> bool:
    """Lit un booléen (« 1 », « true », « yes »… valent True)."""
    return os.environ.get(key, str(default)).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def env_list(key: str, default: str = "") -> list[str]:
    """Lit une liste séparée par des virgules."""
    raw = os.environ.get(key, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Sécurité de base
# ---------------------------------------------------------------------------
SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,0.0.0.0,web"
)
# En dev, on fait confiance aux origines locales courantes pour les requêtes
# non-GET (utile pour l'admin et Swagger derrière Docker).
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "http://localhost:8000,http://127.0.0.1:8000",
)


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    # Daphne doit précéder django.contrib.staticfiles pour fournir
    # la commande runserver ASGI.
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    # Tierces
    "rest_framework",
    "rest_framework_simplejwt",
    "django_filters",
    "drf_spectacular",
    "channels",
    # Applications du projet
    "accounts",
    "catalog",
    "orders",
    "reviews",
    "chat",
    "notifications",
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

ROOT_URLCONF = "bazar.urls"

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
            ],
        },
    },
]

# Django sert à la fois en WSGI (compat) et en ASGI (Channels/WebSockets).
WSGI_APPLICATION = "bazar.wsgi.application"
ASGI_APPLICATION = "bazar.asgi.application"


# ---------------------------------------------------------------------------
# Base de données — PostgreSQL via variables d'environnement
# ---------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "bazar"),
        "USER": env("POSTGRES_USER", "bazar"),
        "PASSWORD": env("POSTGRES_PASSWORD", "bazar"),
        "HOST": env("POSTGRES_HOST", "db"),
        "PORT": env("POSTGRES_PORT", "5432"),
    }
}


# ---------------------------------------------------------------------------
# Authentification
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation."
        "UserAttributeSimilarityValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation."
        "MinimumLengthValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation."
        "CommonPasswordValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation."
        "NumericPasswordValidator"
    },
]


# ---------------------------------------------------------------------------
# Internationalisation
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Europe/Paris"
USE_I18N = True
USE_TZ = True


# ---------------------------------------------------------------------------
# Fichiers statiques et médias
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ---------------------------------------------------------------------------
# Cache — Redis
# ---------------------------------------------------------------------------
REDIS_URL = env("REDIS_URL", "redis://redis:6379/0")

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_PREFIX": "bazar",
    }
}


# ---------------------------------------------------------------------------
# Channels — couche de canaux Redis (WebSockets temps réel)
# ---------------------------------------------------------------------------
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [REDIS_URL]},
    }
}


# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ),
    "DEFAULT_PAGINATION_CLASS": (
        "rest_framework.pagination.PageNumberPagination"
    ),
    "PAGE_SIZE": 12,
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Limitation de débit (rate-limiting / throttling).
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",
        "user": "240/min",
        # Portées spécifiques (voir les vues concernées).
        "service_write": "30/min",
        "order_create": "20/min",
        "message_send": "60/min",
    },
}

# Configuration JWT (SimpleJWT).
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=60),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "AUTH_HEADER_TYPES": ("Bearer",),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": False,
}

# Documentation OpenAPI (drf-spectacular).
SPECTACULAR_SETTINGS = {
    "TITLE": "Bazar API",
    "DESCRIPTION": (
        "API de la marketplace de services « Bazar » : catalogue de "
        "prestations, commandes avec paiement (Stripe Connect ou mode "
        "démo), avis, messagerie temps réel et notifications."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True},
}


# ---------------------------------------------------------------------------
# Celery — file de tâches asynchrones (broker/result via Redis)
# ---------------------------------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", "redis://redis:6379/1")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", "redis://redis:6379/2")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
# Mis à True dans la configuration de test : les tâches s'exécutent
# alors de façon synchrone (« eager »), sans worker.
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_TASK_EAGER_PROPAGATES = True


# ---------------------------------------------------------------------------
# Stripe — clés optionnelles. Si absentes => MODE DÉMO (paiement simulé).
# ---------------------------------------------------------------------------
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", "")
STRIPE_PUBLISHABLE_KEY = env("STRIPE_PUBLISHABLE_KEY", "")
STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET", "")
# Drapeau pratique réutilisé partout : True si aucune clé secrète n'est fournie.
STRIPE_DEMO_MODE = not bool(STRIPE_SECRET_KEY)


# ---------------------------------------------------------------------------
# E-mail — backend console par défaut (les e-mails s'affichent dans les logs)
# ---------------------------------------------------------------------------
EMAIL_BACKEND = env(
    "DJANGO_EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend",
)
DEFAULT_FROM_EMAIL = env("DJANGO_DEFAULT_FROM_EMAIL", "no-reply@bazar.local")


# ---------------------------------------------------------------------------
# Données de démonstration
# ---------------------------------------------------------------------------
SEED_DEMO_PASSWORD = env("SEED_DEMO_PASSWORD", "bazar-demo-2026")


# ---------------------------------------------------------------------------
# Journalisation — sortie console lisible (utile dans Docker)
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "[{levelname}] {name}: {message}", "style": "{"}
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"}
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "bazar": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django.request": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}
