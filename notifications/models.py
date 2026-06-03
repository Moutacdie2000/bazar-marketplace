"""Modèles de l'app `notifications`."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Notification(models.Model):
    """Notification destinée à un utilisateur (persistée + poussée en WS)."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name=_("destinataire"),
    )
    # Verbe machine décrivant l'événement (ex. « order.paid.buyer »).
    verb = models.CharField(_("type d'événement"), max_length=64)
    title = models.CharField(_("titre"), max_length=200)
    body = models.TextField(_("contenu"), blank=True)
    # Référence facultative vers une commande concernée.
    order_id = models.PositiveIntegerField(
        _("commande liée"), null=True, blank=True
    )
    is_read = models.BooleanField(_("lue"), default=False)
    created_at = models.DateTimeField(_("créée le"), auto_now_add=True)

    class Meta:
        verbose_name = _("notification")
        verbose_name_plural = _("notifications")
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["recipient", "is_read"], name="notif_recipient_idx"
            )
        ]

    def __str__(self) -> str:
        return f"{self.verb} -> {self.recipient_id}"
