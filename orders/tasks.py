"""
Tâches Celery de l'app `orders`.

* `finalize_payment` : appelée juste après l'encaissement d'une commande ;
  marque la commande payée, déclenche les notifications (client + prestataire).
* `release_order_funds` : libère les fonds entiercés à l'acceptation.
* `reconcile_payments` : tâche périodique (beat) qui finalise les commandes
  livrées depuis un moment et libère automatiquement les fonds (anti-blocage).
"""

from datetime import timedelta

from celery import shared_task
from django.utils import timezone

import logging

logger = logging.getLogger("bazar")


@shared_task(name="orders.tasks.finalize_payment")
def finalize_payment(order_id: int) -> str:
    """Finalise un paiement entiercé et notifie les deux parties."""
    from notifications.services import notify
    from .models import Order

    try:
        order = Order.objects.select_related("buyer", "provider").get(
            pk=order_id
        )
    except Order.DoesNotExist:
        logger.warning("finalize_payment : commande #%s introuvable.", order_id)
        return "introuvable"

    # Notifie le prestataire (nouvelle commande payée) et le client (reçu).
    notify(
        user=order.provider,
        verb="order.paid.provider",
        title="Nouvelle commande payée",
        body=(
            f"Vous avez reçu une commande de {order.amount} € "
            f"pour « {order.service.title} »."
        ),
        target_order_id=order.pk,
    )
    notify(
        user=order.buyer,
        verb="order.paid.buyer",
        title="Paiement confirmé",
        body=(
            f"Votre paiement de {order.amount} € est confirmé et "
            f"sécurisé (entiercement) pour « {order.service.title} »."
        ),
        target_order_id=order.pk,
    )
    logger.info("Paiement finalisé pour la commande #%s.", order_id)
    return "ok"


@shared_task(name="orders.tasks.release_order_funds")
def release_order_funds(order_id: int) -> str:
    """Libère les fonds entiercés vers le prestataire et notifie."""
    from notifications.services import notify
    from .models import Order
    from .payments import release_funds

    try:
        order = Order.objects.select_related("buyer", "provider").get(
            pk=order_id
        )
    except Order.DoesNotExist:
        return "introuvable"

    release_funds(order)
    order.payment_status = Order.PaymentStatus.RELEASED
    order.status = Order.Status.COMPLETED
    order.completed_at = timezone.now()
    order.save(
        update_fields=["payment_status", "status", "completed_at"]
    )

    notify(
        user=order.provider,
        verb="order.funds_released",
        title="Fonds libérés",
        body=(
            f"Les fonds de la commande #{order.pk} "
            f"({order.provider_payout} € nets) vous ont été libérés."
        ),
        target_order_id=order.pk,
    )
    logger.info("Fonds libérés pour la commande #%s.", order_id)
    return "ok"


@shared_task(name="orders.tasks.reconcile_payments")
def reconcile_payments() -> str:
    """
    Tâche périodique : libère automatiquement les fonds des commandes
    livrées depuis plus de 3 jours sans contestation (filet de sécurité).
    """
    from .models import Order

    threshold = timezone.now() - timedelta(days=3)
    stale = Order.objects.filter(
        status=Order.Status.DELIVERED,
        payment_status=Order.PaymentStatus.HELD,
        paid_at__lte=threshold,
    ).values_list("pk", flat=True)

    count = 0
    for order_id in stale:
        release_order_funds.delay(order_id)
        count += 1

    logger.info("Réconciliation : %s commande(s) à libérer.", count)
    return f"{count} commande(s) traitée(s)"
