from pathlib import Path

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .authentication import SendKeyAuthentication
from .models import Subscription
from .serializers import SendSerializer, SubscriptionSerializer
from .services import send_to_label
from .tasks import send_notification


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


@api_view(["GET"])
def vapid_public_key(request):
    """The only VAPID key the client ever sees (applicationServerKey)."""
    return Response({"publicKey": settings.VAPID_PUBLIC_KEY})


@api_view(["POST", "DELETE"])
def subscriptions(request):
    """Save (upsert) a browser PushSubscription, or remove one (unsubscribe)."""
    if request.method == "DELETE":
        endpoint = (request.data or {}).get("endpoint")
        if not endpoint:
            return Response({"detail": "endpoint is required"}, status=400)
        # Idempotent: removing an unknown/already-removed endpoint still returns 204.
        Subscription.objects.filter(endpoint=endpoint).delete()
        return Response(status=204)

    serializer = SubscriptionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    obj = serializer.save()
    return Response({"id": obj.id, "label": obj.label}, status=201)


@api_view(["POST"])
@authentication_classes([SendKeyAuthentication])
@permission_classes([IsAuthenticated])
def send(request):
    """Authenticated send: deliver a notification to every subscription for a label.

    Other apps call this with ``Authorization: Bearer <PUSH_RELAY_SEND_KEY>``.
    """
    serializer = SendSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    # Scheduled? Defer to the Procrastinate worker. Otherwise send synchronously now.
    schedule = {}
    if data.get("send_at"):
        schedule["schedule_at"] = data["send_at"]
    elif data.get("delay_seconds"):
        schedule["schedule_in"] = {"seconds": data["delay_seconds"]}

    if schedule:
        send_notification.configure(**schedule).defer(
            label=data["label"],
            notification=data["notification"],
            ttl=data.get("ttl"),
            urgency=data.get("urgency"),
        )
        return Response({"scheduled": True}, status=202)

    result = send_to_label(
        data["label"],
        data["notification"],
        ttl=data.get("ttl"),
        urgency=data.get("urgency"),
    )
    return Response(result, status=202)
