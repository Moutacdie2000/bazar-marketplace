"""Tests de la messagerie via l'API REST (création, message, permissions)."""

import pytest
from django.urls import reverse

from chat.models import Conversation, Message

from .factories import ClientFactory

pytestmark = pytest.mark.django_db


def test_creation_conversation(auth_client, client_user, provider):
    """Un utilisateur démarre une conversation avec un autre utilisateur."""
    client = auth_client(client_user)
    response = client.post(
        reverse("conversation-list"),
        {"recipient": provider.id},
        format="json",
    )
    assert response.status_code == 201, response.data
    conv = Conversation.objects.get(pk=response.data["id"])
    assert conv.has_participant(client_user)
    assert conv.has_participant(provider)


def test_conversation_reutilisee(auth_client, client_user, provider):
    """Recréer une conversation avec le même interlocuteur la réutilise."""
    client = auth_client(client_user)
    url = reverse("conversation-list")
    first = client.post(url, {"recipient": provider.id}, format="json")
    second = client.post(url, {"recipient": provider.id}, format="json")
    assert first.data["id"] == second.data["id"]
    assert Conversation.objects.count() == 1


def test_envoi_message_rest(auth_client, client_user, provider):
    """Poster un message via REST le persiste et notifie l'autre participant."""
    client = auth_client(client_user)
    conv_response = client.post(
        reverse("conversation-list"),
        {"recipient": provider.id},
        format="json",
    )
    conv_id = conv_response.data["id"]
    response = client.post(
        reverse("conversation-messages", args=[conv_id]),
        {"content": "Bonjour, êtes-vous disponible ?"},
        format="json",
    )
    assert response.status_code == 201
    assert Message.objects.filter(conversation_id=conv_id).count() == 1
    # L'autre participant a reçu une notification.
    from notifications.models import Notification

    assert Notification.objects.filter(recipient=provider).exists()


def test_non_participant_ne_voit_pas_la_conversation(
    auth_client, client_user, provider
):
    """Un tiers ne peut pas accéder à une conversation dont il est absent."""
    owner = auth_client(client_user)
    conv = owner.post(
        reverse("conversation-list"),
        {"recipient": provider.id},
        format="json",
    ).data
    stranger = ClientFactory()
    client = auth_client(stranger)
    response = client.get(
        reverse("conversation-messages", args=[conv["id"]])
    )
    assert response.status_code == 404
