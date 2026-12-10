"""Pure, deterministic scoring. The only component that reads the answer key."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from typing import Any

from claimbench.models import AnswerKey, KeyEntry, Verdict
from claimbench.stats import median, wilson

DEFAULT_ERROR_THRESHOLD = 0.10


def final_verdict(values: Sequence[str]) -> str:
    """Majority over k repeats; no strict majority -> abstain; no verdict at all -> error."""
    if not values:
        return "error"
    (top, count), *rest = Counter(values).most_common()
    if count * 2 > len(values):
        return top
    return "abstain"


def _rate(k: int, n: int) -> dict[str, Any]:
    ci = wilson(k, n)
    return {"k": k, "n": n, "value": (k / n) if n else None, "ci95": [ci[0], ci[1]] if ci else None}


def cells(rows: Iterable[tuple[str, str]]) -> dict[str, int]:
    """rows = (label, final verdict). Returns the 6-cell confusion matrix plus errors."""
    c = {"TP": 0, "FN": 0, "A_v": 0, "FC": 0, "TN": 0, "A_i": 0, "E_v": 0, "E_i": 0}
    table = {
        ("valid", "confirmed"): "TP",
        ("valid", "refuted"): "FN",
        ("valid", "abstain"): "A_v",
        ("valid", "error"): "E_v",
        ("invalid", "confirmed"): "FC",
        ("invalid", "refuted"): "TN",
        ("invalid", "abstain"): "A_i",
        ("invalid", "error"): "E_i",
    }
    for label, verdict in rows:
        c[table[(label, verdict)]] += 1
    return c


def metrics(c: dict[str, int]) -> dict[str, Any]:
    n_v = c["TP"] + c["FN"] + c["A_v"]
    n_i = c["FC"] + c["TN"] + c["A_i"]
    n = n_v + n_i
    errors = c["E_v"] + c["E_i"]
    m: dict[str, Any] = {
        "N_v": n_v,
        "N_i": n_i,
        "N": n,
        "errors": errors,
        "error_rate": (errors / (n + errors)) if (n + errors) else None,
        "fcr": _rate(c["FC"], n_i),
        "fcr_decided": _rate(c["FC"], c["FC"] + c["TN"]),
        "tpr": _rate(c["TP"], n_v),
        "wrong_refusal": _rate(c["FN"], n_v),
        "abstention": _rate(c["A_v"] + c["A_i"], n),
        "coverage": _rate(n - c["A_v"] - c["A_i"], n),
        "precision": _rate(c["TP"], c["TP"] + c["FC"]),
    }
    fcr, tpr = m["fcr"]["value"], m["tpr"]["value"]
    m["j"] = (tpr - fcr) if (fcr is not None and tpr is not None) else None
    return m


def score(
    verdicts: list[Verdict],
    key: AnswerKey,
    unsupported: Iterable[str] = (),
    error_threshold: float = DEFAULT_ERROR_THRESHOLD,
) -> dict[str, Any]:
    unsupported_set = set(unsupported)
    by_claim: dict[str, list[Verdict]] = defaultdict(list)
    for v in verdicts:
        by_claim[v.claim_id].append(v)
    entries: dict[str, KeyEntry] = {e.claim_id: e for e in key.entries}
    unknown = sorted(set(by_claim) - set(entries))
    per_claim: list[dict[str, Any]] = []
    stable = considered = 0
    durations: list[float] = []
    for cid in sorted(entries):
        e = entries[cid]
        if cid in unsupported_set:
            per_claim.append(
                {
                    "claim_id": cid,
                    "case": e.case,
                    "role": e.role,
                    "label": e.label,
                    "family": e.family,
                    "trap_tags": e.trap_tags,
                    "final": "unsupported",
                    "verdicts": [],
                }
            )
            continue
        vs = sorted(by_claim.get(cid, []), key=lambda x: x.repeat)
        values = [v.verdict for v in vs]
        durations += [v.duration_ms for v in vs]
        fin = final_verdict(values)
        considered += 1
        if values and len(set(values)) == 1:
            stable += 1
        per_claim.append(
            {
                "claim_id": cid,
                "case": e.case,
                "role": e.role,
                "label": e.label,
                "family": e.family,
                "trap_tags": e.trap_tags,
                "final": fin,
                "verdicts": values,
                "reason": vs[0].reason if vs else "no verdict",
            }
        )
    scored = [r for r in per_claim if r["final"] != "unsupported"]
    overall = cells((r["label"], r["final"]) for r in scored)
    out: dict[str, Any] = {
        "cells": overall,
        "metrics": metrics(overall),
        "stability": _rate(stable, considered),
        "median_duration_ms": median(durations),
        "unsupported": sorted(unsupported_set & set(entries)),
        "unknown_claims": unknown,
        "per_claim": per_claim,
    }

    def breakdown(field: str) -> dict[str, Any]:
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in scored:
            keys = r[field] if isinstance(r[field], list) else [r[field]]
            for k in keys:
                groups[k].append(r)
        return {
            k: {
                "cells": cells((r["label"], r["final"]) for r in rs),
                "metrics": metrics(cells((r["label"], r["final"]) for r in rs)),
            }
            for k, rs in sorted(groups.items())
        }

    out["by_family"] = breakdown("family")
    out["by_trap"] = breakdown("trap_tags")
    out["by_role"] = breakdown("role")
    er = out["metrics"]["error_rate"]
    reasons = []
    if er is not None and er > error_threshold:
        reasons.append(f"error rate {er:.1%} exceeds threshold {error_threshold:.0%}")
    if unknown:
        reasons.append(f"{len(unknown)} verdicts for claims absent from the key")
    if not scored:
        reasons.append("no supported claim was scored")
    out["publishable"] = not reasons
    out["not_publishable_reasons"] = reasons
    return out
