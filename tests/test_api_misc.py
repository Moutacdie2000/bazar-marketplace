"""
Tests divers : authentification JWT, inscription, throttling (rate-limiting),
sérialiseur de commande, et accès aux notifications.
"""

import pytest
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from orders.serializers import OrderCreateSerializer
from reviews.serializers import ReviewSerializer

from .factories import ClientFactory, OrderFactory

pytestmark = pytest.mark.django_db


def test_inscription_puis_obtention_de_jeton(api_client):
    """Inscription via l'API puis récupération d'un couple de jetons JWT."""
    register_url = reverse("register")
    payload = {
        "email": "nouveau@example.test",
        "full_name": "Nouvel Utilisateur",
        "role": "provider",
        "password": "motdepasse-solide-1",
    }
    response = api_client.post(register_url, payload, format="json")
    assert response.status_code == 201, response.data

    token_url = reverse("token_obtain_pair")
    token_response = api_client.post(
        token_url,
        {"email": payload["email"], "password": payload["password"]},
        format="json",
    )
    assert token_response.status_code == 200
    assert "access" in token_response.data
    assert "refresh" in token_response.data


def test_endpoint_me_requiert_authentification(api_client, client_user):
    """`/api/me/` est protégé ; il répond avec le bon e-mail une fois authentifié."""
    me_url = reverse("me")
    assert api_client.get(me_url).status_code == 401

    api_client.force_authenticate(user=client_user)
    response = api_client.get(me_url)
    assert response.status_code == 200
    assert response.data["email"] == client_user.email


def test_serializer_commande_refuse_son_propre_service(rf, service):
    """Le sérialiseur de création de commande refuse de commander son service."""

    class Req:
        user = service.provider

    serializer = OrderCreateSerializer(
        data={"service": service.id}, context={"request": Req()}
    )
    assert not serializer.is_valid()
    assert "service" in serializer.errors


def test_serializer_avis_refuse_note_hors_bornes(client_user, service):
    """Le sérialiseur d'avis rejette une note hors de l'intervalle 1-5."""
    order = OrderFactory(buyer=client_user, service=service)
    order.status = order.Status.COMPLETED
    order.save()

    class Req:
        user = client_user

    serializer = ReviewSerializer(
        data={"order": order.id, "rating": 9},
        context={"request": Req()},
    )
    assert not serializer.is_valid()
    assert "rating" in serializer.errors


@override_settings(
    REST_FRAMEWORK={
        "DEFAULT_AUTHENTICATION_CLASSES": (
            "rest_framework_simplejwt.authentication.JWTAuthentication",
            "rest_framework.authentication.SessionAuthentication",
        ),
        "DEFAULT_THROTTLE_CLASSES": (
            "rest_framework.throttling.ScopedRateThrottle",
        ),
        "DEFAULT_THROTTLE_RATES": {"order_create": "2/min"},
        "DEFAULT_PAGINATION_CLASS": (
            "rest_framework.pagination.PageNumberPagination"
        ),
        "PAGE_SIZE": 12,
    }
)
def test_throttling_creation_commande(service):
    """
    Au-delà de la limite (2/min) sur la création de commandes, l'API renvoie
    429 Too Many Requests (limitation de débit DRF).
    """
    buyer = ClientFactory()
    client = APIClient()
    client.force_authenticate(user=buyer)
    url = reverse("order-list")

    # 2 requêtes autorisées.
    assert client.post(url, {"service": service.id}, format="json").status_code in (
        201,
        400,
    )
    assert client.post(url, {"service": service.id}, format="json").status_code in (
        201,
        400,
    )
    # La 3e doit être limitée.
    third = client.post(url, {"service": service.id}, format="json")
    assert third.status_code == 429


def test_liste_notifications(auth_client, client_user, service, settings):
    """Après un paiement, le client retrouve ses notifications via l'API."""
    settings.STRIPE_DEMO_MODE = True
    order = OrderFactory(buyer=client_user, service=service)
    buyer = auth_client(client_user)
    buyer.post(reverse("order-pay", args=[order.id]))

    response = buyer.get(reverse("notification-list"))
    assert response.status_code == 200
    assert response.data["count"] >= 1
