"""Admin Django de l'app `orders`."""

from django.contrib import admin

from .models import Order


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "service",
        "buyer",
        "provider",
        "amount",
        "platform_fee",
        "status",
        "payment_status",
        "created_at",
    ]
    list_filter = ["status", "payment_status", "is_demo_payment", "created_at"]
    search_fields = [
        "service__title",
        "buyer__email",
        "provider__email",
        "payment_reference",
    ]
    readonly_fields = [
        "buyer",
        "provider",
        "service",
        "amount",
        "platform_fee",
        "payment_reference",
        "created_at",
        "paid_at",
        "completed_at",
    ]
    date_hierarchy = "created_at"
