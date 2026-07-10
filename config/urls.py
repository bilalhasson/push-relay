from django.contrib import admin
from django.urls import path

from core import views

urlpatterns = [
    path("", views.index, name="index"),
    path("healthz", views.healthz, name="healthz"),
    # Served at the origin root so the Service Worker's scope covers the whole site.
    path("sw.js", views.service_worker, name="service_worker"),
    path("admin/", admin.site.urls),
    # --- API v1 ---
    path("api/v1/vapid-public-key", views.vapid_public_key, name="vapid_public_key"),
    path("api/v1/subscriptions", views.subscriptions, name="subscriptions"),
    path("api/v1/send", views.send, name="send"),
]
