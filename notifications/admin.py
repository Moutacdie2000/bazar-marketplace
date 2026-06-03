"""Admin Django de l'app `notifications`."""

from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["id", "recipient", "verb", "title", "is_read", "created_at"]
    list_filter = ["is_read", "verb", "created_at"]
    search_fields = ["recipient__email", "title", "body"]
    readonly_fields = ["created_at"]
    date_hierarchy = "created_at"
