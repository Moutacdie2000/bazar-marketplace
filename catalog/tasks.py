"""
Tâches Celery du catalogue.

`generate_thumbnail` redimensionne une image de service en miniature via
Pillow, de façon asynchrone (déclenchée à l'ajout d'une image).
"""

from io import BytesIO

from celery import shared_task
from django.core.files.base import ContentFile
from PIL import Image

import logging

logger = logging.getLogger("bazar")

# Taille maximale de la miniature (le ratio est préservé).
THUMBNAIL_SIZE = (400, 400)


@shared_task(name="catalog.tasks.generate_thumbnail")
def generate_thumbnail(image_id: int) -> str:
    """Génère la miniature d'une `ServiceImage` à partir de l'image source."""
    # Import différé pour éviter une dépendance circulaire au chargement.
    from .models import ServiceImage

    try:
        instance = ServiceImage.objects.get(pk=image_id)
    except ServiceImage.DoesNotExist:
        logger.warning("Miniature : ServiceImage #%s introuvable.", image_id)
        return "introuvable"

    if not instance.image:
        return "aucune-image-source"

    instance.image.open()
    with Image.open(instance.image) as img:
        img = img.convert("RGB")
        img.thumbnail(THUMBNAIL_SIZE)
        buffer = BytesIO()
        img.save(buffer, format="JPEG", quality=82)

    filename = f"thumb_{instance.pk}.jpg"
    instance.thumbnail.save(
        filename, ContentFile(buffer.getvalue()), save=True
    )
    logger.info("Miniature générée pour l'image #%s.", image_id)
    return filename
