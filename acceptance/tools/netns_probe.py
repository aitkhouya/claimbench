"""Print netns interfaces and show that DNS and outbound TCP fail (CA-08 / ENF-T3)."""

from __future__ import annotations

import socket
import subprocess


def main() -> None:
    print("interfaces:")
    try:
        out = subprocess.run(["ip", "-brief", "addr"], capture_output=True, text=True, check=False)
        print(out.stdout or out.stderr, end="" if (out.stdout or out.stderr).endswith("\n") else "\n")
    except OSError as exc:
        print(f"ip failed: {exc}")
    socket.setdefaulttimeout(2)
    try:
        socket.getaddrinfo("example.com", 80)
        print("dns-ok")
    except Exception as exc:
        print(f"dns-fail: {type(exc).__name__}")
    try:
        socket.create_connection(("1.1.1.1", 80))
        print("tcp-ok")
    except Exception as exc:
        print(f"tcp-fail: {type(exc).__name__}")


if __name__ == "__main__":
    main()
