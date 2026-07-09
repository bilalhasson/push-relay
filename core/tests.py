from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings
from pywebpush import WebPushException

from core import services
from core.models import Subscription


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
