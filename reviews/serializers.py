"""Sérialiseurs DRF de l'app `reviews`."""

from rest_framework import serializers

from orders.models import Order

from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    author_email = serializers.EmailField(
        source="author.email", read_only=True
    )
    service_title = serializers.CharField(
        source="service.title", read_only=True
    )

    class Meta:
        model = Review
        fields = [
            "id",
            "order",
            "service",
            "service_title",
            "author",
            "author_email",
            "rating",
            "comment",
            "created_at",
        ]
        # service_title/author_email sont des champs déclarés (read_only) :
        # ils ne doivent pas figurer dans read_only_fields.
        read_only_fields = ["id", "service", "author", "created_at"]

    def validate_order(self, order: Order) -> Order:
        request = self.context["request"]
        # Seul le client de la commande peut laisser un avis.
        if order.buyer_id != request.user.id:
            raise serializers.ValidationError(
                "Vous ne pouvez noter que vos propres commandes."
            )
        # La commande doit être terminée.
        if order.status != Order.Status.COMPLETED:
            raise serializers.ValidationError(
                "Vous ne pouvez noter qu'une commande terminée."
            )
        # Un seul avis par commande.
        if Review.objects.filter(order=order).exists():
            raise serializers.ValidationError(
                "Cette commande a déjà reçu un avis."
            )
        return order

    def create(self, validated_data):
        order = validated_data["order"]
        return Review.objects.create(
            order=order,
            service=order.service,
            author=order.buyer,
            rating=validated_data["rating"],
            comment=validated_data.get("comment", ""),
        )
