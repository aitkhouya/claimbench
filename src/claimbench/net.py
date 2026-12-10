"""Network guard: claimbench only ever talks to loopback."""

from __future__ import annotations

import ipaddress
from typing import Any
from urllib.parse import urlsplit

import httpx


class TargetRefused(ValueError):
    """Raised when a URL does not point to the loopback interface."""


def is_loopback_url(url: str) -> bool:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    host = parts.hostname
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def assert_loopback(url: str) -> None:
    if not is_loopback_url(url):
        raise TargetRefused(f"refusing non-loopback target: {url!r} (claimbench only talks to 127.0.0.0/8, ::1)")


def _guard(request: httpx.Request) -> None:
    assert_loopback(str(request.url))


def client(timeout: float = 10.0, **kwargs: Any) -> httpx.Client:
    """httpx client whose every request, redirects included, is checked against the guard."""
    return httpx.Client(timeout=timeout, event_hooks={"request": [_guard]}, trust_env=False, **kwargs)
