from django.contrib import admin

from .models import Subscription


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("label", "endpoint", "created_at")
    search_fields = ("label", "endpoint")
    list_filter = ("label",)
    readonly_fields = ("created_at",)
