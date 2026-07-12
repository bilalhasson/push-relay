from pathlib import Path

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .authentication import SendKeyAuthentication
from .models import ApiKey, App, Subscription
from .serializers import (
    GenerateKeyResponse,
    SendResponse,
    SendSerializer,
    SubscriptionCreatedResponse,
    SubscriptionSerializer,
    VapidPublicKeyResponse,
)
from .services import send_to_label
from .tasks import send_notification
from .throttles import KeyGenThrottle


def index(request):
    """The demo/subscribe page (frozen Phase D design)."""
    return render(request, "index.html")


def keys_page(request):
    """Self-serve demo: generate a key, subscribe this browser to it, then try the docs."""
    return render(request, "keys.html")


def docs_page(request):
    """Custom interactive API reference (cobalt design system, live Try-it + code snippets)."""
    return render(request, "docs.html")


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


def manifest(request):
    """Serve the web app manifest with the correct MIME type (installable PWA)."""
    path = Path(settings.BASE_DIR) / "static" / "manifest.webmanifest"
    return HttpResponse(path.read_text(encoding="utf-8"), content_type="application/manifest+json")


@extend_schema(
    summary="Get the VAPID public key",
    description="Public applicationServerKey the browser passes to `pushManager.subscribe()`.",
    responses={200: VapidPublicKeyResponse},
    examples=[
        OpenApiExample(
            "VAPID public key",
            value={"publicKey": "BJ2xr8...T3s0="},
            response_only=True,
        )
    ],
)
@api_view(["GET"])
def vapid_public_key(request):
    """The only VAPID key the client ever sees (applicationServerKey)."""
    return Response({"publicKey": settings.VAPID_PUBLIC_KEY})


@extend_schema(
    methods=["POST"],
    summary="Save a browser subscription",
    description="Upsert a browser PushSubscription. Pass a demo `key` to bind it to that key.",
    request=SubscriptionSerializer,
    responses={201: SubscriptionCreatedResponse},
    examples=[
        OpenApiExample(
            "Subscribe with a demo key",
            value={
                "label": "demo-8f2c1a",
                "key": "prk_8f2c1a9dK3nQ7vRtY0wZ_bXeH2mLpS4uJ6oN1cA5gE",
                "subscription": {
                    "endpoint": "https://fcm.googleapis.com/fcm/send/eXaMpLe123",
                    "expirationTime": None,
                    "keys": {"p256dh": "BNcRd...9kQ", "auth": "k9xY...2fA"},
                },
            },
            request_only=True,
        ),
        OpenApiExample(
            "Saved",
            value={"id": 42, "label": "demo-8f2c1a"},
            response_only=True,
            status_codes=["201"],
        ),
    ],
)
@extend_schema(
    methods=["DELETE"],
    summary="Remove a browser subscription (unsubscribe)",
    description="Idempotent: removing an unknown or already-removed endpoint still returns 204.",
    parameters=[
        OpenApiParameter(
            name="endpoint",
            location=OpenApiParameter.QUERY,
            required=True,
            description="The PushSubscription endpoint to remove.",
            examples=[
                OpenApiExample(
                    "FCM endpoint",
                    value="https://fcm.googleapis.com/fcm/send/eXaMpLe123",
                )
            ],
        )
    ],
    responses={204: None},
)
@api_view(["POST", "DELETE"])
def subscriptions(request):
    """Save (upsert) a browser PushSubscription, or remove one (unsubscribe)."""
    if request.method == "DELETE":
        # Endpoint comes in as a query param (idiomatic for DELETE); tolerate a JSON body too.
        endpoint = request.query_params.get("endpoint") or (request.data or {}).get("endpoint")
        if not endpoint:
            return Response({"detail": "endpoint is required"}, status=400)
        # Idempotent: removing an unknown/already-removed endpoint still returns 204.
        Subscription.objects.filter(endpoint=endpoint).delete()
        return Response(status=204)

    serializer = SubscriptionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    obj = serializer.save()
    return Response({"id": obj.id, "label": obj.label}, status=201)


@extend_schema(
    summary="Generate a self-serve demo key",
    description="Mints a namespaced, ephemeral demo key. The raw key is returned once, here only.",
    request=None,
    responses={201: GenerateKeyResponse},
    examples=[
        OpenApiExample(
            "New demo key",
            value={
                "key": "prk_8f2c1a9dK3nQ7vRtY0wZ_bXeH2mLpS4uJ6oN1cA5gE",
                "prefix": "prk_8f2c1a9d",
                "label": "demo-8f2c1a",
                "expires_at": "2026-07-11T09:00:00Z",
            },
            response_only=True,
            status_codes=["201"],
        )
    ],
)
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([KeyGenThrottle])
def generate_key(request):
    """Self-serve: mint a namespaced, ephemeral demo key. Raw key returned once here."""
    key, raw = ApiKey.generate()
    return Response(
        {"key": raw, "prefix": key.prefix, "label": key.label, "expires_at": key.expires_at},
        status=201,
    )


@extend_schema(
    summary="Send a notification",
    description=(
        "Deliver a notification to every subscription for a label. Send now, or schedule with "
        "`send_at` / `delay_seconds`. Authorize with your demo key (or the owner key)."
    ),
    request=SendSerializer,
    responses={202: SendResponse},
    examples=[
        OpenApiExample(
            "Send now",
            value={
                "label": "demo-8f2c1a",
                "notification": {
                    "title": "Deploy finished",
                    "body": "web @ v1.4.2 is live",
                    "url": "https://example.com/deploys/1421",
                    "icon": "/static/icon-192.png",
                    "badge": "/static/badge-72.png",
                    "image": "/static/og.png",
                    "tag": "deploys",
                    "actions": [
                        {"action": "view", "title": "View deploy"},
                        {"action": "logs", "title": "Logs"},
                    ],
                    "actionUrls": {
                        "view": "https://example.com/deploys/1421",
                        "logs": "https://example.com/deploys/1421/logs",
                    },
                    "badgeCount": 3,
                },
                "ttl": 3600,
                "urgency": "high",
            },
            request_only=True,
        ),
        OpenApiExample(
            "Schedule in 5 minutes",
            value={
                "label": "demo-8f2c1a",
                "notification": {"title": "Reminder", "body": "Stand-up in 5 minutes"},
                "delay_seconds": 300,
            },
            request_only=True,
        ),
        OpenApiExample(
            "Immediate result",
            value={"sent": 2, "removed": 0, "failed": 0},
            response_only=True,
            status_codes=["202"],
        ),
        OpenApiExample(
            "Scheduled acknowledgement",
            value={"scheduled": True},
            response_only=True,
            status_codes=["202"],
        ),
    ],
)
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

    # Owner static key → request.auth is None (unrestricted). A demo ApiKey or a registered App in
    # request.auth scopes the send to that principal's own subscriptions.
    api_key = request.auth if isinstance(request.auth, ApiKey) else None
    app = request.auth if isinstance(request.auth, App) else None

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
            api_key_id=api_key.id if api_key else None,
            app_id=app.id if app else None,
        )
        return Response({"scheduled": True}, status=202)

    result = send_to_label(
        data["label"],
        data["notification"],
        ttl=data.get("ttl"),
        urgency=data.get("urgency"),
        api_key=api_key,
        app=app,
    )
    return Response(result, status=202)
