"""
Vues DRF de l'app `chat`.

La messagerie est utilisable en temps réel (WebSocket) ET en REST. L'API
REST permet de lister les conversations, d'en créer/récupérer une, de lire
l'historique et de poster un message. Un message posté en REST est aussi
diffusé sur le groupe Channels, afin que les clients WebSocket connectés le
reçoivent immédiatement.
"""

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Conversation, Message
from .serializers import (
    ConversationCreateSerializer,
    ConversationSerializer,
    MessageSerializer,
)


class ConversationViewSet(viewsets.ModelViewSet):
    """Conversations de l'utilisateur courant."""

    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]

    def get_throttles(self):
        # Limite dédiée à l'envoi de messages (POST sur l'action `messages`).
        if self.action == "messages" and self.request.method == "POST":
            self.throttle_scope = "message_send"
        return super().get_throttles()

    def get_queryset(self):
        return (
            Conversation.objects.filter(participants=self.request.user)
            .prefetch_related("participants", "messages")
            .distinct()
        )

    def get_serializer_class(self):
        if self.action == "create":
            return ConversationCreateSerializer
        return ConversationSerializer

    def create(self, request, *args, **kwargs):
        """Crée (ou récupère si elle existe déjà) une conversation à deux."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        recipient_id = serializer.validated_data["recipient"]
        service_id = serializer.validated_data.get("service")

        # Recherche une conversation existante regroupant ces deux participants
        # (et le même service, le cas échéant). Les conversations sont à deux,
        # donc « contient les deux interlocuteurs » suffit à l'identifier.
        # NB : on évite annotate(Count(...)) après deux .filter() sur la même
        # relation M2M, qui fausse le comptage (jointures filtrées).
        conversation = (
            Conversation.objects.filter(participants=request.user)
            .filter(participants__id=recipient_id)
            .filter(service_id=service_id)
            .distinct()
            .first()
        )

        if conversation is None:
            conversation = Conversation.objects.create(service_id=service_id)
            conversation.participants.add(request.user, recipient_id)

        return Response(
            ConversationSerializer(conversation).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get", "post"])
    def messages(self, request, pk=None):
        """Liste l'historique (GET) ou poste un message (POST)."""
        conversation = self.get_object()

        if request.method == "GET":
            qs = conversation.messages.select_related("sender").all()
            page = self.paginate_queryset(qs)
            serializer = MessageSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        # POST : création d'un message + diffusion temps réel.
        # (La limitation de débit est gérée en amont par get_throttles.)
        content = (request.data.get("content") or "").strip()
        if not content:
            return Response(
                {"detail": "Le contenu du message est obligatoire."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        message = Message.objects.create(
            conversation=conversation, sender=request.user, content=content
        )
        conversation.save(update_fields=["updated_at"])
        self._broadcast(conversation, message)
        self._notify_other(conversation, message)
        return Response(
            MessageSerializer(message).data, status=status.HTTP_201_CREATED
        )

    @staticmethod
    def _broadcast(conversation: Conversation, message: Message) -> None:
        """Diffuse le message REST aux clients WebSocket connectés."""
        channel_layer = get_channel_layer()
        if channel_layer is None:
            return
        async_to_sync(channel_layer.group_send)(
            f"chat.conversation.{conversation.id}",
            {
                "type": "chat.message",
                "data": {
                    "id": message.id,
                    "conversation": conversation.id,
                    "sender": message.sender_id,
                    "sender_email": message.sender.email,
                    "content": message.content,
                    "created_at": message.created_at.isoformat(),
                },
            },
        )

    @staticmethod
    def _notify_other(conversation: Conversation, message: Message) -> None:
        """Notifie l'autre participant de la conversation."""
        from notifications.services import notify

        other = conversation.participants.exclude(
            pk=message.sender_id
        ).first()
        if other is not None:
            notify(
                user=other,
                verb="chat.message",
                title=f"Nouveau message de {message.sender.email}",
                body=message.content[:140],
            )
