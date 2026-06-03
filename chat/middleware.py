"""
Middleware d'authentification JWT pour Channels (WebSockets).

Les WebSockets ne portent pas les en-têtes HTTP d'Authorization de façon
fiable ; le client transmet donc son jeton d'accès dans la query string :

    ws://host/ws/chat/<id>/?token=<JWT_ACCESS_TOKEN>

Ce middleware décode le jeton (SimpleJWT), résout l'utilisateur et le place
dans `scope["user"]`. En cas d'absence ou d'invalidité du jeton,
`scope["user"]` reste un `AnonymousUser` (le consumer refusera alors la
connexion).
"""

from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import close_old_connections
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

User = get_user_model()


@database_sync_to_async
def get_user_from_token(token: str):
    """Résout l'utilisateur à partir d'un jeton d'accès JWT valide."""
    try:
        access = AccessToken(token)
        user_id = access["user_id"]
        return User.objects.get(id=user_id, is_active=True)
    except (TokenError, KeyError, User.DoesNotExist):
        return AnonymousUser()


class JWTAuthMiddleware:
    """
    Middleware ASGI authentifiant une connexion WebSocket via un JWT placé
    dans la query string (`?token=<access>`). Suit le motif recommandé par
    Channels : un callable qui reçoit l'application interne et renvoie une
    application enveloppée modifiant le `scope`.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        # Ferme les connexions DB obsolètes (bonne pratique côté ASGI).
        close_old_connections()

        query = parse_qs(scope.get("query_string", b"").decode())
        token_list = query.get("token", [])
        if token_list:
            scope["user"] = await get_user_from_token(token_list[0])
        else:
            scope["user"] = AnonymousUser()

        return await self.app(scope, receive, send)


def JWTAuthMiddlewareStack(inner):
    """
    Pile de middlewares WebSocket de Bazar.

    L'authentification se fait exclusivement par **jeton JWT** transmis dans
    la query string ; on n'enveloppe donc pas `AuthMiddlewareStack` (qui
    s'appuie sur les cookies de session) afin d'éviter qu'il n'écrase
    l'utilisateur résolu depuis le jeton.
    """
    return JWTAuthMiddleware(inner)
