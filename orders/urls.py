"""Routes de l'app `orders`."""

from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import OrderViewSet, stripe_webhook

router = DefaultRouter()
router.register("orders", OrderViewSet, basename="order")

urlpatterns = [
    path("payments/stripe/webhook/", stripe_webhook, name="stripe-webhook"),
    *router.urls,
]
