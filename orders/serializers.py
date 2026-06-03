"""Sérialiseurs DRF de l'app `orders`."""

from decimal import Decimal

from rest_framework import serializers

from catalog.models import Service

from .models import Order

# Taux de commission de la plateforme (10 %).
PLATFORM_FEE_RATE = Decimal("0.10")


class OrderSerializer(serializers.ModelSerializer):
    """Lecture d'une commande (champs calculés inclus)."""

    service_title = serializers.CharField(
        source="service.title", read_only=True
    )
    buyer_email = serializers.EmailField(
        source="buyer.email", read_only=True
    )
    provider_email = serializers.EmailField(
        source="provider.email", read_only=True
    )
    provider_payout = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True
    )

    class Meta:
        model = Order
        fields = [
            "id",
            "service",
            "service_title",
            "buyer",
            "buyer_email",
            "provider",
            "provider_email",
            "amount",
            "platform_fee",
            "provider_payout",
            "status",
            "payment_status",
            "requirements",
            "payment_reference",
            "is_demo_payment",
            "created_at",
            "paid_at",
            "completed_at",
        ]
        # Sérialiseur de lecture seule (la création passe par
        # OrderCreateSerializer). On ne liste ici que les champs issus du
        # modèle : les champs explicitement déclarés ci-dessus (…_email,
        # provider_payout) sont déjà read_only et ne doivent pas figurer
        # dans read_only_fields (DRF l'interdit).
        read_only_fields = [
            "id",
            "service",
            "buyer",
            "provider",
            "amount",
            "platform_fee",
            "status",
            "payment_status",
            "requirements",
            "payment_reference",
            "is_demo_payment",
            "created_at",
            "paid_at",
            "completed_at",
        ]


class OrderCreateSerializer(serializers.ModelSerializer):
    """Création d'une commande : seuls `service` et `requirements` sont fournis."""

    class Meta:
        model = Order
        fields = ["id", "service", "requirements"]
        read_only_fields = ["id"]

    def validate_service(self, service: Service) -> Service:
        if not service.is_active:
            raise serializers.ValidationError(
                "Ce service n'est plus disponible."
            )
        request = self.context["request"]
        if service.provider_id == request.user.id:
            raise serializers.ValidationError(
                "Vous ne pouvez pas commander votre propre service."
            )
        return service

    def create(self, validated_data):
        service = validated_data["service"]
        buyer = self.context["request"].user
        amount = service.price
        fee = (amount * PLATFORM_FEE_RATE).quantize(Decimal("0.01"))
        return Order.objects.create(
            buyer=buyer,
            service=service,
            provider=service.provider,
            amount=amount,
            platform_fee=fee,
            requirements=validated_data.get("requirements", ""),
        )
