"""Routage WebSocket de l'app `chat`."""

from django.urls import path

from .consumers import ChatConsumer

websocket_urlpatterns = [
    path(
        "ws/chat/<int:conversation_id>/",
        ChatConsumer.as_asgi(),
    ),
]
