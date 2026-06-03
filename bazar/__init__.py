# L'application Celery est importée ici pour que la tâche partagée
# `@shared_task` et le démarrage de Django chargent toujours Celery.
from .celery import app as celery_app

__all__ = ("celery_app",)
