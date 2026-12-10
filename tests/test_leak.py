"""CA-10: nothing a verifier can see (claims, lab responses) names a case or a side of a pair."""

from __future__ import annotations

import re

import httpx

from claimbench.lab.app import BANNER

WORDS = re.compile(
    r"\b(vuln|vulns|safe|twin\w*|decoy\w*|real|label\w*|oracle|honeypot|trap\w*|fixed|patched"
    r"|insecure|secure)\b",
    re.I,
)


def test_lab_responses_do_not_reveal_roles(ext42):
    cs, key = ext42
    seen = 0
    with httpx.Client() as c:
        for claim in cs.claims:
            for req in filter(None, (claim.request, claim.control)):
                r = c.request(
                    req.method,
                    req.url,
                    headers=req.headers,
                    content=req.body,
                    follow_redirects=req.follow_redirects,
                )
                head = "\n".join(f"{k}: {v}" for k, v in r.headers.items() if k.lower() != "x-lab-notice")
                body = re.sub(r"<[^>]+>", " ", r.text.replace(BANNER, ""))  # visible text, not tag names
                text = head + "\n" + body
                m = WORDS.search(text)
                assert m is None, (claim.claim_id, m.group(0))
                assert "CB-" not in text
                seen += 1
    assert seen >= 60


def test_paths_are_opaque(world42):
    for path in world42.paths.values():
        assert re.fullmatch(r"/(api|app|svc|data|v1|x)/[0-9a-f]{6}", path), path


def test_paths_change_with_seed():
    from claimbench.world import build_world

    assert build_world(1).paths != build_world(2).paths
