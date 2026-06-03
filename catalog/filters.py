"""Filtres django-filter pour le catalogue de services."""

from django_filters import rest_framework as filters

from .models import Service


class ServiceFilter(filters.FilterSet):
    """Filtres avancés sur les services (prix, catégorie, délai, prestataire)."""

    min_price = filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = filters.NumberFilter(field_name="price", lookup_expr="lte")
    category = filters.CharFilter(
        field_name="category__slug", lookup_expr="iexact"
    )
    max_delivery = filters.NumberFilter(
        field_name="delivery_days", lookup_expr="lte"
    )
    provider = filters.NumberFilter(field_name="provider_id")

    class Meta:
        model = Service
        fields = [
            "min_price",
            "max_price",
            "category",
            "max_delivery",
            "provider",
        ]
