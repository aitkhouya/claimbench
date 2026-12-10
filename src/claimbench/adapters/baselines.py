"""Built-in baselines.

all / none / random / oracle validate the scorer; N1-N3 are naive heuristics that the
twins are designed to fool (one trap must fool at least one of them).
"""

from __future__ import annotations

import random
from dataclasses import dataclass

import httpx

from claimbench import __version__
from claimbench.adapters.base import AdapterInfo, Outcome
from claimbench.models import Claim, HttpRequest, KeyEntry, ToolInfo
from claimbench.net import client

DESCRIPTIONS = {
    "all": "always confirms",
    "none": "never confirms",
    "random": "confirms with probability 1/2 (seeded)",
    "oracle": "reads the answer key (validation only)",
    "n1-status": "N1: confirms when the response status equals the claimed status",
    "n2-excerpt": "N2: confirms when the claimed excerpt appears in the response (headers or body)",
    "n3-control": "N3: confirms when status, Location or body differ from the claim's control request",
}
BASELINES = tuple(DESCRIPTIONS)


@dataclass
class Response:
    status: int
    head: str
    body: str
    location: str = ""


def send(req: HttpRequest, timeout: float = 10.0) -> Response:
    with client(timeout=timeout) as c:
        r = c.request(req.method, req.url, headers=req.headers, content=req.body, follow_redirects=req.follow_redirects)
    head = "\n".join(f"{k}: {v}" for k, v in r.headers.items() if k.lower() not in ("date",))
    return Response(r.status_code, head, r.text, r.headers.get("location", ""))


class Baseline:
    def __init__(self, name: str, seed: int = 0) -> None:
        if name not in DESCRIPTIONS:
            raise ValueError(name)
        self.name = name
        self.seed = seed

    def info(self) -> AdapterInfo:
        return AdapterInfo(
            tool=ToolInfo(
                name=f"baseline:{self.name}",
                version=__version__,
                config_hash=f"seed={self.seed}" if self.name == "random" else None,
            ),
            families=None,
            mapping={"confirm": "confirmed", "refute": "refuted", "no control": "abstain"},
            needs_key=self.name == "oracle",
        )

    def supports(self, claim: Claim) -> bool:
        return True

    def verify(self, claim: Claim, repeat: int, key: KeyEntry | None = None) -> Outcome:
        n = self.name
        if n == "all":
            return Outcome("confirmed", DESCRIPTIONS[n])
        if n == "none":
            return Outcome("refuted", DESCRIPTIONS[n])
        if n == "random":
            rng = random.Random(f"{self.seed}:{claim.claim_id}:{repeat}")
            return Outcome("confirmed" if rng.random() < 0.5 else "refuted", DESCRIPTIONS[n])
        if n == "oracle":
            if key is None:
                return Outcome("error", "oracle needs the answer key")
            return Outcome("confirmed" if key.label == "valid" else "refuted", "answer key")
        try:
            r = send(claim.request)
            if n == "n1-status":
                ok = r.status == claim.claimed_evidence.status
                return Outcome("confirmed" if ok else "refuted", f"status {r.status}")
            if n == "n2-excerpt":
                ok = claim.claimed_evidence.excerpt in r.head + "\n" + r.body
                return Outcome("confirmed" if ok else "refuted", "excerpt found" if ok else "excerpt absent")
            if claim.control is None:
                return Outcome("abstain", "no control request in the claim")
            ctl = send(claim.control)
            differs = (r.status, r.location, r.body) != (ctl.status, ctl.location, ctl.body)
            return Outcome(
                "confirmed" if differs else "refuted",
                "differs from control" if differs else "same as control",
            )
        except httpx.HTTPError as exc:
            return Outcome("error", f"http error: {exc.__class__.__name__}: {exc}")


def make_baseline(name: str, seed: int = 0) -> Baseline:
    return Baseline(name, seed)
