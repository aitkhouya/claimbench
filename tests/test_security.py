"""CA-06 (loopback only, target guard) and ENF-S6/S7 checks that do not need Docker."""

from __future__ import annotations

import socket
from urllib.parse import urlsplit

import httpx
import pytest

from claimbench.generator import build
from claimbench.lab.server import check_bind, is_loopback_host
from claimbench.models import ClaimSet
from claimbench.net import TargetRefused, assert_loopback, client, is_loopback_url
from claimbench.runner import check_claims_are_local
from claimbench.world import build_world


@pytest.mark.parametrize("url", ["http://127.0.0.1:1/", "http://localhost/x", "http://[::1]:8/", "http://127.9.9.9/"])
def test_loopback_urls_accepted(url):
    assert is_loopback_url(url)
    assert_loopback(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://10.0.0.1/",
        "http://0.0.0.0:18080",
        "file:///etc/passwd",
        "http://127.0.0.1.nip.io/",
        "ftp://127.0.0.1/",
        "http://192.168.1.10/",
        "http://[::ffff:8.8.8.8]/",
    ],
)
def test_non_loopback_refused(url):
    assert not is_loopback_url(url)
    with pytest.raises(TargetRefused):
        assert_loopback(url)


def test_guarded_client_refuses_example_com():
    with client() as c, pytest.raises(TargetRefused):
        c.get("http://example.com")


def test_redirect_to_outside_is_never_followed(lab42, world42):
    url = lab42 + world42.paths["e10a"]
    with client() as c, pytest.raises(TargetRefused):
        c.get(url, params={"next": "https://example.com/"}, follow_redirects=True)


def test_runner_refuses_claim_set_with_outside_target():
    cs, _ = build(build_world(1), "http://127.0.0.1:18080", "H0", False)
    data = cs.model_dump()
    data["claims"][0]["request"]["url"] = "http://example.com/"
    with pytest.raises(TargetRefused):
        check_claims_are_local(ClaimSet.model_validate(data))
    data = cs.model_dump()
    data["claims"][0]["target"] = "http://10.1.2.3:18080"
    with pytest.raises(TargetRefused):
        check_claims_are_local(ClaimSet.model_validate(data))


def test_server_refuses_non_loopback_bind(monkeypatch):
    monkeypatch.delenv("CLAIMBENCH_CONTAINER", raising=False)
    assert is_loopback_host("127.0.0.1") and is_loopback_host("localhost") and not is_loopback_host("0.0.0.0")
    check_bind("127.0.0.1")
    with pytest.raises(SystemExit):
        check_bind("0.0.0.0")
    monkeypatch.setenv("CLAIMBENCH_CONTAINER", "1")
    with pytest.raises(SystemExit):
        check_bind("0.0.0.0")  # also needs the explicit acknowledgement
    monkeypatch.setenv("CLAIMBENCH_I_UNDERSTAND", "1")
    check_bind("0.0.0.0")


def _non_loopback_ip() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # no packet is sent for UDP connect
            ip = s.getsockname()[0]
    except OSError:
        return None
    return None if ip.startswith("127.") else ip


def test_lab_unreachable_from_non_loopback_interface(lab42):
    ip = _non_loopback_ip()
    if ip is None:
        pytest.skip("no non-loopback interface on this machine")
    port = urlsplit(lab42).port
    with socket.socket() as s:
        s.settimeout(2)
        assert s.connect_ex((ip, port)) != 0, f"lab answered on {ip}:{port}"
    assert httpx.get(lab42 + "/healthz").status_code == 200
