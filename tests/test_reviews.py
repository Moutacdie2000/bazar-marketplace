"""Tests des avis : règles de validation du sérialiseur."""

import pytest
from django.urls import reverse

from orders.models import Order
from reviews.models import Review

from .factories import OrderFactory

pytestmark = pytest.mark.django_db


def test_avis_sur_commande_terminee(auth_client, client_user, service):
    """Le client peut noter une commande terminée."""
    order = OrderFactory(
        buyer=client_user,
        service=service,
        status=Order.Status.COMPLETED,
        payment_status=Order.PaymentStatus.RELEASED,
    )
    client = auth_client(client_user)
    url = reverse("review-list")
    response = client.post(
        url, {"order": order.id, "rating": 5, "comment": "Parfait"}, format="json"
    )
    assert response.status_code == 201, response.data
    review = Review.objects.get(order=order)
    assert review.author == client_user
    assert review.service == service
    assert review.rating == 5


def test_avis_refuse_si_commande_non_terminee(auth_client, client_user, service):
    """Impossible de noter une commande qui n'est pas terminée."""
    order = OrderFactory(
        buyer=client_user, service=service, status=Order.Status.PAID
    )
    client = auth_client(client_user)
    response = client.post(
        reverse("review-list"),
        {"order": order.id, "rating": 4},
        format="json",
    )
    assert response.status_code == 400


def test_un_seul_avis_par_commande(auth_client, client_user, service):
    """Une commande ne peut recevoir qu'un seul avis."""
    order = OrderFactory(
        buyer=client_user,
        service=service,
        status=Order.Status.COMPLETED,
        payment_status=Order.PaymentStatus.RELEASED,
    )
    client = auth_client(client_user)
    url = reverse("review-list")
    first = client.post(url, {"order": order.id, "rating": 5}, format="json")
    assert first.status_code == 201
    second = client.post(url, {"order": order.id, "rating": 1}, format="json")
    assert second.status_code == 400


def test_seul_le_client_peut_noter(auth_client, client_user, service):
    """Le prestataire ne peut pas noter la commande à la place du client."""
    order = OrderFactory(
        buyer=client_user,
        service=service,
        status=Order.Status.COMPLETED,
        payment_status=Order.PaymentStatus.RELEASED,
    )
    client = auth_client(service.provider)
    response = client.post(
        reverse("review-list"),
        {"order": order.id, "rating": 5},
        format="json",
    )
    assert response.status_code == 400
