"""
Modèles de l'app `reviews`.

Un avis est laissé par le client qui a passé une commande, sur le service
concerné. Une note de 1 à 5 et un commentaire. Un seul avis par commande.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class Review(models.Model):
    """Avis noté laissé par un client sur un service après commande."""

    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.CASCADE,
        related_name="review",
        verbose_name=_("commande"),
    )
    service = models.ForeignKey(
        "catalog.Service",
        on_delete=models.CASCADE,
        related_name="reviews",
        verbose_name=_("service"),
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews",
        verbose_name=_("auteur"),
    )
    rating = models.PositiveSmallIntegerField(
        _("note (1 à 5)"),
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.TextField(_("commentaire"), blank=True)
    created_at = models.DateTimeField(_("créé le"), auto_now_add=True)

    class Meta:
        verbose_name = _("avis")
        verbose_name_plural = _("avis")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Avis {self.rating}/5 sur « {self.service.title} »"
