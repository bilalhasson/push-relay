import json
import os
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from pywebpush import WebPushException

from core import services
from core.models import ApiKey, App, Subscription


class SkeletonTests(SimpleTestCase):
    def test_healthz_ok(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_index_renders(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "push-relay")

    def test_service_worker_served_at_root_scope(self):
        response = self.client.get("/sw.js")
        self.assertEqual(response.status_code, 200)
        self.assertIn("javascript", response["Content-Type"])
        self.assertEqual(response["Service-Worker-Allowed"], "/")

    def test_service_worker_uses_raster_icon_and_badge(self):
        # Badge must be a raster PNG (Chrome/Android won't render an SVG badge).
        sw = self.client.get("/sw.js").content.decode()
        self.assertIn("/static/icon-192.png", sw)
        self.assertIn("/static/badge-72.png", sw)
        self.assertNotIn('badge: data.badge || "/static/favicon.svg"', sw)

    def test_notification_icon_assets_exist(self):
        base = Path(settings.BASE_DIR) / "static"
        for asset in ("icon-192.png", "badge-72.png"):
            self.assertTrue((base / asset).is_file(), f"missing static/{asset}")

    def test_service_worker_sets_app_badge(self):
        sw = self.client.get("/sw.js").content.decode()
        self.assertIn("setAppBadge", sw)
        self.assertIn("clearAppBadge", sw)

    def test_manifest_served_with_correct_type(self):
        response = self.client.get("/manifest.webmanifest")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        data = json.loads(response.content)
        self.assertEqual(data["name"], "Push Relay")
        self.assertEqual(data["display"], "standalone")
        purposes = {icon["purpose"] for icon in data["icons"]}
        self.assertIn("maskable", purposes)

    def test_pwa_icon_assets_exist(self):
        base = Path(settings.BASE_DIR) / "static"
        for asset in ("icon-512.png", "icon-maskable-512.png", "manifest.webmanifest"):
            self.assertTrue((base / asset).is_file(), f"missing static/{asset}")

    def test_keys_page_renders(self):
        response = self.client.get("/keys")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Generate demo key")

    def test_openapi_schema_available(self):
        response = self.client.get("/api/v1/schema/")
        self.assertEqual(response.status_code, 200)

    def test_docs_page_renders(self):
        response = self.client.get("/docs")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Push Relay API")
        self.assertContains(response, "/api/v1/send")


class VapidKeyTests(TestCase):
    @override_settings(VAPID_PUBLIC_KEY="test-public-key")
    def test_returns_public_key_only(self):
        response = self.client.get("/api/v1/vapid-public-key")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["publicKey"], "test-public-key")


