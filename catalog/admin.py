"""Admin Django du catalogue."""

from django.contrib import admin

from .models import Category, Service, ServiceImage


class ServiceImageInline(admin.TabularInline):
    model = ServiceImage
    extra = 1
    readonly_fields = ["thumbnail", "created_at"]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "description"]
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ["name"]


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = [
        "title",
        "provider",
        "category",
        "price",
        "delivery_days",
        "is_active",
        "created_at",
    ]
    list_filter = ["is_active", "category", "created_at"]
    search_fields = ["title", "description", "provider__email"]
    autocomplete_fields = ["provider", "category"]
    readonly_fields = ["slug", "created_at", "updated_at"]
    inlines = [ServiceImageInline]
    date_hierarchy = "created_at"


@admin.register(ServiceImage)
class ServiceImageAdmin(admin.ModelAdmin):
    list_display = ["id", "service", "created_at"]
    readonly_fields = ["thumbnail", "created_at"]
