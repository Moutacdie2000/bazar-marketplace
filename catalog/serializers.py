"""Sérialiseurs DRF du catalogue."""

from rest_framework import serializers

from .models import Category, Service, ServiceImage


class CategorySerializer(serializers.ModelSerializer):
    service_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "service_count"]
        # `service_count` est un champ déclaré (read_only) : on ne le met
        # donc pas dans read_only_fields (réservé aux champs du modèle).
        read_only_fields = ["id", "slug"]


class ServiceImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceImage
        fields = ["id", "image", "thumbnail", "created_at"]
        read_only_fields = ["id", "thumbnail", "created_at"]


class ServiceSerializer(serializers.ModelSerializer):
    """Sérialiseur principal des services (lecture + écriture)."""

    provider_email = serializers.EmailField(
        source="provider.email", read_only=True
    )
    category_name = serializers.CharField(
        source="category.name", read_only=True
    )
    images = ServiceImageSerializer(many=True, read_only=True)
    # Pertinence de recherche, exposée seulement lors d'une recherche.
    rank = serializers.FloatField(read_only=True, required=False)

    class Meta:
        model = Service
        fields = [
            "id",
            "title",
            "slug",
            "description",
            "price",
            "delivery_days",
            "category",
            "category_name",
            "provider",
            "provider_email",
            "is_active",
            "images",
            "rank",
            "created_at",
            "updated_at",
        ]
        # On ne liste ici que les champs issus du modèle ; les champs
        # explicitement déclarés plus haut (provider_email, category_name,
        # images, rank) sont déjà read_only et ne doivent pas y figurer.
        read_only_fields = [
            "id",
            "slug",
            "provider",
            "created_at",
            "updated_at",
        ]

    def create(self, validated_data):
        # Le prestataire est toujours l'utilisateur authentifié.
        validated_data["provider"] = self.context["request"].user
        return super().create(validated_data)