class SubscriptionApiTests(TestCase):
    def _payload(self, endpoint="https://push.example/abc"):
        return {
            "label": "bilal",
            "subscription": {"endpoint": endpoint, "keys": {"p256dh": "p256", "auth": "authkey"}},
        }

    def test_create(self):
        response = self.client.post(
            "/api/v1/subscriptions", data=self._payload(), content_type="application/json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Subscription.objects.count(), 1)

    def test_upsert_on_same_endpoint(self):
        self.client.post(
            "/api/v1/subscriptions", data=self._payload(), content_type="application/json"
        )
        self.client.post(
            "/api/v1/subscriptions", data=self._payload(), content_type="application/json"
        )
        self.assertEqual(Subscription.objects.count(), 1)

    def test_invalid_missing_keys(self):
        bad = {"label": "bilal", "subscription": {"endpoint": "https://push.example/x"}}
        response = self.client.post(
            "/api/v1/subscriptions", data=bad, content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    def test_delete_unsubscribes(self):
        self.client.post(
            "/api/v1/subscriptions", data=self._payload(), content_type="application/json"
        )
        response = self.client.delete(
            "/api/v1/subscriptions?endpoint=https%3A%2F%2Fpush.example%2Fabc"
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(Subscription.objects.count(), 0)

    def test_delete_accepts_body_endpoint_fallback(self):
        self.client.post(
            "/api/v1/subscriptions", data=self._payload(), content_type="application/json"
        )
        response = self.client.delete(
            "/api/v1/subscriptions",
            data={"endpoint": "https://push.example/abc"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(Subscription.objects.count(), 0)

    def test_delete_requires_endpoint(self):
        response = self.client.delete(
            "/api/v1/subscriptions", data={}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    def test_delete_unknown_is_idempotent(self):
        response = self.client.delete(
            "/api/v1/subscriptions",
            data={"endpoint": "https://push.example/never-existed"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 204)

    def test_multiple_devices_per_label(self):
        self.client.post(
            "/api/v1/subscriptions",
            data=self._payload("https://push.example/device-a"),
            content_type="application/json",
        )
        self.client.post(
            "/api/v1/subscriptions",
            data=self._payload("https://push.example/device-b"),
            content_type="application/json",
        )
        self.assertEqual(Subscription.objects.filter(label="bilal").count(), 2)

    def test_subscribe_with_key_ties_and_namespaces(self):
        key, raw = ApiKey.generate()
        response = self.client.post(
            "/api/v1/subscriptions",
            data={
                "label": "whatever",
                "subscription": {
                    "endpoint": "https://push.example/k",
                    "keys": {"p256dh": "p", "auth": "a"},
                },
                "key": raw,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        sub = Subscription.objects.get(endpoint="https://push.example/k")
        self.assertEqual(sub.api_key_id, key.id)
        self.assertEqual(sub.label, key.label)  # namespaced to the key, not "whatever"

    def test_subscribe_with_invalid_key_is_400(self):
        response = self.client.post(
            "/api/v1/subscriptions",
            data={
                "label": "x",
                "subscription": {
                    "endpoint": "https://push.example/z",
                    "keys": {"p256dh": "p", "auth": "a"},
                },
                "key": "prk_bogus",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)


class SendServiceTests(TestCase):
    def setUp(self):
        self.sub = Subscription.objects.create(
            label="bilal", endpoint="https://push.example/abc", p256dh="p256", auth="authkey"
        )

    @patch("core.services.webpush")
    def test_send_ok(self, mock_webpush):
        counts = services.send_to_label("bilal", {"title": "t", "body": "b"})
        self.assertEqual(counts, {"sent": 1, "removed": 0, "failed": 0})
        mock_webpush.assert_called_once()

    @patch("core.services.webpush")
    def test_410_deletes_subscription(self, mock_webpush):
        fake_response = type("R", (), {"status_code": 410})()
        mock_webpush.side_effect = WebPushException("gone", response=fake_response)
        counts = services.send_to_label("bilal", {"title": "t", "body": "b"})
        self.assertEqual(counts["removed"], 1)
        self.assertFalse(Subscription.objects.filter(pk=self.sub.pk).exists())

    @patch("core.services.webpush")
    def test_forwards_rich_payload_and_transport(self, mock_webpush):
        services.send_to_label(
            "bilal",
            {
                "title": "t",
                "body": "b",
                "url": "/go",
                "icon": "/i.png",
                "badge": "/b.png",
                "image": "/hero.png",
                "actions": [{"action": "view", "title": "View"}],
                "actionUrls": {"view": "/go/view"},
                "badgeCount": 3,
            },
            ttl=120,
            urgency="high",
        )
        _, kwargs = mock_webpush.call_args
        data = json.loads(kwargs["data"])
        self.assertEqual(data["url"], "/go")
        # icon / badge / image are forwarded verbatim for the Service Worker to render.
        self.assertEqual(data["icon"], "/i.png")
        self.assertEqual(data["badge"], "/b.png")
        self.assertEqual(data["image"], "/hero.png")
        # actions + per-action click targets pass through for notificationclick to route.
        self.assertEqual(data["actions"], [{"action": "view", "title": "View"}])
        self.assertEqual(data["actionUrls"], {"view": "/go/view"})
        # badgeCount passes through for the SW's setAppBadge (installed PWAs).
        self.assertEqual(data["badgeCount"], 3)
        self.assertEqual(kwargs["ttl"], 120)
        self.assertEqual(kwargs["headers"], {"Urgency": "high"})


@override_settings(PUSH_RELAY_SEND_KEY="test-send-key")
class SendApiTests(TestCase):
    def _body(self):
        return {"label": "bilal", "notification": {"title": "Hi", "body": "there"}}

    def test_requires_key(self):
        r = self.client.post("/api/v1/send", data=self._body(), content_type="application/json")
        self.assertEqual(r.status_code, 401)

    def test_rejects_wrong_key(self):
        r = self.client.post(
            "/api/v1/send",
            data=self._body(),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer wrong",
        )
        self.assertEqual(r.status_code, 401)

    @patch("core.services.webpush")
    def test_valid_key_sends(self, mock_webpush):
        Subscription.objects.create(
            label="bilal", endpoint="https://push.example/s", p256dh="p", auth="a"
        )
        r = self.client.post(
            "/api/v1/send",
            data={
                "label": "bilal",
                "notification": {"title": "Hi", "body": "b"},
                "urgency": "high",
            },
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer test-send-key",
        )
        self.assertEqual(r.status_code, 202)
        self.assertEqual(r.json()["sent"], 1)
        mock_webpush.assert_called_once()

    def test_valid_key_invalid_payload(self):
        r = self.client.post(
            "/api/v1/send",
            data={"label": "bilal", "notification": {"body": "no title"}},
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer test-send-key",
        )
        self.assertEqual(r.status_code, 400)

    @patch("core.views.send_notification")
    def test_scheduled_send_defers(self, mock_task):
        r = self.client.post(
            "/api/v1/send",
            data={
                "label": "bilal",
                "notification": {"title": "later"},
                "delay_seconds": 60,
            },
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer test-send-key",
        )
        self.assertEqual(r.status_code, 202)
        self.assertTrue(r.json()["scheduled"])
        mock_task.configure.assert_called_once_with(schedule_in={"seconds": 60})
        mock_task.configure.return_value.defer.assert_called_once()

    def test_rejects_both_schedule_fields(self):
        r = self.client.post(
            "/api/v1/send",
            data={
                "label": "bilal",
                "notification": {"title": "x"},
                "send_at": "2030-01-01T00:00:00Z",
                "delay_seconds": 60,
            },
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer test-send-key",
        )
        self.assertEqual(r.status_code, 400)

    def test_expired_demo_key_is_401(self):
        key, raw = ApiKey.generate()
        key.expires_at = timezone.now() - timedelta(hours=1)
        key.save()
        r = self.client.post(
            "/api/v1/send",
            data=self._body(),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {raw}",
        )
        self.assertEqual(r.status_code, 401)

    @patch("core.services.webpush")
    def test_demo_key_reaches_only_its_own_subs(self, mock_webpush):
        key, raw = ApiKey.generate()
        # An owner subscription under "bilal" (no key) + a demo sub owned by the key.
        Subscription.objects.create(
            label="bilal", endpoint="https://push.example/owner", p256dh="p", auth="a"
        )
        Subscription.objects.create(
            label=key.label, endpoint="https://push.example/demo", p256dh="p", auth="a", api_key=key
        )
        # Demo key → its own label: reaches its one sub.
        own = self.client.post(
            "/api/v1/send",
            data={"label": key.label, "notification": {"title": "hi"}},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {raw}",
        )
        self.assertEqual(own.status_code, 202)
        self.assertEqual(own.json()["sent"], 1)
        # Demo key → the owner's "bilal" label: scoped out, reaches nobody.
        other = self.client.post(
            "/api/v1/send",
            data={"label": "bilal", "notification": {"title": "hi"}},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {raw}",
        )
        self.assertEqual(other.status_code, 202)
        self.assertEqual(other.json()["sent"], 0)


class AppModelTests(TestCase):
    def test_generate_returns_pair_and_stores_secret_hashed(self):
        app, secret = App.generate("Acme Web", "acme", ["https://app.example.com"])
        self.assertTrue(app.publishable_key.startswith("ppk_"))
        self.assertTrue(secret.startswith("psk_"))
        # secret is stored only as a hash, never in plaintext
        self.assertNotEqual(app.secret_key_hash, secret)
        self.assertNotIn(secret, (app.publishable_key, app.secret_prefix))
        self.assertEqual(App.resolve_secret(secret), app)
        self.assertEqual(App.resolve_publishable(app.publishable_key), app)
        self.assertTrue(app.origin_allowed("https://app.example.com"))
        self.assertFalse(app.origin_allowed("https://evil.example.com"))
        self.assertFalse(app.origin_allowed(None))

    def test_resolve_rejects_wrong_prefix_and_inactive(self):
        app, secret = App.generate("Acme", "acme")
        self.assertIsNone(App.resolve_secret(app.publishable_key))  # publishable is not a secret
        self.assertIsNone(App.resolve_publishable(secret))  # secret is not publishable
        app.active = False
        app.save()
        self.assertIsNone(App.resolve_secret(secret))
        self.assertIsNone(App.resolve_publishable(app.publishable_key))


@override_settings(PUSH_RELAY_SEND_KEY="test-send-key")
class AppSendApiTests(TestCase):
    @patch("core.services.webpush")
    def test_app_secret_reaches_only_its_own_subs(self, mock_webpush):
        app_a, secret_a = App.generate("A", "a")
        app_b, _ = App.generate("B", "b")
        # Same label "u1" under app A and app B, plus an owner sub under "bilal".
        Subscription.objects.create(
            label="u1", endpoint="https://push.example/a", p256dh="p", auth="a", app=app_a
        )
        Subscription.objects.create(
            label="u1", endpoint="https://push.example/b", p256dh="p", auth="a", app=app_b
        )
        Subscription.objects.create(
            label="bilal", endpoint="https://push.example/owner", p256dh="p", auth="a"
        )
        own = self.client.post(
            "/api/v1/send",
            data={"label": "u1", "notification": {"title": "hi"}},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {secret_a}",
        )
        self.assertEqual(own.status_code, 202)
        self.assertEqual(own.json()["sent"], 1)  # only app A's "u1", not app B's
        # App A's secret cannot reach the owner's "bilal" label.
        other = self.client.post(
            "/api/v1/send",
            data={"label": "bilal", "notification": {"title": "hi"}},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {secret_a}",
        )
        self.assertEqual(other.json()["sent"], 0)

    def _sub_payload(self, key, label="u1", endpoint="https://push.example/x"):
        return {
            "label": label,
            "key": key,
            "subscription": {"endpoint": endpoint, "keys": {"p256dh": "p", "auth": "a"}},
        }

    def test_register_with_publishable_key_binds_app_and_keeps_label(self):
        app, _ = App.generate("A", "a")
        r = self.client.post(
            "/api/v1/subscriptions",
            data=self._sub_payload(app.publishable_key),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)
        sub = Subscription.objects.get(endpoint="https://push.example/x")
        self.assertEqual(sub.app, app)
        self.assertEqual(sub.label, "u1")  # app-defined label kept (not namespaced)

    def test_register_with_bad_publishable_key_is_400(self):
        r = self.client.post(
            "/api/v1/subscriptions",
            data=self._sub_payload("ppk_nope"),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 400)


class CreateAppCommandTests(TestCase):
    def test_creates_app_and_prints_keys_once(self):
        out = StringIO()
        call_command(
            "create_app",
            "Acme Web",
            "--slug",
            "acme",
            "--origin",
            "https://app.example.com",
            stdout=out,
        )
        text = out.getvalue()
        app = App.objects.get(slug="acme")
        self.assertEqual(app.allowed_origins, ["https://app.example.com"])
        self.assertIn(app.publishable_key, text)
        self.assertIn("psk_", text)  # the secret is surfaced once here

    def test_strips_trailing_slash_from_origin(self):
        call_command(
            "create_app",
            "Slash",
            "--slug",
            "slash",
            "--origin",
            "https://x.example.com/",
            stdout=StringIO(),
        )
        self.assertEqual(App.objects.get(slug="slash").allowed_origins, ["https://x.example.com"])


class AppCorsTests(TestCase):
    ALLOWED = "https://app.example.com"
    DISALLOWED = "https://evil.example.com"

    def setUp(self):
        self.app, _ = App.generate("A", "a", [self.ALLOWED])

    def test_preflight_from_allowed_origin_echoes_it(self):
        r = self.client.options("/api/v1/subscriptions", HTTP_ORIGIN=self.ALLOWED)
        self.assertEqual(r.status_code, 204)
        self.assertEqual(r["Access-Control-Allow-Origin"], self.ALLOWED)
        self.assertIn("POST", r["Access-Control-Allow-Methods"])

    def test_preflight_from_disallowed_origin_gets_no_cors(self):
        r = self.client.options("/api/v1/subscriptions", HTTP_ORIGIN=self.DISALLOWED)
        self.assertNotIn("Access-Control-Allow-Origin", r)

    def test_actual_request_from_allowed_origin_gets_header(self):
        r = self.client.post(
            "/api/v1/subscriptions",
            data={
                "label": "u1",
                "key": self.app.publishable_key,
                "subscription": {
                    "endpoint": "https://push.example/c",
                    "keys": {"p256dh": "p", "auth": "a"},
                },
            },
            content_type="application/json",
            HTTP_ORIGIN=self.ALLOWED,
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r["Access-Control-Allow-Origin"], self.ALLOWED)

    def test_vapid_key_from_allowed_origin_gets_header(self):
        r = self.client.get("/api/v1/vapid-public-key", HTTP_ORIGIN=self.ALLOWED)
        self.assertEqual(r["Access-Control-Allow-Origin"], self.ALLOWED)

    def test_no_origin_means_no_cors_headers_but_still_works(self):
        # Mode B (backend relay) sends no Origin — unaffected.
        r = self.client.get("/api/v1/vapid-public-key")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("Access-Control-Allow-Origin", r)

    def test_trailing_slash_in_stored_origin_still_matches(self):
        # An allow-list entry may carry a trailing slash (e.g. typed into admin); an Origin header
        # never does. The comparison must still match.
        app, _ = App.generate("B", "b")
        app.allowed_origins = ["https://slash.example.com/"]
        app.save()
        r = self.client.options("/api/v1/subscriptions", HTTP_ORIGIN="https://slash.example.com")
        self.assertEqual(r["Access-Control-Allow-Origin"], "https://slash.example.com")


class ApiKeyModelTests(TestCase):
    def test_generate_returns_raw_and_stores_only_hash(self):
        obj, raw = ApiKey.generate()
        self.assertTrue(raw.startswith("prk_"))
        self.assertTrue(obj.label.startswith("demo-"))
        self.assertEqual(obj.key_hash, ApiKey.hash_key(raw))
        self.assertNotIn(raw, (obj.key_hash, obj.prefix))  # raw not stored
        self.assertEqual(ApiKey.resolve(raw), obj)

    def test_resolve_rejects_expired_or_inactive(self):
        obj, raw = ApiKey.generate()
        obj.expires_at = timezone.now() - timedelta(hours=1)
        obj.save()
        self.assertIsNone(ApiKey.resolve(raw))
        obj.expires_at = timezone.now() + timedelta(hours=1)
        obj.active = False
        obj.save()
        self.assertIsNone(ApiKey.resolve(raw))

    def test_prune_expired_cascades_to_subscriptions(self):
        expired, _ = ApiKey.generate()
        expired.expires_at = timezone.now() - timedelta(hours=1)
        expired.save()
        Subscription.objects.create(
            label=expired.label,
            endpoint="https://push.example/e",
            p256dh="p",
            auth="a",
            api_key=expired,
        )
        valid, _ = ApiKey.generate()
        removed = ApiKey.prune_expired()
        self.assertGreaterEqual(removed, 1)
        self.assertFalse(ApiKey.objects.filter(pk=expired.pk).exists())
        self.assertTrue(ApiKey.objects.filter(pk=valid.pk).exists())
        self.assertEqual(Subscription.objects.count(), 0)  # cascade-deleted with its key


class GenerateKeyApiTests(TestCase):
    def test_generates_a_key(self):
        response = self.client.post("/api/v1/keys")
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertTrue(data["key"].startswith("prk_"))
        self.assertTrue(data["label"].startswith("demo-"))
        self.assertIn("expires_at", data)
        self.assertEqual(ApiKey.objects.count(), 1)


class SeedAdminTests(TestCase):
    def test_creates_admin_when_password_set(self):
        user_model = get_user_model()
        with patch.dict(os.environ, {"ADMIN_PASSWORD": "s3cret"}):
            call_command("seed_admin")
        user = user_model.objects.get(username="admin")
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.check_password("s3cret"))

    def test_idempotent_updates_password(self):
        user_model = get_user_model()
        with patch.dict(os.environ, {"ADMIN_PASSWORD": "one"}):
            call_command("seed_admin")
        with patch.dict(os.environ, {"ADMIN_PASSWORD": "two"}):
            call_command("seed_admin")
        self.assertEqual(user_model.objects.filter(username="admin").count(), 1)
        self.assertTrue(user_model.objects.get(username="admin").check_password("two"))

    def test_noop_without_password(self):
        user_model = get_user_model()
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ADMIN_PASSWORD", None)
            call_command("seed_admin")
        self.assertFalse(user_model.objects.filter(username="admin").exists())
