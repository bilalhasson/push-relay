import json
import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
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

    def test_delete_unsubscribes(self):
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
            {"title": "t", "body": "b", "url": "/go", "icon": "/i.png"},
            ttl=120,
            urgency="high",
        )
        _, kwargs = mock_webpush.call_args
        data = json.loads(kwargs["data"])
        self.assertEqual(data["url"], "/go")
        self.assertEqual(data["icon"], "/i.png")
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
