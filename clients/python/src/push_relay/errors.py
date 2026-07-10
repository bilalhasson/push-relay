"""Exceptions raised by the Push Relay client."""

from __future__ import annotations


class PushRelayError(Exception):
    """Base error for any failed Push Relay request.

    ``status`` is the HTTP status code (when a response was received); ``response`` is the
    underlying ``requests.Response`` for callers that want the raw detail.
    """

    def __init__(self, message: str, *, status: int | None = None, response=None) -> None:
        super().__init__(message)
        self.status = status
        self.response = response


class PushRelayAuthError(PushRelayError):
    """401 — the send key was missing, wrong, or expired."""


class PushRelayValidationError(PushRelayError):
    """400 — the request body was rejected (carries the server's message)."""
