"""Vues DRF de l'app `notifications` : liste et marquage « lu »."""

from rest_framework import mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Notification
from .serializers import NotificationSerializer


class NotificationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Notifications de l'utilisateur courant (lecture + marquage lu)."""

    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        """Marque une notification comme lue."""
        notif = self.get_object()
        if not notif.is_read:
            notif.is_read = True
            notif.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notif).data)

    @action(detail=False, methods=["post"])
    def read_all(self, request):
        """Marque toutes les notifications de l'utilisateur comme lues."""
        updated = self.get_queryset().filter(is_read=False).update(
            is_read=True
        )
        return Response({"marked_read": updated})

    @action(detail=False, methods=["get"])
    def unread_count(self, request):
        """Renvoie le nombre de notifications non lues."""
        count = self.get_queryset().filter(is_read=False).count()
        return Response({"unread": count})
