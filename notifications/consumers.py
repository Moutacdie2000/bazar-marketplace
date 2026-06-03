"""
Consumer Channels pour les notifications temps réel.

Chaque utilisateur authentifié rejoint son groupe personnel ; les tâches
Celery y poussent les notifications, immédiatement reçues côté client via
le WebSocket `/ws/notifications/`.
"""

from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .services import user_group_name


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    """Diffuse en direct les notifications de l'utilisateur connecté."""

    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated:
            # Authentification requise (JWT via la query string).
            await self.close(code=4001)
            return
        self.group_name = user_group_name(user.id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        group = getattr(self, "group_name", None)
        if group:
            await self.channel_layer.group_discard(group, self.channel_name)

    async def notify_message(self, event):
        """Reçoit un message du groupe et le transmet au client WebSocket."""
        await self.send_json(event["data"])
