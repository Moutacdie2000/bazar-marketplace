"""
Modèles de l'app `orders`.

Une commande (`Order`) relie un client à un service. Le paiement suit un
modèle d'entiercement (escrow) : les fonds sont « capturés » à la commande,
puis « libérés » au prestataire une fois la prestation livrée/acceptée.
En l'absence de clés Stripe, tout est simulé (mode démo).
"""

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Order(models.Model):
    """Commande d'un service par un client, avec suivi de statut et paiement."""

    class Status(models.TextChoices):
        PENDING = "pending", _("En attente de paiement")
        PAID = "paid", _("Payée (fonds entiercés)")
        IN_PROGRESS = "in_progress", _("En cours de réalisation")
        DELIVERED = "delivered", _("Livrée")
        COMPLETED = "completed", _("Terminée (fonds libérés)")
        CANCELLED = "cancelled", _("Annulée")
        REFUNDED = "refunded", _("Remboursée")

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", _("Non payé")
        HELD = "held", _("Entiercé (en attente de libération)")
        RELEASED = "released", _("Libéré au prestataire")
        REFUNDED = "refunded", _("Remboursé")

    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders_made",
        verbose_name=_("client"),
    )
    service = models.ForeignKey(
        "catalog.Service",
        on_delete=models.PROTECT,
        related_name="orders",
        verbose_name=_("service"),
    )
    # On fige le prestataire et le montant au moment de la commande
    # (le service pourrait changer de prix ensuite).
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders_received",
        verbose_name=_("prestataire"),
    )
    amount = models.DecimalField(
        _("montant (€)"), max_digits=10, decimal_places=2
    )
    # Commission de la plateforme (escrow) figée à la commande.
    platform_fee = models.DecimalField(
        _("commission plateforme (€)"),
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    status = models.CharField(
        _("statut"),
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    payment_status = models.CharField(
        _("statut de paiement"),
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    requirements = models.TextField(
        _("brief / consignes du client"), blank=True
    )
    # Référence du PaymentIntent Stripe (ou identifiant simulé en mode démo).
    payment_reference = models.CharField(
        _("référence de paiement"), max_length=255, blank=True
    )
    is_demo_payment = models.BooleanField(
        _("paiement simulé (mode démo)"), default=False
    )
    created_at = models.DateTimeField(_("créée le"), auto_now_add=True)
    paid_at = models.DateTimeField(_("payée le"), null=True, blank=True)
    completed_at = models.DateTimeField(
        _("terminée le"), null=True, blank=True
    )

    class Meta:
        verbose_name = _("commande")
        verbose_name_plural = _("commandes")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"], name="order_status_idx"),
            models.Index(
                fields=["payment_status"], name="order_paystatus_idx"
            ),
        ]

    def __str__(self) -> str:
        return f"Commande #{self.pk} — {self.service_id} ({self.status})"

    @property
    def provider_payout(self) -> Decimal:
        """Montant net reversé au prestataire (montant - commission)."""
        return self.amount - self.platform_fee
