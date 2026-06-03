"""
Réglages spécifiques aux tests.

On hérite de la configuration principale mais on bascule sur :
  - une base SQLite en mémoire (tests rapides, sans services externes) ;
  - Celery en mode « eager » (les tâches s'exécutent de façon synchrone) ;
  - une couche de canaux en mémoire (pas besoin de Redis) ;
  - un cache local en mémoire ;
  - un hasher de mot de passe rapide.

Conséquence importante : SQLite ne gère pas la recherche plein-texte
PostgreSQL (SearchVector). Les vues du catalogue détectent le moteur et
basculent automatiquement sur un repli `icontains`. Les tests dédiés à la
recherche vérifient donc ce repli ; le comportement plein-texte PostgreSQL
est, lui, validé en conditions réelles (docker compose / CI avec Postgres).
"""

from .settings import *  # noqa: F401,F403

# Base SQLite en mémoire.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# Celery synchrone (eager) : pas de broker requis pour les tests.
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# Channels en mémoire (pas de Redis pour les tests).
CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
}

# Cache local en mémoire.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# E-mails capturés en mémoire (accessibles via django.core.mail.outbox).
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Hasher rapide pour accélérer la création d'utilisateurs en test.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# On désactive la limitation de débit par défaut afin que la majorité des
# tests ne soient pas bridés ; le test dédié au throttling la réactive
# localement via override_settings.
REST_FRAMEWORK = {**REST_FRAMEWORK}  # noqa: F405
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = []
