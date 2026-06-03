"""
Tests du flux de commande.

Vérifie : création d'une commande, paiement simulé (mode démo), passage du
statut et déclenchement de la tâche Celery `finalize_payment` (en mode eager),
qui crée les notifications et envoie les e-mails. Couvre aussi les règles
métier (on ne commande pas son propre service ; transitions de statut).
"""

from decimal import Decimal

import pytest
from django.core import mail
from django.urls import reverse

from notifications.models import Notification
from orders.models import Order

from .factories import OrderFactory, ServiceFactory

pytestmark = pytest.mark.django_db


def test_creation_commande(auth_client, client_user, service):
    """Un client crée une commande sur un service ; montant et commission OK."""
    client = auth_client(client_user)
    url = reverse("order-list")
    response = client.post(url, {"service": service.id}, format="json")
    assert response.status_code == 201, response.data
    order = Order.objects.get(pk=response.data["id"])
    assert order.buyer == client_user
    assert order.provider == service.provider
    assert order.amount == service.price
    # Commission de 10 %.
    assert order.platform_fee == (service.price * Decimal("0.10")).quantize(
        Decimal("0.01")
    )
    assert order.status == Order.Status.PENDING


def test_on_ne_commande_pas_son_propre_service(auth_client, provider, service):
    """Le prestataire ne peut pas commander son propre service (400)."""
    client = auth_client(provider)
    url = reverse("order-list")
    response = client.post(url, {"service": service.id}, format="json")
    assert response.status_code == 400


def test_paiement_simule_declenche_notifications(
    auth_client, client_user, service, settings
):
    """
    Le paiement (mode démo) passe la commande à PAID et déclenche la tâche
    Celery qui notifie les deux parties. Celery est « eager » en test.
    """
    # On force le mode démo (aucune clé Stripe).
    settings.STRIPE_SECRET_KEY = ""
    settings.STRIPE_DEMO_MODE = True

    order = OrderFactory(buyer=client_user, service=service)
    client = auth_client(client_user)
    url = reverse("order-pay", args=[order.id])

    response = client.post(url)
    assert response.status_code == 200, response.data

    order.refresh_from_db()
    assert order.status == Order.Status.PAID
    assert order.payment_status == Order.PaymentStatus.HELD
    assert order.is_demo_payment is True
    assert order.payment_reference.startswith("demo_pi_")

    # La tâche eager a créé une notification pour le client ET le prestataire.
    assert Notification.objects.filter(recipient=client_user).exists()
    assert Notification.objects.filter(recipient=service.provider).exists()
    # Et envoyé des e-mails (backend en mémoire).
    assert len(mail.outbox) >= 2


def test_cycle_de_vie_complet_libere_les_fonds(
    auth_client, client_user, service, settings
):
    """Flux complet : pay -> start -> deliver -> accept => COMPLETED + RELEASED."""
    settings.STRIPE_DEMO_MODE = True
    order = OrderFactory(buyer=client_user, service=service)

    buyer = auth_client(client_user)
    buyer.post(reverse("order-pay", args=[order.id]))

    provider = auth_client(service.provider)
    assert provider.post(reverse("order-start", args=[order.id])).status_code == 200
    assert (
        provider.post(reverse("order-deliver", args=[order.id])).status_code == 200
    )

    buyer = auth_client(client_user)
    response = buyer.post(reverse("order-accept", args=[order.id]))
    assert response.status_code == 200

    order.refresh_from_db()
    assert order.status == Order.Status.COMPLETED
    assert order.payment_status == Order.PaymentStatus.RELEASED
    assert order.completed_at is not None


def test_payer_une_commande_deja_payee_echoue(
    auth_client, client_user, service, settings
):
    """Payer deux fois renvoie un conflit (409)."""
    settings.STRIPE_DEMO_MODE = True
    order = OrderFactory(
        buyer=client_user,
        service=service,
        status=Order.Status.PAID,
        payment_status=Order.PaymentStatus.HELD,
    )
    client = auth_client(client_user)
    response = client.post(reverse("order-pay", args=[order.id]))
    assert response.status_code == 409


def test_un_tiers_ne_voit_pas_la_commande(auth_client, client_user, service):
    """Une commande n'est visible que par ses participants (404 sinon)."""
    from .factories import ClientFactory

    order = OrderFactory(buyer=client_user, service=service)
    stranger = ClientFactory()
    client = auth_client(stranger)
    response = client.get(reverse("order-detail", args=[order.id]))
    # L'objet est hors du queryset du tiers -> 404.
    assert response.status_code == 404
