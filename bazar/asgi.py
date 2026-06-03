"""
Point d'entrée ASGI du projet « Bazar ».

Route les requêtes selon leur protocole :
  - HTTP    -> application Django classique ;
  - WebSocket -> pile Channels (auth JWT + routage des consumers).

C'est ce fichier que sert Daphne (serveur ASGI) en production/Docker.
"""

from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.core.asgi import get_asgi_application

import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bazar.settings")

# L'application HTTP Django doit être initialisée tôt afin que le registre
# des apps soit prêt avant d'importer les consumers/middlewares.
django_asgi_app = get_asgi_application()

# Imports différés : ils dépendent des modèles, donc après get_asgi_application.
from chat.middleware import JWTAuthMiddlewareStack  # noqa: E402
from chat.routing import websocket_urlpatterns as chat_ws  # noqa: E402
from notifications.routing import (  # noqa: E402
    websocket_urlpatterns as notif_ws,
)

websocket_urlpatterns = chat_ws + notif_ws

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": AllowedHostsOriginValidator(
            JWTAuthMiddlewareStack(URLRouter(websocket_urlpatterns))
        ),
    }
)
