"""Fixtures pytest partagées pour la suite de tests Bazar."""

import pytest
from rest_framework.test import APIClient

from .factories import (
    CategoryFactory,
    ClientFactory,
    ProviderFactory,
    ServiceFactory,
)


@pytest.fixture
def api_client() -> APIClient:
    """Client d'API DRF non authentifié."""
    return APIClient()


@pytest.fixture
def provider(db):
    """Un prestataire."""
    return ProviderFactory()


@pytest.fixture
def other_provider(db):
    """Un second prestataire (tests de permissions)."""
    return ProviderFactory()


@pytest.fixture
def client_user(db):
    """Un client."""
    return ClientFactory()


@pytest.fixture
def category(db):
    """Une catégorie."""
    return CategoryFactory(name="Développement web")


@pytest.fixture
def service(db, provider, category):
    """Un service appartenant à `provider`."""
    return ServiceFactory(provider=provider, category=category)


@pytest.fixture
def auth_client(api_client):
    """Fabrique : renvoie un client d'API authentifié pour un utilisateur."""

    def _make(user) -> APIClient:
        api_client.force_authenticate(user=user)
        return api_client

    return _make
