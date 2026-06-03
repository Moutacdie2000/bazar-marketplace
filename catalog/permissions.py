"""Permissions DRF réutilisables pour le catalogue."""

from rest_framework import permissions


class IsProviderOrReadOnly(permissions.BasePermission):
    """Lecture pour tous ; écriture réservée aux prestataires authentifiés."""

    message = "Seuls les prestataires peuvent créer ou modifier un service."

    def has_permission(self, request, view) -> bool:
        if request.method in permissions.SAFE_METHODS:
            return True
        user = request.user
        return bool(user and user.is_authenticated and user.is_provider)


class IsOwnerOrReadOnly(permissions.BasePermission):
    """Lecture pour tous ; écriture réservée au propriétaire de l'objet."""

    message = "Vous ne pouvez modifier que vos propres services."

    def has_object_permission(self, request, view, obj) -> bool:
        if request.method in permissions.SAFE_METHODS:
            return True
        # `obj` est un Service : son propriétaire est `provider`.
        return obj.provider_id == request.user.id
