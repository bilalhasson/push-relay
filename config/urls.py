from django.contrib import admin
from django.urls import path
from drf_spectacular.views import SpectacularAPIView

from core import views

urlpatterns = [
    path("", views.index, name="index"),
    path("keys", views.keys_page, name="keys"),
    path("docs", views.docs_page, name="docs"),
    path("healthz", views.healthz, name="healthz"),
    # Served at the origin root so the Service Worker's scope covers the whole site.
    path("sw.js", views.service_worker, name="service_worker"),
    path("manifest.webmanifest", views.manifest, name="manifest"),
    path("admin/", admin.site.urls),
    # --- API v1 ---
    path("api/v1/vapid-public-key", views.vapid_public_key, name="vapid_public_key"),
    path("api/v1/subscriptions", views.subscriptions, name="subscriptions"),
    path("api/v1/send", views.send, name="send"),
    path("api/v1/keys", views.generate_key, name="generate_key"),
    # --- Machine-readable OpenAPI schema (the interactive docs live at /docs) ---
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
]
