import hashlib
import secrets
from datetime import timedelta

from django.db import models
from django.utils import timezone

KEY_PREFIX = "prk_"  # self-serve demo keys
APP_PK_PREFIX = "ppk_"  # per-app publishable key (browser-safe, register-only)
APP_SK_PREFIX = "psk_"  # per-app secret key (backend-only, send)


def sha256_hex(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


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


class App(models.Model):
    """A registered external app (Phase 10) — the durable, two-tier alternative to demo keys.

    A **publishable** key (``ppk_…``, safe in the browser) can only *register* subscriptions for
    this app, from an allow-listed origin. A **secret** key (``psk_…``, backend only, stored as a
    hash) can *send*, scoped to this app's own subscriptions. Non-expiring; revoke via ``active``.
    Provisioned by the owner (Django admin / ``create_app``).
    """

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=50, unique=True)  # namespace
    publishable_key = models.CharField(max_length=64, unique=True, db_index=True)  # ppk_… (public)
    secret_key_hash = models.CharField(max_length=64, unique=True)  # sha256 of psk_…
    secret_prefix = models.CharField(max_length=16)  # visible id, e.g. "psk_8f2c1a9d"
    allowed_origins = models.JSONField(default=list, blank=True)  # ["https://app.example.com"]
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.slug})"

    @classmethod
    def generate(cls, name: str, slug: str, allowed_origins: list | None = None):
        """Create an app + its key pair. Returns (app, secret_raw). The secret is only here."""
        publishable = APP_PK_PREFIX + secrets.token_urlsafe(24)
        secret = APP_SK_PREFIX + secrets.token_urlsafe(32)
        app = cls.objects.create(
            name=name,
            slug=slug,
            publishable_key=publishable,
            secret_key_hash=sha256_hex(secret),
            secret_prefix=secret[:12],
            # Store origins without trailing slashes — an Origin header never has one.
            allowed_origins=[o.rstrip("/") for o in (allowed_origins or [])],
        )
        return app, secret

    @classmethod
    def resolve_secret(cls, raw: str):
        """Return the active App for a raw secret key (`psk_…`), or None."""
        if not raw or not raw.startswith(APP_SK_PREFIX):
            return None
        return cls.objects.filter(secret_key_hash=sha256_hex(raw), active=True).first()

    @classmethod
    def resolve_publishable(cls, key: str):
        """Return the active App for a publishable key (`ppk_…`), or None."""
        if not key or not key.startswith(APP_PK_PREFIX):
            return None
        return cls.objects.filter(publishable_key=key, active=True).first()

    def origin_allowed(self, origin: str | None) -> bool:
        return bool(origin) and any(origin == o.rstrip("/") for o in (self.allowed_origins or []))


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
    # Non-null for subscriptions registered by a Phase-10 App (via its publishable key): the app
    # that owns them and may send to them. Owner + demo subscriptions leave this null.
    app = models.ForeignKey(
        "App", null=True, blank=True, on_delete=models.CASCADE, related_name="subscriptions"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.label} <{self.endpoint[:40]}…>"

    def as_subscription_info(self) -> dict:
        """Shape pywebpush expects."""
        return {"endpoint": self.endpoint, "keys": {"p256dh": self.p256dh, "auth": self.auth}}
