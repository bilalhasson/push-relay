from django.urls import path

from core import views

urlpatterns = [
    path("", views.index, name="index"),
    path("healthz", views.healthz, name="healthz"),
    # Served at the origin root so the Service Worker's scope covers the whole site.
    path("sw.js", views.service_worker, name="service_worker"),
]
