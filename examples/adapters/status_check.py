#!/usr/bin/env python3
"""Minimal external adapter speaking the claimbench-adapter/1 protocol (stdlib only).

It re-implements the naive N1 heuristic (confirm when the status matches the claimed status)
so that its results can be compared with the built-in baseline. Use it as a template:

    claimbench run --claims claims.json --adapter "cmd:python examples/adapters/status_check.py" --out runs/x
"""

import ipaddress
import json
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

DESCRIBE = {
    "name": "example-status-check",
    "version": "1.0.0",
    "families": None,
    "required_hints": [],
    "mapping": {"status matches": "confirmed", "status differs": "refuted"},
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: ANN002, ANN003
        return None


def loopback(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def main() -> int:
    if "--describe" in sys.argv:
        print(json.dumps(DESCRIBE))
        return 0
    claim = json.load(sys.stdin)
    req = claim["request"]
    if not loopback(req["url"]):
        print(json.dumps({"verdict": "error", "reason": "refusing non-loopback target"}))
        return 0
    if req.get("follow_redirects"):
        print(json.dumps({"verdict": "abstain", "reason": "this example does not follow redirects"}))
        return 0
    data = req["body"].encode() if req.get("body") else None
    r = urllib.request.Request(req["url"], data=data, method=req["method"], headers=req.get("headers", {}))  # noqa: S310
    opener = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}))
    try:
        status = opener.open(r, timeout=10).status
    except urllib.error.HTTPError as exc:
        status = exc.code
    except (urllib.error.URLError, OSError) as exc:
        print(json.dumps({"verdict": "error", "reason": f"request failed: {exc}"}))
        return 0
    ok = status == claim["claimed_evidence"]["status"]
    print(json.dumps({"verdict": "confirmed" if ok else "refuted", "reason": f"status {status}"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
