from datetime import datetime

import pytest
from push_relay import (
    Notification,
    PushRelay,
    PushRelayAuthError,
    PushRelayError,
    PushRelayValidationError,
)


class FakeResp:
    def __init__(self, status_code, json_data=None, text=""):
        self.status_code = status_code
        self._json = json_data
        self.text = text
        self.content = b"{}" if json_data is not None else text.encode()

    def json(self):
        if self._json is None:
            raise ValueError("no json")
        return self._json


class FakeSession:
    def __init__(self, *responses):
        self._responses = list(responses)
        self.calls = []

    def request(self, method, url, json=None, headers=None, timeout=None):
        self.calls.append({"method": method, "url": url, "json": json, "headers": headers})
        return self._responses.pop(0)


def make(*responses, key="prk_test", retries=0):
    session = FakeSession(*responses)
    return PushRelay("https://relay.test/", key=key, session=session, retries=retries), session


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr("push_relay.client.time.sleep", lambda *_: None)


def test_send_now_builds_payload_and_parses_counts():
    pr, sess = make(FakeResp(202, {"sent": 2, "removed": 1, "failed": 0}))
    res = pr.send(
        "alerts",
        title="Hi",
        body="b",
        url="/u",
        icon="/i",
        action_urls={"open": "/o"},
        badge_count=5,
        ttl=60,
        urgency="high",
    )
    call = sess.calls[0]
    assert call["url"] == "https://relay.test/api/v1/send"
    assert call["headers"]["Authorization"] == "Bearer prk_test"
    assert call["headers"]["Content-Type"] == "application/json"
    body = call["json"]
    assert body["label"] == "alerts"
    assert body["notification"]["title"] == "Hi"
    assert body["notification"]["actionUrls"] == {"open": "/o"}  # camelCased on the wire
    assert body["notification"]["badgeCount"] == 5  # badge_count -> badgeCount
    assert body["ttl"] == 60 and body["urgency"] == "high"
    assert (res.sent, res.removed, res.failed, res.scheduled) == (2, 1, 0, False)


def test_scheduled_delay_seconds():
    pr, sess = make(FakeResp(202, {"scheduled": True}))
    res = pr.send("alerts", title="x", delay_seconds=300)
    assert sess.calls[0]["json"]["delay_seconds"] == 300
    assert res.scheduled is True


def test_send_at_datetime_serialized_iso():
    pr, sess = make(FakeResp(202, {"scheduled": True}))
    pr.send("alerts", title="x", send_at=datetime(2026, 7, 11, 9, 0, 0))
    assert sess.calls[0]["json"]["send_at"] == "2026-07-11T09:00:00"


def test_notification_object_drops_none_and_camelcases():
    pr, sess = make(FakeResp(202, {"sent": 1}))
    pr.send(
        "alerts",
        Notification(title="T", actions=[{"action": "a", "title": "A"}], action_urls={"a": "/x"}),
    )
    note = sess.calls[0]["json"]["notification"]
    assert note["actions"] == [{"action": "a", "title": "A"}]
    assert note["actionUrls"] == {"a": "/x"}
    assert "body" not in note  # None fields dropped


def test_dict_notification_passes_through():
    pr, sess = make(FakeResp(202, {"sent": 0}))
    pr.send("alerts", {"title": "T", "custom": "x"})
    assert sess.calls[0]["json"]["notification"] == {"title": "T", "custom": "x"}


def test_requires_title():
    pr, _ = make()
    with pytest.raises(ValueError):
        pr.send("alerts")


def test_requires_key_to_send():
    pr = PushRelay("https://relay.test", session=FakeSession())
    with pytest.raises(ValueError):
        pr.send("alerts", title="x")


def test_rejects_both_schedule_fields():
    pr, _ = make()
    with pytest.raises(ValueError):
        pr.send("alerts", title="x", send_at="2026-01-01T00:00:00", delay_seconds=5)


def test_auth_error_on_401():
    pr, _ = make(FakeResp(401, {"detail": "Invalid or expired API key."}))
    with pytest.raises(PushRelayAuthError):
        pr.send("alerts", title="x")


def test_validation_error_carries_message():
    pr, _ = make(FakeResp(400, {"detail": "notification.title is required."}))
    with pytest.raises(PushRelayValidationError) as ei:
        pr.send("alerts", title="x")
    assert "title" in str(ei.value)


def test_retries_transient_500_then_succeeds():
    pr, sess = make(FakeResp(500, {}), FakeResp(202, {"sent": 1}), retries=2)
    res = pr.send("alerts", title="x")
    assert res.sent == 1
    assert len(sess.calls) == 2


def test_server_error_raises_after_retries_exhausted():
    pr, _ = make(FakeResp(500, {"detail": "boom"}), retries=0)
    with pytest.raises(PushRelayError):
        pr.send("alerts", title="x")


def test_generate_key_needs_no_auth():
    sess = FakeSession(
        FakeResp(
            201,
            {
                "key": "prk_abc",
                "prefix": "prk_abc123",
                "label": "demo-x",
                "expires_at": "2026-07-11T09:00:00Z",
            },
        )
    )
    data = PushRelay.generate_key("https://relay.test", session=sess)
    assert data["key"] == "prk_abc"
    assert sess.calls[0]["url"] == "https://relay.test/api/v1/keys"
    assert "Authorization" not in sess.calls[0]["headers"]
