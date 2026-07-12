from django.contrib import admin

from .models import ApiKey, App, Subscription


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("label", "endpoint", "api_key", "app", "created_at")
    search_fields = ("label", "endpoint")
    list_filter = ("label", "app")
    readonly_fields = ("created_at",)
    autocomplete_fields = ("api_key", "app")


@admin.register(App)
class AppAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "publishable_key", "secret_prefix", "active", "created_at")
    search_fields = ("name", "slug", "publishable_key")
    list_filter = ("active",)
    # Manage name/slug/allowed_origins/active here; keys are minted via `manage.py create_app`
    # (the secret is shown once there and only stored as a hash).
    readonly_fields = ("publishable_key", "secret_prefix", "secret_key_hash", "created_at")


@admin.register(ApiKey)
class ApiKeyAdmin(admin.ModelAdmin):
    list_display = ("prefix", "label", "active", "created_at", "expires_at")
    search_fields = ("label", "prefix")
    list_filter = ("active",)
    # key_hash is a one-way hash (raw key never stored); shown read-only for reference only.
    readonly_fields = ("prefix", "key_hash", "created_at")
