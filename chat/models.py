"""
Modèles de l'app `chat`.

Une conversation relie deux utilisateurs (client et prestataire), le plus
souvent à propos d'un service. Les messages sont persistés et diffusés en
temps réel via Channels.
"""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Conversation(models.Model):
    """Fil de discussion entre deux participants."""

    participants = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="conversations",
        verbose_name=_("participants"),
    )
    # Service éventuellement à l'origine de la conversation (optionnel).
    service = models.ForeignKey(
        "catalog.Service",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
        verbose_name=_("service concerné"),
    )
    created_at = models.DateTimeField(_("créée le"), auto_now_add=True)
    updated_at = models.DateTimeField(_("dernière activité"), auto_now=True)

    class Meta:
        verbose_name = _("conversation")
        verbose_name_plural = _("conversations")
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"Conversation #{self.pk}"

    def has_participant(self, user) -> bool:
        """Indique si l'utilisateur fait partie de la conversation."""
        return self.participants.filter(pk=user.pk).exists()


class Message(models.Model):
    """Message d'une conversation, envoyé par un participant."""

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name=_("conversation"),
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="messages_sent",
        verbose_name=_("expéditeur"),
    )
    content = models.TextField(_("contenu"))
    created_at = models.DateTimeField(_("envoyé le"), auto_now_add=True)

    class Meta:
        verbose_name = _("message")
        verbose_name_plural = _("messages")
        ordering = ["created_at"]
        indexes = [
            models.Index(
                fields=["conversation", "created_at"],
                name="message_conv_idx",
            )
        ]

    def __str__(self) -> str:
        return f"Message #{self.pk} de {self.sender_id}"
