"""
Vues DRF de l'app `orders`.

`OrderViewSet` gère la création de commande, le flux de paiement (entiercement
puis libération) et les transitions de statut via des actions dédiées :

    create   -> commande PENDING
    pay      -> capture (réelle ou démo) => PAID / payment HELD,
                puis déclenche la tâche Celery `finalize_payment`
    start    -> IN_PROGRESS (prestataire)
    deliver  -> DELIVERED (prestataire)
    accept   -> COMPLETED + libération des fonds (client) via Celery
    cancel   -> CANCELLED + remboursement éventuel

Un endpoint de webhook Stripe (`stripe_webhook`) finalise les paiements
en mode réel ; en mode démo il n'est pas utilisé.
"""

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from .models import Order
from .payments import create_escrow_payment, refund_payment
from .permissions import IsOrderParticipant
from .serializers import OrderCreateSerializer, OrderSerializer
from .throttling import OrderCreateRateThrottle
from .tasks import finalize_payment, release_order_funds

import logging

logger = logging.getLogger("bazar")


class OrderViewSet(viewsets.ModelViewSet):
    """Commandes de l'utilisateur (en tant que client ou prestataire)."""

    permission_classes = [permissions.IsAuthenticated, IsOrderParticipant]
    http_method_names = ["get", "post", "head", "options"]

    def get_serializer_class(self):
        if self.action == "create":
            return OrderCreateSerializer
        return OrderSerializer

    def get_throttles(self):
        # Limite dédiée à la création de commandes via un throttle explicite
        # (voir orders/throttling.py), indépendant de la configuration globale.
        if self.action == "create":
            return [OrderCreateRateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        user = self.request.user
        # On ne voit que les commandes où l'on est client ou prestataire.
        # (On utilise un Q plutôt qu'un union() afin que get_object()
        # puisse continuer à filtrer le queryset par clé primaire.)
        return (
            Order.objects.select_related("buyer", "provider", "service")
            .filter(Q(buyer=user) | Q(provider=user))
            .order_by("-created_at")
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        return Response(
            OrderSerializer(order).data, status=status.HTTP_201_CREATED
        )

    # --- Transitions de statut ---

    @extend_schema(request=None, responses=OrderSerializer)
    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        """Paie une commande (entiercement) et déclenche les notifications."""
        order = self.get_object()
        if order.buyer_id != request.user.id:
            return Response(
                {"detail": "Seul le client peut payer la commande."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if order.status != Order.Status.PENDING:
            return Response(
                {"detail": "Cette commande n'est pas en attente de paiement."},
                status=status.HTTP_409_CONFLICT,
            )

        result = create_escrow_payment(order)
        order.payment_reference = result.reference
        order.is_demo_payment = result.is_demo
        order.status = Order.Status.PAID
        order.payment_status = Order.PaymentStatus.HELD
        order.paid_at = timezone.now()
        order.save(
            update_fields=[
                "payment_reference",
                "is_demo_payment",
                "status",
                "payment_status",
                "paid_at",
            ]
        )

        # Tâche asynchrone : notifications + post-traitement.
        finalize_payment.delay(order.pk)
        return Response(OrderSerializer(order).data)

    @extend_schema(request=None, responses=OrderSerializer)
    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        """Le prestataire démarre la réalisation (PAID -> IN_PROGRESS)."""
        order = self.get_object()
        if order.provider_id != request.user.id:
            return Response(
                {"detail": "Seul le prestataire peut démarrer la commande."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if order.status != Order.Status.PAID:
            return Response(
                {"detail": "La commande doit être payée pour démarrer."},
                status=status.HTTP_409_CONFLICT,
            )
        order.status = Order.Status.IN_PROGRESS
        order.save(update_fields=["status"])
        return Response(OrderSerializer(order).data)

    @extend_schema(request=None, responses=OrderSerializer)
    @action(detail=True, methods=["post"])
    def deliver(self, request, pk=None):
        """Le prestataire livre la prestation (IN_PROGRESS -> DELIVERED)."""
        order = self.get_object()
        if order.provider_id != request.user.id:
            return Response(
                {"detail": "Seul le prestataire peut livrer la commande."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if order.status not in {
            Order.Status.PAID,
            Order.Status.IN_PROGRESS,
        }:
            return Response(
                {"detail": "La commande n'est pas dans un état livrable."},
                status=status.HTTP_409_CONFLICT,
            )
        order.status = Order.Status.DELIVERED
        order.save(update_fields=["status"])
        return Response(OrderSerializer(order).data)

    @extend_schema(request=None, responses=OrderSerializer)
    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        """Le client accepte la livraison : libère les fonds (Celery)."""
        order = self.get_object()
        if order.buyer_id != request.user.id:
            return Response(
                {"detail": "Seul le client peut accepter la livraison."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if order.status != Order.Status.DELIVERED:
            return Response(
                {"detail": "La commande doit être livrée avant acceptation."},
                status=status.HTTP_409_CONFLICT,
            )
        # La libération effective (et le passage à COMPLETED) est faite par
        # la tâche, pour rester cohérent avec la réconciliation périodique.
        release_order_funds.delay(order.pk)
        order.refresh_from_db()
        return Response(OrderSerializer(order).data)

    @extend_schema(request=None, responses=OrderSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Annule une commande non encore livrée (remboursement si payée)."""
        order = self.get_object()
        if order.status in {
            Order.Status.COMPLETED,
            Order.Status.CANCELLED,
            Order.Status.REFUNDED,
            Order.Status.DELIVERED,
        }:
            return Response(
                {"detail": "Cette commande ne peut plus être annulée."},
                status=status.HTTP_409_CONFLICT,
            )
        if order.payment_status == Order.PaymentStatus.HELD:
            refund_payment(order)
            order.payment_status = Order.PaymentStatus.REFUNDED
            order.status = Order.Status.REFUNDED
        else:
            order.status = Order.Status.CANCELLED
        order.save(update_fields=["status", "payment_status"])
        return Response(OrderSerializer(order).data)


@extend_schema(
    request=None,
    responses={200: None},
    description="Webhook Stripe (mode réel). Inutilisé en mode démo.",
)
@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def stripe_webhook(request):
    """
    Point d'entrée des événements Stripe (paiement confirmé, etc.).

    En mode démo (aucune clé), on renvoie simplement 200 sans rien traiter.
    En mode réel, on vérifie la signature puis on finalise la commande.
    """
    if settings.STRIPE_DEMO_MODE:
        return Response({"detail": "Mode démo : webhook ignoré."})

    import stripe

    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")
    # La classe d'exception de signature est exposée à la racine du module
    # dans les versions récentes de stripe-python (v11).
    signature_error = getattr(
        stripe, "SignatureVerificationError", ValueError
    )
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, signature_error) as exc:
        logger.warning("Webhook Stripe invalide : %s", exc)
        return Response(status=status.HTTP_400_BAD_REQUEST)

    if event["type"] == "payment_intent.succeeded":
        intent = event["data"]["object"]
        order_id = intent.get("metadata", {}).get("order_id")
        if order_id:
            try:
                order = Order.objects.get(pk=order_id)
            except Order.DoesNotExist:
                return Response(status=status.HTTP_200_OK)
            if order.status == Order.Status.PENDING:
                order.status = Order.Status.PAID
                order.payment_status = Order.PaymentStatus.HELD
                order.paid_at = timezone.now()
                order.save(
                    update_fields=["status", "payment_status", "paid_at"]
                )
                finalize_payment.delay(order.pk)

    return Response(status=status.HTTP_200_OK)
