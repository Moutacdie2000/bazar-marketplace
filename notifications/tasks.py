"""
Tâches Celery de l'app `notifications`.

* `dispatch_notification` : envoie l'e-mail (backend console) et pousse la
  notification en temps réel via Channels au groupe personnel de l'utilisateur.
* `send_weekly_digest` : tâche périodique (beat) qui envoie à chaque
  utilisateur un résumé hebdomadaire de son activité.
"""

from datetime import timedelta

from asgiref.sync import async_to_sync
from celery import shared_task
from channels.layers import get_channel_layer
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.utils import timezone

import logging

logger = logging.getLogger("bazar")

User = get_user_model()


@shared_task(name="notifications.tasks.dispatch_notification")
def dispatch_notification(notification_id: int) -> str:
    """Envoie l'e-mail et pousse la notification en WebSocket."""
    from .models import Notification
    from .services import user_group_name

    try:
        notif = Notification.objects.select_related("recipient").get(
            pk=notification_id
        )
    except Notification.DoesNotExist:
        return "introuvable"

    # 1) E-mail (backend console : visible dans les logs du conteneur).
    send_mail(
        subject=f"[Bazar] {notif.title}",
        message=notif.body,
        from_email=None,  # utilise DEFAULT_FROM_EMAIL
        recipient_list=[notif.recipient.email],
        fail_silently=True,
    )

    # 2) Push temps réel via Channels.
    payload = {
        "type": "notify.message",  # -> méthode notify_message du consumer
        "data": {
            "id": notif.id,
            "verb": notif.verb,
            "title": notif.title,
            "body": notif.body,
            "order_id": notif.order_id,
            "created_at": notif.created_at.isoformat(),
        },
    }
    channel_layer = get_channel_layer()
    if channel_layer is not None:
        async_to_sync(channel_layer.group_send)(
            user_group_name(notif.recipient_id), payload
        )

    logger.info(
        "Notification #%s diffusée à %s.",
        notification_id,
        notif.recipient.email,
    )
    return "ok"


@shared_task(name="notifications.tasks.send_weekly_digest")
def send_weekly_digest() -> str:
    """Envoie un résumé hebdomadaire d'activité à chaque utilisateur actif."""
    from orders.models import Order

    since = timezone.now() - timedelta(days=7)
    count = 0

    for user in User.objects.filter(is_active=True):
        orders_made = Order.objects.filter(
            buyer=user, created_at__gte=since
        ).count()
        orders_received = Order.objects.filter(
            provider=user, created_at__gte=since
        ).count()

        # On n'envoie un digest qu'aux utilisateurs ayant eu de l'activité.
        if not orders_made and not orders_received:
            continue

        body = (
            "Votre semaine sur Bazar :\n"
            f"- Commandes passées : {orders_made}\n"
            f"- Commandes reçues : {orders_received}\n"
        )
        send_mail(
            subject="[Bazar] Votre résumé hebdomadaire",
            message=body,
            from_email=None,
            recipient_list=[user.email],
            fail_silently=True,
        )
        count += 1

    logger.info("Digest hebdomadaire envoyé à %s utilisateur(s).", count)
    return f"{count} digest(s) envoyé(s)"
