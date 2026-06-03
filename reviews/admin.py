"""Admin Django de l'app `reviews`."""

from django.contrib import admin

from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["id", "service", "author", "rating", "created_at"]
    list_filter = ["rating", "created_at"]
    search_fields = ["service__title", "author__email", "comment"]
    readonly_fields = ["order", "service", "author", "created_at"]
    date_hierarchy = "created_at"
