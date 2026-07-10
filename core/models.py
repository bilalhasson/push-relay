import hashlib
import secrets
from datetime import timedelta

from django.db import models
from django.utils import timezone

KEY_PREFIX = "prk_"


class ApiKey(models.Model):
    """A self-serve, namespaced + ephemeral send key (Phase 6).

    The raw key is shown once at creation and never stored — only its SHA-256 hash. A key owns a
    demo `label` (its namespace) and the subscriptions created under it, and can only send to those
    (enforced in the send path). The owner's static PUSH_RELAY_SEND_KEY is separate + unrestricted.
    """

    label = models.CharField(max_length=100, unique=True)
    prefix = models.CharField(max_length=16)  # visible identifier, e.g. "prk_8f2c1a"
    key_hash = models.CharField(max_length=64, unique=True)  # sha256 hex of the raw key
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.prefix}… ({self.label})"

    @staticmethod
    def hash_key(raw: str) -> str:
        return hashlib.sha256(raw.encode()).hexdigest()

    @classmethod
    def generate(cls, ttl_hours: int = 24):
        """Create a key. Returns (instance, raw_key). The raw key is only available here."""
        raw = KEY_PREFIX + secrets.token_urlsafe(32)
        for _ in range(5):
            label = "demo-" + secrets.token_hex(3)
            if not cls.objects.filter(label=label).exists():
                break
        obj = cls.objects.create(
            label=label,
            prefix=raw[:12],
            key_hash=cls.hash_key(raw),
            expires_at=timezone.now() + timedelta(hours=ttl_hours),
        )
        return obj, raw

    @classmethod
    def resolve(cls, raw: str):
        """Return a valid (active + unexpired) ApiKey for a raw key, or None."""
        return cls.objects.filter(
            key_hash=cls.hash_key(raw), active=True, expires_at__gt=timezone.now()
        ).first()

    @classmethod
    def prune_expired(cls) -> int:
        """Delete expired keys (cascades to their subscriptions). Returns count removed."""
        deleted, _ = cls.objects.filter(expires_at__lt=timezone.now()).delete()
        return deleted


class Subscription(models.Model):
    """A single browser's Web Push subscription, tied to a subscriber label."""

    label = models.CharField(max_length=100, db_index=True)
    endpoint = models.URLField(max_length=500, unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    # Non-null for self-serve demo subscriptions: the key that owns (and may send to) this. Owner
    # subscriptions (via the static send key) leave this null.
    api_key = models.ForeignKey(
        ApiKey, null=True, blank=True, on_delete=models.CASCADE, related_name="subscriptions"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.label} <{self.endpoint[:40]}…>"

    def as_subscription_info(self) -> dict:
        """Shape pywebpush expects."""
        return {"endpoint": self.endpoint, "keys": {"p256dh": self.p256dh, "auth": self.auth}}
