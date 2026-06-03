"""Permissions de l'app `orders`."""

from rest_framework import permissions


class IsOrderParticipant(permissions.BasePermission):
    """Accès réservé au client ou au prestataire concerné par la commande."""

    message = "Vous n'êtes pas partie à cette commande."

    def has_object_permission(self, request, view, obj) -> bool:
        user_id = request.user.id
        return user_id in {obj.buyer_id, obj.provider_id}
