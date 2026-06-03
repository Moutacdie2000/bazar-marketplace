"""
Vues DRF du catalogue.

Le ViewSet `ServiceViewSet` gère le CRUD des services, les filtres
(django-filter) et la recherche plein-texte PostgreSQL (SearchVector +
SearchQuery + SearchRank). En base non-PostgreSQL (ex. SQLite en test),
la recherche bascule automatiquement sur un filtrage `icontains` afin
que l'API reste fonctionnelle partout.
"""

from django.conf import settings
from django.contrib.postgres.search import (
    SearchQuery,
    SearchRank,
    SearchVector,
)
from django.db.models import Count, Q
from rest_framework import permissions, viewsets

from .filters import ServiceFilter
from .models import Category, Service
from .permissions import IsOwnerOrReadOnly, IsProviderOrReadOnly
from .serializers import CategorySerializer, ServiceSerializer


def _is_postgres() -> bool:
    """Indique si la base par défaut est PostgreSQL."""
    engine = settings.DATABASES["default"]["ENGINE"]
    return "postgresql" in engine


# Champs sur lesquels porte la recherche plein-texte.
SEARCH_VECTOR = SearchVector("title", weight="A") + SearchVector(
    "description", weight="B"
)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """Catégories en lecture seule, avec le nombre de services actifs."""

    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None

    def get_queryset(self):
        return Category.objects.annotate(
            service_count=Count(
                "services", filter=Q(services__is_active=True)
            )
        ).order_by("name")


class ServiceViewSet(viewsets.ModelViewSet):
    """
    CRUD des services.

    - Liste/détail : ouverts à tous (services actifs).
    - Création : prestataires authentifiés (le propriétaire = l'utilisateur).
    - Modification/suppression : propriétaire uniquement.
    - Recherche : paramètre `?search=` (plein-texte PostgreSQL).
    - Filtres : prix, catégorie, délai, prestataire (voir ServiceFilter).
    - Tri : `?ordering=price|-price|created_at`.
    """

    serializer_class = ServiceSerializer
    permission_classes = [IsProviderOrReadOnly, IsOwnerOrReadOnly]
    filterset_class = ServiceFilter
    search_fields = ["title", "description"]  # repli SearchFilter / non-PG
    ordering_fields = ["price", "created_at", "delivery_days"]
    throttle_scope = "service_write"

    def get_queryset(self):
        queryset = (
            Service.objects.select_related("provider", "category")
            .prefetch_related("images")
            .all()
        )

        # En lecture publique, on ne montre que les services actifs ;
        # un prestataire voit en plus ses propres services inactifs.
        if self.action in {"list", "retrieve"}:
            user = self.request.user
            if user.is_authenticated:
                queryset = queryset.filter(
                    Q(is_active=True) | Q(provider=user)
                )
            else:
                queryset = queryset.filter(is_active=True)

        # Recherche plein-texte (paramètre ?search=).
        term = self.request.query_params.get("search")
        if term:
            queryset = self._apply_search(queryset, term)

        return queryset

    def _apply_search(self, queryset, term: str):
        """Applique la recherche plein-texte (PG) ou un repli portable."""
        if _is_postgres():
            query = SearchQuery(term, config="french")
            return (
                queryset.annotate(
                    rank=SearchRank(SEARCH_VECTOR, query)
                )
                .filter(search_vector=query)
                .order_by("-rank", "-created_at")
            )
        # Repli (SQLite, etc.) : recherche insensible à la casse.
        return queryset.filter(
            Q(title__icontains=term) | Q(description__icontains=term)
        )

    def perform_create(self, serializer):
        service = serializer.save(provider=self.request.user)
        self._refresh_search_vector(service)

    def perform_update(self, serializer):
        service = serializer.save()
        self._refresh_search_vector(service)

    @staticmethod
    def _refresh_search_vector(service: Service) -> None:
        """Met à jour le vecteur de recherche (PostgreSQL uniquement)."""
        if not _is_postgres():
            return
        Service.objects.filter(pk=service.pk).update(
            search_vector=SEARCH_VECTOR
        )
