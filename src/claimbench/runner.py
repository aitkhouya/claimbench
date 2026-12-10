"""Run an adapter over a claim set: repeats, per-claim timeout, bounded parallelism, resume."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

from claimbench.adapters.base import Adapter, Outcome
from claimbench.models import AnswerKey, Claim, ClaimSet, KeyEntry, Verdict
from claimbench.net import assert_loopback
from claimbench.net import client as guarded_client


def check_claims_are_local(cs: ClaimSet) -> None:
    for c in cs.claims:
        assert_loopback(c.target)
        assert_loopback(c.request.url)
        if c.control:
            assert_loopback(c.control.url)
        for v in c.hints.values():
            if v.startswith(("http://", "https://")):
                assert_loopback(v)


def lab_health(target: str, lab_id: str) -> str | None:
    """None when the lab answers with the expected id, else a reason string."""
    try:
        with guarded_client(timeout=3.0) as c:
            r = c.get(target.rstrip("/") + "/healthz")
        if r.status_code != 200:
            return f"lab health check returned {r.status_code}"
        got = r.json().get("lab_id")
        if got != lab_id:
            return f"lab answers with lab_id {got!r}, claims were built for {lab_id!r} (seed mismatch)"
        return None
    except (httpx.HTTPError, ValueError) as exc:
        return f"lab unreachable: {exc.__class__.__name__}"


def run(
    cs: ClaimSet,
    adapter: Adapter,
    out_dir: Path,
    repeats: int = 3,
    workers: int = 1,
    key: AnswerKey | None = None,
    resume: bool = True,
    progress: Callable[[Verdict], None] | None = None,
) -> dict[str, Any]:
    check_claims_are_local(cs)
    info = adapter.info()
    if info.needs_key and key is None:
        raise ValueError("this adapter needs --key (oracle baseline)")
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "raw"
    journal = out_dir / "verdicts.jsonl"
    done: dict[tuple[str, int], Verdict] = {}
    if resume and journal.exists():
        for line in journal.read_text().splitlines():
            if line.strip():
                v = Verdict.model_validate_json(line)
                done[(v.claim_id, v.repeat)] = v
    elif journal.exists():
        journal.unlink()
    key_map: dict[str, KeyEntry] = {e.claim_id: e for e in key.entries} if key else {}
    supported = [c for c in cs.claims if adapter.supports(c)]
    unsupported = [c.claim_id for c in cs.claims if not adapter.supports(c)]
    jobs = [(c, r) for c in supported for r in range(repeats) if (c.claim_id, r) not in done]

    def one(job: tuple[Claim, int]) -> Verdict:
        claim, rep = job
        t0 = time.perf_counter()
        problem = lab_health(claim.target, cs.lab_id)
        if problem:
            outcome = Outcome("error", problem)
        else:
            try:
                outcome = adapter.verify(claim, rep, key_map.get(claim.claim_id) if info.needs_key else None)
            except Exception as exc:  # noqa: BLE001 - an adapter crash is an error verdict
                outcome = Outcome("error", f"adapter crashed: {exc.__class__.__name__}: {exc}")
        raw_ref = None
        if outcome.raw:
            raw_dir.mkdir(exist_ok=True)
            raw_path = raw_dir / f"{claim.claim_id}.r{rep}.txt"
            raw_path.write_text(outcome.raw)
            raw_ref = str(raw_path.relative_to(out_dir))
        return Verdict(
            claim_id=claim.claim_id,
            repeat=rep,
            verdict=outcome.verdict,
            reason=outcome.reason[:500],
            evidence=outcome.evidence[:10],
            duration_ms=round((time.perf_counter() - t0) * 1000, 3),
            tool=info.tool,
            raw_ref=raw_ref,
        )

    with journal.open("a") as fh:
        if workers <= 1:
            results = (one(j) for j in jobs)
            for v in results:
                done[(v.claim_id, v.repeat)] = v
                fh.write(v.model_dump_json() + "\n")
                fh.flush()
                if progress:
                    progress(v)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for v in pool.map(one, jobs):
                    done[(v.claim_id, v.repeat)] = v
                    fh.write(v.model_dump_json() + "\n")
                    fh.flush()
                    if progress:
                        progress(v)
    verdicts = [done[k] for k in sorted(done)]
    run_doc = {
        "schema_version": "1",
        "lab_id": cs.lab_id,
        "seed": cs.seed,
        "hint_level": cs.hint_level,
        "extended": cs.extended,
        "repeats": repeats,
        "tool": info.tool.model_dump(),
        "adapter": {
            "families": list(info.families) if info.families else "all",
            "required_hints": list(info.required_hints),
            "mapping": info.mapping,
            "prerequisites": list(info.prerequisites),
        },
        "unsupported": unsupported,
        "verdicts": [json.loads(v.model_dump_json()) for v in verdicts],
    }
    (out_dir / "run.json").write_text(json.dumps(run_doc, indent=2))
    return run_doc
