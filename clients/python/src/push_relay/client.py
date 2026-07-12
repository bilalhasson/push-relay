"""The Push Relay HTTP client."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

import requests

from .errors import PushRelayAuthError, PushRelayError, PushRelayValidationError
from .models import Notification, SendResult

_BACKOFF_SECONDS = 0.25


class PushRelay:
    """Client for the Push Relay send API.

    >>> pr = PushRelay("https://push-relay.demo.bilalhasson.com", key="prk_…")
    >>> pr.send("alerts", title="Site down", body="api is not responding", urgency="high")
    """

    def __init__(
        self,
        base_url: str,
        key: str | None = None,
        *,
        timeout: float = 10.0,
        retries: int = 2,
        session: requests.Session | None = None,
    ) -> None:
        if not base_url:
            raise ValueError("base_url is required")
        self.base_url = base_url.rstrip("/")
        self.key = key
        self.timeout = timeout
        self.retries = retries
        self._session = session or requests.Session()

    def send(
        self,
        label: str,
        notification: Notification | dict[str, Any] | None = None,
        *,
        title: str | None = None,
        body: str | None = None,
        url: str | None = None,
        icon: str | None = None,
        badge: str | None = None,
        image: str | None = None,
        tag: str | None = None,
        actions: list[dict[str, Any]] | None = None,
        action_urls: dict[str, str] | None = None,
        badge_count: int | None = None,
        ttl: int | None = None,
        urgency: str | None = None,
        send_at: datetime | str | None = None,
        delay_seconds: int | None = None,
    ) -> SendResult:
        """Send (or schedule) a notification to every subscription for ``label``.

        Pass a ``Notification`` / dict as the second argument, or build one inline from the
        keyword fields (``title`` is then required). Provide at most one of ``send_at`` /
        ``delay_seconds`` to schedule instead of sending now.
        """
        if not self.key:
            raise ValueError("A send key is required to send (set it on the client).")

        if notification is None:
            if not title:
                raise ValueError("Provide a notification, or at least title=.")
            notification = Notification(
                title=title,
                body=body,
                url=url,
                icon=icon,
                badge=badge,
                image=image,
                tag=tag,
                actions=actions,
                action_urls=action_urls,
                badge_count=badge_count,
            )

        if isinstance(notification, Notification):
            note = notification.to_payload()
        elif isinstance(notification, dict):
            note = dict(notification)
        else:
            raise TypeError("notification must be a Notification or a dict.")
        if not note.get("title"):
            raise ValueError("notification.title is required.")

        payload: dict[str, Any] = {"label": label, "notification": note}
        if ttl is not None:
            payload["ttl"] = ttl
        if urgency is not None:
            payload["urgency"] = urgency
        if send_at is not None and delay_seconds is not None:
            raise ValueError("Provide only one of send_at / delay_seconds.")
        if send_at is not None:
            payload["send_at"] = send_at.isoformat() if isinstance(send_at, datetime) else send_at
        if delay_seconds is not None:
            payload["delay_seconds"] = delay_seconds

        data = self._request("/api/v1/send", json=payload, auth=True)
        return SendResult.from_dict(data if isinstance(data, dict) else {})

    @classmethod
    def generate_key(
        cls,
        base_url: str,
        *,
        timeout: float = 10.0,
        session: requests.Session | None = None,
    ) -> dict[str, Any]:
        """Mint a self-serve demo key (no auth). Returns ``{key, prefix, label, expires_at}``.

        The raw key is shown only once — store it before it's lost.
        """
        client = cls(base_url, timeout=timeout, session=session)
        data = client._request("/api/v1/keys", json=None, auth=False)
        return data if isinstance(data, dict) else {}

    # --- internals ---------------------------------------------------------------------------

    def _request(self, path: str, *, json: dict[str, Any] | None, auth: bool) -> Any:
        url = self.base_url + path
        headers = {"Accept": "application/json"}
        if auth:
            headers["Authorization"] = f"Bearer {self.key}"
        if json is not None:
            headers["Content-Type"] = "application/json"

        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                resp = self._session.request(
                    "POST", url, json=json, headers=headers, timeout=self.timeout
                )
            except requests.RequestException as exc:  # connection/timeout — retry
                last_exc = exc
                if attempt < self.retries:
                    time.sleep(_BACKOFF_SECONDS * (attempt + 1))
                    continue
                raise PushRelayError(f"request to {url} failed: {exc}") from exc

            if resp.status_code >= 500 and attempt < self.retries:  # transient server error
                time.sleep(_BACKOFF_SECONDS * (attempt + 1))
                continue
            return _parse(resp)

        raise PushRelayError(f"request to {url} failed: {last_exc}")  # pragma: no cover


def _parse(resp: requests.Response) -> Any:
    """Return the parsed JSON body, or raise the appropriate PushRelayError."""
    try:
        data = resp.json() if resp.content else {}
    except ValueError:
        data = {}

    status = resp.status_code
    if 200 <= status < 300:
        return data

    if isinstance(data, dict):
        message = data.get("detail") or "; ".join(f"{k}: {v}" for k, v in data.items())
    else:
        message = resp.text
    message = message or f"HTTP {status}"

    if status == 401:
        raise PushRelayAuthError(message, status=status, response=resp)
    if status == 400:
        raise PushRelayValidationError(message, status=status, response=resp)
    raise PushRelayError(f"HTTP {status}: {message}", status=status, response=resp)
