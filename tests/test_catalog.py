"""Tests du catalogue : création de service, recherche, filtres, permissions."""

import pytest
from django.urls import reverse

from catalog.models import Service

from .factories import ServiceFactory

pytestmark = pytest.mark.django_db


def test_anonyme_peut_lister_les_services(api_client, service):
    """La liste des services est publique."""
    url = reverse("service-list")
    response = api_client.get(url)
    assert response.status_code == 200
    assert response.data["count"] >= 1


def test_prestataire_cree_un_service(auth_client, provider, category):
    """Un prestataire authentifié peut créer un service via l'API."""
    client = auth_client(provider)
    url = reverse("service-list")
    payload = {
        "title": "Développement d'une API Django",
        "description": "API REST complète avec authentification JWT.",
        "price": "750.00",
        "delivery_days": 12,
        "category": category.id,
    }
    response = client.post(url, payload, format="json")
    assert response.status_code == 201, response.data
    # Le prestataire est bien l'utilisateur authentifié.
    assert response.data["provider"] == provider.id
    assert Service.objects.filter(title=payload["title"]).exists()


def test_client_ne_peut_pas_creer_de_service(auth_client, client_user, category):
    """Un utilisateur de rôle « client » ne peut pas créer de service (403)."""
    client = auth_client(client_user)
    url = reverse("service-list")
    payload = {
        "title": "Tentative interdite",
        "description": "Ne devrait pas passer.",
        "price": "10.00",
        "delivery_days": 1,
        "category": category.id,
    }
    response = client.post(url, payload, format="json")
    assert response.status_code == 403


def test_anonyme_ne_peut_pas_creer_de_service(api_client, category):
    """Sans authentification, la création est refusée (401/403)."""
    url = reverse("service-list")
    response = api_client.post(
        url,
        {
            "title": "X",
            "description": "Y",
            "price": "10.00",
            "delivery_days": 1,
            "category": category.id,
        },
        format="json",
    )
    assert response.status_code in (401, 403)


def test_un_prestataire_ne_modifie_pas_le_service_d_un_autre(
    auth_client, service, other_provider
):
    """Permission d'objet : modifier le service d'autrui renvoie 403."""
    client = auth_client(other_provider)
    url = reverse("service-detail", args=[service.id])
    response = client.patch(url, {"price": "1.00"}, format="json")
    assert response.status_code == 403
    service.refresh_from_db()
    assert str(service.price) != "1.00"


def test_proprietaire_peut_modifier_son_service(auth_client, service, provider):
    """Le propriétaire peut modifier son propre service."""
    client = auth_client(provider)
    url = reverse("service-detail", args=[service.id])
    response = client.patch(url, {"price": "199.00"}, format="json")
    assert response.status_code == 200
    service.refresh_from_db()
    assert str(service.price) == "199.00"


def test_filtre_par_prix(api_client, provider, category):
    """Le filtre min_price/max_price restreint correctement les résultats."""
    ServiceFactory(provider=provider, category=category, price="50.00")
    ServiceFactory(provider=provider, category=category, price="500.00")
    url = reverse("service-list")
    response = api_client.get(url, {"max_price": "100"})
    assert response.status_code == 200
    prices = [float(item["price"]) for item in response.data["results"]]
    assert prices  # au moins un résultat
    assert all(p <= 100 for p in prices)


def test_recherche_repli_sqlite(api_client, provider, category):
    """
    Recherche `?search=` : en base SQLite (tests), bascule sur un repli
    `icontains`. On vérifie qu'un terme distinctif remonte le bon service.
    """
    ServiceFactory(
        provider=provider,
        category=category,
        title="Montage vidéo cinématographique",
        description="Montage et étalonnage professionnel.",
    )
    ServiceFactory(
        provider=provider,
        category=category,
        title="Rédaction d'articles",
        description="Articles de blog SEO.",
    )
    url = reverse("service-list")
    response = api_client.get(url, {"search": "vidéo"})
    assert response.status_code == 200
    titles = [item["title"] for item in response.data["results"]]
    assert any("vidéo" in t.lower() for t in titles)
    assert all("Rédaction" not in t for t in titles)
