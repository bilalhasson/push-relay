from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import APP_PK_PREFIX, ApiKey, App, Subscription

# --- Documentation-only schemas -------------------------------------------------------------
# The wire payloads below are validated as free-form dicts at runtime (so every field the
# browser / caller sends passes straight through to the push payload), but we describe their
# real shape to Swagger via `extend_schema_field` so the docs render a proper nested schema.


class NotificationSchema(serializers.Serializer):
    """The Web Notification shown to the subscriber."""

    title = serializers.CharField(help_text="Required. Bold heading of the notification.")
    body = serializers.CharField(required=False, help_text="Supporting line under the title.")
    url = serializers.URLField(required=False, help_text="Opened when the notification is clicked.")
    icon = serializers.URLField(required=False, help_text="Large icon (typically 192×192).")
    badge = serializers.URLField(required=False, help_text="Monochrome status-bar badge.")
    image = serializers.URLField(required=False, help_text="Hero image shown in the body.")
    tag = serializers.CharField(required=False, help_text="Coalesces notifications sharing a tag.")
    actions = serializers.ListField(
        child=serializers.DictField(),
        required=False,
        help_text="Up to two action buttons: [{action, title, icon?}].",
    )
    actionUrls = serializers.DictField(
        required=False,
        help_text="Per-action click targets, {action: url}. Falls back to url for the body click.",
    )
    badgeCount = serializers.IntegerField(
        required=False,
        min_value=0,
        help_text="App-icon badge number on installed PWAs (Android/desktop, iOS 16.4+); 0 clears.",
    )


class PushKeysSchema(serializers.Serializer):
    p256dh = serializers.CharField(help_text="Client public key (base64url).")
    auth = serializers.CharField(help_text="Client auth secret (base64url).")


class PushSubscriptionSchema(serializers.Serializer):
    """The raw PushSubscription JSON from the browser's `pushManager.subscribe()`."""

    endpoint = serializers.URLField()
    expirationTime = serializers.IntegerField(allow_null=True, required=False)
    keys = PushKeysSchema()


@extend_schema_field(NotificationSchema)
class NotificationField(serializers.DictField):
    """A dict at runtime (pass-through), documented as a Notification in the schema."""


@extend_schema_field(PushSubscriptionSchema)
class PushSubscriptionField(serializers.DictField):
    """A dict at runtime (pass-through), documented as a PushSubscription in the schema."""


# --- Request serializers --------------------------------------------------------------------


class SendSerializer(serializers.Serializer):
    """Validates a send request to POST /api/v1/send."""

    label = serializers.CharField(
        max_length=100, help_text="Delivers to every subscription registered under this label."
    )
    notification = NotificationField()
    ttl = serializers.IntegerField(
        required=False, min_value=0, help_text="Seconds the push service should retry delivery."
    )
    urgency = serializers.ChoiceField(choices=["very-low", "low", "normal", "high"], required=False)
    # Scheduling (optional): send later instead of now. Provide at most one.
    send_at = serializers.DateTimeField(
        required=False,
        help_text="Absolute time to send (ISO 8601). Mutually exclusive with delay_seconds.",
    )
    delay_seconds = serializers.IntegerField(
        required=False,
        min_value=1,
        help_text="Send this many seconds from now. Mutually exclusive with send_at.",
    )

    def validate_notification(self, value):
        if not value.get("title"):
            raise serializers.ValidationError("notification.title is required.")
        return value

    def validate(self, attrs):
        if attrs.get("send_at") and attrs.get("delay_seconds"):
            raise serializers.ValidationError("Provide only one of send_at / delay_seconds.")
        return attrs


class SubscriptionSerializer(serializers.Serializer):
    """Validates + upserts a browser PushSubscription posted by the demo page.

    An optional demo `key` binds the subscription to that key and namespaces its label, so a
    self-serve key can later send only to the browsers it subscribed.
    """

    label = serializers.CharField(
        max_length=100, help_text="Overridden by the key's namespace when a demo key is supplied."
    )
    subscription = PushSubscriptionField()
    key = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Optional demo key (`prk_…` from POST /api/v1/keys) or an app publishable key "
        "(`ppk_…`) to bind this subscription to a registered app.",
    )

    def validate_subscription(self, value):
        if not value.get("endpoint"):
            raise serializers.ValidationError("Missing endpoint.")
        keys = value.get("keys") or {}
        if not keys.get("p256dh") or not keys.get("auth"):
            raise serializers.ValidationError("Missing p256dh/auth keys.")
        return value

    def validate(self, attrs):
        raw_key = attrs.get("key")
        attrs["api_key"] = None
        attrs["app"] = None
        if raw_key:
            if raw_key.startswith(APP_PK_PREFIX):
                # App publishable key — bind to the app; the app supplies its own label (e.g. a
                # user id), so we keep it as given.
                app = App.resolve_publishable(raw_key)
                if app is None:
                    raise serializers.ValidationError({"key": "Invalid or inactive app key."})
                attrs["app"] = app
            else:
                # Self-serve demo key — bind + namespace the label to the key.
                api_key = ApiKey.resolve(raw_key)
                if api_key is None:
                    raise serializers.ValidationError({"key": "Invalid or expired key."})
                attrs["api_key"] = api_key
                attrs["label"] = api_key.label
        return attrs

    def save(self) -> Subscription:
        sub = self.validated_data["subscription"]
        obj, _ = Subscription.objects.update_or_create(
            endpoint=sub["endpoint"],
            defaults={
                "label": self.validated_data["label"],
                "p256dh": sub["keys"]["p256dh"],
                "auth": sub["keys"]["auth"],
                "api_key": self.validated_data["api_key"],
                "app": self.validated_data["app"],
            },
        )
        return obj


# --- Response serializers -------------------------------------------------------------------


class VapidPublicKeyResponse(serializers.Serializer):
    publicKey = serializers.CharField(help_text="The applicationServerKey passed to subscribe().")


class SubscriptionCreatedResponse(serializers.Serializer):
    id = serializers.IntegerField()
    label = serializers.CharField()


class GenerateKeyResponse(serializers.Serializer):
    key = serializers.CharField(help_text="The raw key — shown once, never retrievable again.")
    prefix = serializers.CharField(help_text="Public identifier / namespace for this key.")
    label = serializers.CharField()
    expires_at = serializers.DateTimeField(help_text="Key auto-expires (ephemeral demo key).")


class SendResponse(serializers.Serializer):
    """Either an immediate delivery tally or a scheduled acknowledgement."""

    sent = serializers.IntegerField(required=False, help_text="Immediate send: delivered count.")
    removed = serializers.IntegerField(
        required=False, help_text="Immediate send: stale subscriptions pruned (410/404)."
    )
    failed = serializers.IntegerField(
        required=False, help_text="Immediate send: transient failures."
    )
    scheduled = serializers.BooleanField(
        required=False, help_text="True when deferred to the worker."
    )
