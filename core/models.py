from django.db import models


class Subscription(models.Model):
    """A single browser's Web Push subscription, tied to a subscriber label."""

    label = models.CharField(max_length=100, db_index=True)
    endpoint = models.URLField(max_length=500, unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.label} <{self.endpoint[:40]}…>"

    def as_subscription_info(self) -> dict:
        """Shape pywebpush expects."""
        return {"endpoint": self.endpoint, "keys": {"p256dh": self.p256dh, "auth": self.auth}}
