"""CA-05: compare two bench folders after dropping timing fields only."""

import json
import re
import sys
from pathlib import Path

DROP = {"median_duration_ms", "duration_ms", "generated_at_utc", "elapsed_s", "started_at_utc", "finished_at_utc"}


def strip(d):
    if isinstance(d, dict):
        return {k: strip(v) for k, v in d.items() if k not in DROP}
    if isinstance(d, list):
        return [strip(v) for v in d]
    return d


a, b = Path(sys.argv[1]), Path(sys.argv[2])
ok = True
for name in ["claims.json", "comparison.json"] + sorted(
    str(p.relative_to(a)) for p in (a / "reports").glob("*/results.json")
):
    # bench starts its in-process lab on an ephemeral port: normalise the base URL only
    da, db = (
        json.loads(re.sub(r"http://127\.0\.0\.1:\d+", "http://127.0.0.1:PORT", (p / name).read_text())) for p in (a, b)
    )
    same = strip(da) == strip(db)
    ok &= same
    print(f"{'IDENTICAL' if same else 'DIFFERENT'}  {name}")
ka, kb = (Path(str(p) + "-key") / "answer_key.yaml" for p in (a, b))
print(f"answer key byte-identical: {ka.read_bytes() == kb.read_bytes()}")
print("RESULT:", "REPRODUCIBLE" if ok else "NOT REPRODUCIBLE")
