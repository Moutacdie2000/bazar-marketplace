"""Vues DRF de l'app `reviews`."""

from rest_framework import mixins, permissions, viewsets

from .models import Review
from .serializers import ReviewSerializer


class ReviewViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Avis : création (client d'une commande terminée), lecture publique.

    Filtre `?service=<id>` pour lister les avis d'un service donné.
    """

    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filterset_fields = ["service", "rating"]
    ordering_fields = ["created_at", "rating"]

    def get_queryset(self):
        return Review.objects.select_related(
            "author", "service", "order"
        ).all()
