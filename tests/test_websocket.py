"""
Test d'intégration WebSocket (Channels).

Vérifie le bout-en-bout temps réel : un participant se connecte au consumer
de chat avec un JWT valide (query string), envoie un message, le reçoit en
retour diffusé par le groupe, et le message est bien persisté en base.

Utilise la couche de canaux en mémoire (réglages de test) et asyncio.
"""

import pytest
from channels.db import database_sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from rest_framework_simplejwt.tokens import AccessToken

from chat.middleware import JWTAuthMiddlewareStack
from chat.models import Conversation, Message
from chat.routing import websocket_urlpatterns

from .factories import ClientFactory, ProviderFactory

# Application WebSocket de test : pile JWT + routage des consumers, sans le
# validateur d'origine (non pertinent ici ; on teste le consumer lui-même).
application = JWTAuthMiddlewareStack(URLRouter(websocket_urlpatterns))


@database_sync_to_async
def _setup_conversation():
    buyer = ClientFactory()
    provider = ProviderFactory()
    conversation = Conversation.objects.create()
    conversation.participants.add(buyer, provider)
    token = str(AccessToken.for_user(buyer))
    return conversation.id, token, buyer.id


@database_sync_to_async
def _message_count(conversation_id: int) -> int:
    return Message.objects.filter(conversation_id=conversation_id).count()


@pytest.mark.django_db(transaction=True)
@pytest.mark.asyncio
async def test_chat_websocket_diffuse_et_persiste():
    conversation_id, token, _buyer_id = await _setup_conversation()

    communicator = WebsocketCommunicator(
        application, f"/ws/chat/{conversation_id}/?token={token}"
    )
    connected, _ = await communicator.connect()
    assert connected is True

    await communicator.send_json_to({"message": "Bonjour en temps réel"})
    received = await communicator.receive_json_from(timeout=5)

    assert received["content"] == "Bonjour en temps réel"
    assert received["conversation"] == conversation_id

    await communicator.disconnect()

    # Le message a été persisté.
    assert await _message_count(conversation_id) == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.asyncio
async def test_chat_websocket_refuse_sans_jeton():
    """Sans jeton JWT, la connexion WebSocket est refusée."""
    conversation_id, _token, _buyer_id = await _setup_conversation()
    communicator = WebsocketCommunicator(
        application, f"/ws/chat/{conversation_id}/"
    )
    connected, _ = await communicator.connect()
    assert connected is False
