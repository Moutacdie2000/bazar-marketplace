"""Fabriques factory_boy pour les tests de Bazar."""

from decimal import Decimal

from django.contrib.auth import get_user_model

import factory

from catalog.models import Category, Service
from orders.models import Order

User = get_user_model()

DEMO_PASSWORD = "test-pass-123"


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"user{n}@example.test")
    full_name = factory.Faker("name", locale="fr_FR")
    role = User.Role.BOTH

    @factory.post_generation
    def password(self, create, extracted, **kwargs):
        if not create:
            return
        self.set_password(extracted or DEMO_PASSWORD)
        self.save()


class ProviderFactory(UserFactory):
    role = User.Role.PROVIDER


class ClientFactory(UserFactory):
    role = User.Role.CLIENT


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category
        django_get_or_create = ("name",)

    name = factory.Sequence(lambda n: f"Catégorie {n}")
    description = factory.Faker("sentence", locale="fr_FR")


class ServiceFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Service

    provider = factory.SubFactory(ProviderFactory)
    category = factory.SubFactory(CategoryFactory)
    title = factory.Sequence(lambda n: f"Service de démonstration {n}")
    description = factory.Faker("paragraph", locale="fr_FR")
    price = factory.LazyFunction(lambda: Decimal("100.00"))
    delivery_days = 7
    is_active = True


class OrderFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Order

    buyer = factory.SubFactory(ClientFactory)
    service = factory.SubFactory(ServiceFactory)
    provider = factory.LazyAttribute(lambda o: o.service.provider)
    amount = factory.LazyAttribute(lambda o: o.service.price)
    platform_fee = factory.LazyAttribute(
        lambda o: (o.service.price * Decimal("0.10")).quantize(Decimal("0.01"))
    )
