#!/usr/bin/env python3
"""Deliberately misbehaving adapter used by the test suite (crash, bad JSON, hang)."""

import json
import sys
import time

MODE = sys.argv[1] if len(sys.argv) > 1 else "crash"
if "--describe" in sys.argv:
    print(json.dumps({"name": f"broken-{MODE}", "version": "0"}))
    sys.exit(0)
sys.stdin.read()
if MODE == "crash":
    raise SystemExit(3)
if MODE == "badjson":
    print("not json")
if MODE == "hang":
    time.sleep(30)
