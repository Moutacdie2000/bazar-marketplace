"""Signaux de l'app `accounts` : un profil est créé pour chaque utilisateur."""

from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Profile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile_for_new_user(sender, instance, created, **kwargs):
    """Crée automatiquement un profil vide à la création d'un utilisateur."""
    if created:
        Profile.objects.get_or_create(user=instance)
