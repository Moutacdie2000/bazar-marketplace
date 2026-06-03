"""
Consumer Channels de la messagerie temps réel.

URL : ws/chat/<conversation_id>/?token=<JWT>

À la connexion, on vérifie que l'utilisateur (authentifié via le middleware
JWT) est bien participant de la conversation, puis on le fait rejoindre le
groupe de la conversation. Chaque message reçu est :
  1. persisté en base ;
  2. diffusé en temps réel à tous les participants connectés ;
  3. notifié à l'autre participant (notification push hors-ligne).
"""

from asgiref.sync import sync_to_async
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import Conversation, Message


class ChatConsumer(AsyncJsonWebsocketConsumer):
    """Messagerie instantanée d'une conversation."""

    async def connect(self):
        self.user = self.scope.get("user")
        self.conversation_id = self.scope["url_route"]["kwargs"][
            "conversation_id"
        ]
        self.group_name = f"chat.conversation.{self.conversation_id}"

        # Authentification obligatoire.
        if self.user is None or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        # L'utilisateur doit appartenir à la conversation.
        if not await self._is_participant():
            await self.close(code=4003)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        group = getattr(self, "group_name", None)
        if group:
            await self.channel_layer.group_discard(group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        """Reçoit un message du client, le persiste et le diffuse."""
        text = (content or {}).get("message", "").strip()
        if not text:
            await self.send_json({"error": "Message vide."})
            return

        message = await self._save_message(text)

        # Diffusion en temps réel à tous les participants connectés.
        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "chat.message",  # -> méthode chat_message
                "data": {
                    "id": message.id,
                    "conversation": int(self.conversation_id),
                    "sender": self.user.id,
                    "sender_email": self.user.email,
                    "content": message.content,
                    "created_at": message.created_at.isoformat(),
                },
            },
        )

        # Notification de l'autre participant (push hors-ligne).
        await self._notify_recipient(message)

    async def chat_message(self, event):
        """Transmet un message diffusé sur le groupe au client WebSocket."""
        await self.send_json(event["data"])

    # ----- Accès base de données (encapsulés en async) -----

    @database_sync_to_async
    def _is_participant(self) -> bool:
        return Conversation.objects.filter(
            pk=self.conversation_id, participants=self.user
        ).exists()

    @database_sync_to_async
    def _save_message(self, text: str) -> Message:
        conversation = Conversation.objects.get(pk=self.conversation_id)
        message = Message.objects.create(
            conversation=conversation, sender=self.user, content=text
        )
        # Touche la conversation pour remonter dans la liste (updated_at).
        conversation.save(update_fields=["updated_at"])
        return message

    async def _notify_recipient(self, message: Message) -> None:
        """Notifie l'autre participant via le service de notifications."""
        recipient = await self._other_participant()
        if recipient is None:
            return
        # `notify` n'est pas async : on l'exécute dans un thread.
        from notifications.services import notify

        await sync_to_async(notify)(
            user=recipient,
            verb="chat.message",
            title=f"Nouveau message de {self.user.email}",
            body=message.content[:140],
        )

    @database_sync_to_async
    def _other_participant(self):
        return (
            Conversation.objects.get(pk=self.conversation_id)
            .participants.exclude(pk=self.user.pk)
            .first()
        )
