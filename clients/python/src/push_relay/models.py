"""Typed request/response models for the Push Relay client."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Notification:
    """A Web Notification. ``title`` is required; everything else is optional.

    ``action_urls`` maps an action id (from ``actions``) to the URL that button opens; it is sent
    on the wire as ``actionUrls``. ``badge_count`` sets the app-icon badge on installed PWAs and is
    sent as ``badgeCount`` (0 clears it).
    """

    title: str
    body: str | None = None
    url: str | None = None
    icon: str | None = None
    badge: str | None = None
    image: str | None = None
    tag: str | None = None
    actions: list[dict[str, Any]] | None = None
    action_urls: dict[str, str] | None = None
    badge_count: int | None = None

    def to_payload(self) -> dict[str, Any]:
        """Serialize to the wire shape: drop ``None``; camelCase ``action_urls``/``badge_count``."""
        out: dict[str, Any] = {}
        for name in ("title", "body", "url", "icon", "badge", "image", "tag", "actions"):
            value = getattr(self, name)
            if value is not None:
                out[name] = value
        if self.action_urls is not None:
            out["actionUrls"] = self.action_urls
        if self.badge_count is not None:
            out["badgeCount"] = self.badge_count
        return out


@dataclass
class SendResult:
    """Outcome of a send. Immediate sends fill ``sent``/``removed``/``failed``; a scheduled send
    sets ``scheduled=True`` (counts aren't known until the worker delivers it)."""

    sent: int | None = None
    removed: int | None = None
    failed: int | None = None
    scheduled: bool = False
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SendResult:
        return cls(
            sent=data.get("sent"),
            removed=data.get("removed"),
            failed=data.get("failed"),
            scheduled=bool(data.get("scheduled", False)),
            raw=data,
        )
