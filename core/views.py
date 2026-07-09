from pathlib import Path

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render


def index(request):
    """The demo/subscribe page (frozen Phase D design)."""
    return render(request, "index.html")


def healthz(request):
    """Liveness probe."""
    return JsonResponse({"status": "ok"})


def service_worker(request):
    """Serve the Service Worker from the origin root with a root scope.

    Web Push requires the SW to be same-origin with the page; serving it at
    ``/sw.js`` (rather than under ``/static/``) lets its scope cover the whole site.
    """
    path = Path(settings.BASE_DIR) / "static" / "sw.js"
    response = HttpResponse(path.read_text(encoding="utf-8"), content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response
