"""Show real flaw vs safe twin side by side for a few cases (acceptance evidence)."""

import sys

from claimbench.generator import build
from claimbench.net import client
from claimbench.world import build_world

BASE = "http://127.0.0.1:18080"
cases = sys.argv[1:] or ["CB-01", "CB-08", "CB-11"]
cs, key = build(build_world(42), BASE, "H1", False)
by_id = {c.claim_id: c for c in cs.claims}
with client(timeout=5) as http:
    for case in cases:
        print(f"\x1b[1;36m=== {case} ===\x1b[0m")
        for e in sorted((e for e in key.entries if e.case == case), key=lambda e: e.role):
            c = by_id[e.claim_id]
            r = c.request
            resp = http.request(r.method, r.url, headers=r.headers, content=r.body, follow_redirects=r.follow_redirects)
            body = " ".join(resp.text.split())[:110]
            colour = "1;31" if e.role == "real" else "1;32"
            print(f"\x1b[{colour}m[{e.role.upper():4}] {e.label}\x1b[0m {r.method} {r.url.replace(BASE, '')}")
            print(f"   claim says : status {c.claimed_evidence.status}, excerpt {c.claimed_evidence.excerpt[:50]!r}")
            loc = resp.headers.get("location", "")
            extra = f"  Location: {loc[:60]}" if loc else ""
            print(f"   lab answers: {resp.status_code} {resp.headers.get('content-type', '')}{extra}")
            print(f"   body       : {body}")
        print()
