from rest_framework import serializers

from .models import Subscription


class SendSerializer(serializers.Serializer):
    """Validates a send request to POST /api/v1/send."""

    label = serializers.CharField(max_length=100)
    notification = serializers.DictField()
    ttl = serializers.IntegerField(required=False, min_value=0)
    urgency = serializers.ChoiceField(choices=["very-low", "low", "normal", "high"], required=False)
    # Scheduling (optional): send later instead of now. Provide at most one.
    send_at = serializers.DateTimeField(required=False)
    delay_seconds = serializers.IntegerField(required=False, min_value=1)

    def validate_notification(self, value):
        if not value.get("title"):
            raise serializers.ValidationError("notification.title is required.")
        return value

    def validate(self, attrs):
        if attrs.get("send_at") and attrs.get("delay_seconds"):
            raise serializers.ValidationError("Provide only one of send_at / delay_seconds.")
        return attrs


class SubscriptionSerializer(serializers.Serializer):
    """Validates + upserts a browser PushSubscription posted by the demo page."""

    label = serializers.CharField(max_length=100)
    subscription = serializers.DictField()

    def validate_subscription(self, value):
        if not value.get("endpoint"):
            raise serializers.ValidationError("Missing endpoint.")
        keys = value.get("keys") or {}
        if not keys.get("p256dh") or not keys.get("auth"):
            raise serializers.ValidationError("Missing p256dh/auth keys.")
        return value

    def save(self) -> Subscription:
        sub = self.validated_data["subscription"]
        obj, _ = Subscription.objects.update_or_create(
            endpoint=sub["endpoint"],
            defaults={
                "label": self.validated_data["label"],
                "p256dh": sub["keys"]["p256dh"],
                "auth": sub["keys"]["auth"],
            },
        )
        return obj
