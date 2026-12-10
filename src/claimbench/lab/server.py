"""Run the lab with uvicorn, bound to loopback unless explicitly told otherwise."""

from __future__ import annotations

import ipaddress
import os
import sys

import click
import uvicorn

from claimbench.lab.app import BANNER, create_app
from claimbench.world import build_world

DEFAULT_PORT = 18080


def is_loopback_host(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def check_bind(host: str) -> None:
    """Refuse non-loopback binds, except inside the hardened container (internal network)."""
    if is_loopback_host(host):
        return
    if os.environ.get("CLAIMBENCH_CONTAINER") == "1" and os.environ.get("CLAIMBENCH_I_UNDERSTAND") == "1":
        print("!" * 72, file=sys.stderr)
        print(f"!! Binding {host} inside the container. {BANNER}", file=sys.stderr)
        print("!! The port must only be published on 127.0.0.1 by the host.", file=sys.stderr)
        print("!" * 72, file=sys.stderr)
        return
    raise SystemExit(f"refusing to bind {host}: the lab only listens on loopback ({BANNER})")


@click.command()
@click.option("--seed", type=int, default=42, show_default=True)
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--port", type=int, default=DEFAULT_PORT, show_default=True)
@click.option("--uds", default=None, help="listen on a Unix socket instead of TCP (Docker: no network at all)")
def main(seed: int, host: str, port: int, uds: str | None) -> None:
    print(f"[lab] {BANNER}", file=sys.stderr)
    app = create_app(build_world(seed))
    if uds:
        print(f"[lab] seed={seed} listening on unix:{uds}", file=sys.stderr)
        uvicorn.run(app, uds=uds, log_level="warning", access_log=False, server_header=False)
        return
    check_bind(host)
    print(f"[lab] seed={seed} listening on http://{host}:{port}", file=sys.stderr)
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="warning",
        access_log=False,
        server_header=False,
    )


if __name__ == "__main__":
    main()
