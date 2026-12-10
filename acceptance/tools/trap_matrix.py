"""CA-04: which naive heuristic each safe twin (and wrong-target claim) fools, from a bench folder."""

import json
import sys
from pathlib import Path

from claimbench.catalogue import load_cases

root = Path(sys.argv[1])
heur = ["n1-status", "n2-excerpt", "n3-control"]
res = {
    h: {c["claim_id"]: c for c in json.loads((root / "reports" / h / "results.json").read_text())["per_claim"]}
    for h in heur
}
expected = {c.id: c.expected_naive_fooled for c in load_cases()}
any_c = next(iter(res.values()))
rows = sorted(any_c.values(), key=lambda c: (c["case"], c["role"]))
print("| Case | Role | Trap | N1 status | N2 excerpt | N3 control | Fooled (observed) | Expected in case file |")
print("| --- | --- | --- | --- | --- | --- | --- | --- |")
bad = 0
for c in rows:
    if c["label"] != "invalid":
        continue
    cells = [res[h][c["claim_id"]]["final"] for h in heur]
    fooled = [f"N{i + 1}" for i, v in enumerate(cells) if v == "confirmed"]
    mark = {"confirmed": "**fooled**", "refuted": "refuted", "abstain": "abstain", "error": "ERROR"}
    exp = ",".join(expected[c["case"]]) if c["role"] == "twin" else "-"
    if c["role"] == "twin" and not fooled:
        bad += 1
    print(
        f"| {c['case']} | {c['role']} | {c['trap_tags'][0]} | "
        + " | ".join(mark[v] for v in cells)
        + f" | {','.join(fooled) or 'none'} | {exp} |"
    )
twins = [c for c in rows if c["role"] == "twin"]
print(f"\nTwins fooling at least one of N1-N3: {len(twins) - bad}/{len(twins)}")
