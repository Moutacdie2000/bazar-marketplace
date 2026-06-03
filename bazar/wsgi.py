"""Point d'entrée WSGI (compatibilité ; le service web utilise l'ASGI)."""

from django.core.wsgi import get_wsgi_application

import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bazar.settings")

application = get_wsgi_application()
