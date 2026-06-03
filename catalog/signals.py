"""Signaux du catalogue : déclenche la génération de miniature à l'upload."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import ServiceImage
from .tasks import generate_thumbnail


@receiver(post_save, sender=ServiceImage)
def trigger_thumbnail(sender, instance, created, **kwargs):
    """À la création d'une image, génère sa miniature de façon asynchrone."""
    # On ne (re)génère que si la miniature manque, pour éviter une boucle
    # (la tâche fait elle-même un save() de la miniature).
    if created and instance.image and not instance.thumbnail:
        generate_thumbnail.delay(instance.pk)
