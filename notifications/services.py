"""
Service de notification de l'app `notifications`.

`notify(...)` est le point d'entrée unique utilisé par le reste du projet
(orders, chat…). Il :
  1. persiste la notification en base ;
  2. délègue à une tâche Celery l'envoi de l'e-mail (backend console) et
     le push temps réel via Channels (WebSocket).

Ainsi, le code appelant reste synchrone et rapide, tandis que la diffusion
réelle est asynchrone (ou « eager » en test).
"""

from .models import Notification


def user_group_name(user_id: int) -> str:
    """Nom du groupe Channels personnel d'un utilisateur (notifications)."""
    return f"notifications.user.{user_id}"


def notify(
    *,
    user,
    verb: str,
    title: str,
    body: str = "",
    target_order_id: int | None = None,
) -> Notification:
    """Crée une notification et déclenche sa diffusion (e-mail + WebSocket)."""
    notification = Notification.objects.create(
        recipient=user,
        verb=verb,
        title=title,
        body=body,
        order_id=target_order_id,
    )

    # Import différé pour éviter une dépendance circulaire (tasks -> services).
    from .tasks import dispatch_notification

    dispatch_notification.delay(notification.pk)
    return notification
