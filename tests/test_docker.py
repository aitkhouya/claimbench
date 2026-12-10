"""CA-01/CA-06/CA-13 with Docker. Skipped when no Docker daemon is reachable.

Set CLAIMBENCH_DOCKER_CMD (for example "sudo --preserve-env=CLAIMBENCH_SEED,CLAIMBENCH_PORT docker")
if your user cannot talk to the daemon directly.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import time

import httpx
import pytest
from tests.conftest import ROOT

from claimbench.selftest import run_selftest
from claimbench.world import build_world

DOCKER = shlex.split(os.environ.get("CLAIMBENCH_DOCKER_CMD", "docker"))
COMPOSE = [*DOCKER, "compose", "-f", str(ROOT / "docker" / "compose.yaml")]
PORT = 18093


def _docker_ok() -> bool:
    try:
        return subprocess.run([*DOCKER, "info"], capture_output=True, timeout=20, check=False).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


pytestmark = [pytest.mark.docker, pytest.mark.skipif(not _docker_ok(), reason="no Docker daemon")]


@pytest.fixture(scope="module")
def compose_lab():
    env = {**os.environ, "CLAIMBENCH_SEED": "42", "CLAIMBENCH_PORT": str(PORT)}
    t0 = time.perf_counter()
    subprocess.run([*COMPOSE, "up", "-d", "--wait", "--build"], check=True, env=env, capture_output=True)
    startup = time.perf_counter() - t0
    yield f"http://127.0.0.1:{PORT}", startup
    subprocess.run([*COMPOSE, "down", "-v"], check=False, env=env, capture_output=True)


def _inspect(service: str) -> dict:
    cid = subprocess.run([*COMPOSE, "ps", "-q", service], capture_output=True, text=True, check=True).stdout.strip()
    out = subprocess.run([*DOCKER, "inspect", cid], capture_output=True, text=True, check=True).stdout
    return json.loads(out)[0]


def test_compose_lab_is_healthy_and_proven(compose_lab):
    base, _ = compose_lab
    assert httpx.get(base + "/healthz").json()["lab_id"] == build_world(42).lab_id
    assert all(r.ok for r in run_selftest(base, build_world(42)))


@pytest.mark.parametrize("service", ["lab", "edge"])
def test_containers_are_hardened(compose_lab, service):
    info = _inspect(service)
    hc = info["HostConfig"]
    assert info["Config"]["User"] == "10001:10001"
    assert hc["ReadonlyRootfs"] is True
    assert hc["CapDrop"] == ["ALL"]
    assert "no-new-privileges:true" in hc["SecurityOpt"]
    assert hc["Memory"] > 0 and hc["PidsLimit"] > 0
    assert not any("docker.sock" in (m.get("Source") or "") for m in info["Mounts"])


def test_lab_container_has_no_network(compose_lab):
    info = _inspect("lab")
    assert info["HostConfig"]["NetworkMode"] == "none"
    cid = info["Id"]
    probe = (
        "import socket\n"
        "socket.setdefaulttimeout(2)\n"
        "r=[]\n"
        "try:\n socket.getaddrinfo('example.com',80); r.append('dns-ok')\n"
        "except Exception: r.append('dns-fail')\n"
        "try:\n socket.create_connection(('1.1.1.1',80)); r.append('tcp-ok')\n"
        "except Exception: r.append('tcp-fail')\n"
        "print(','.join(r))"
    )
    out = subprocess.run([*DOCKER, "exec", cid, "python", "-c", probe], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "dns-fail,tcp-fail"


def test_port_published_on_loopback_only(compose_lab):
    ports = _inspect("edge")["HostConfig"]["PortBindings"]
    assert all(b["HostIp"] == "127.0.0.1" for binds in ports.values() for b in binds)
