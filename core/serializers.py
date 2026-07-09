from rest_framework import serializers

from .models import Subscription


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
