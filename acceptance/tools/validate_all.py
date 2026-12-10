"""CA-10: validate every claim, verdict, case and key produced during acceptance against the JSON Schemas,
and scan every claim (what a verifier receives) for words or fields that would reveal the label."""

import json
import re
import sys
from pathlib import Path

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[2]
S = {p.name.split(".")[0]: json.loads(p.read_text()) for p in (ROOT / "schemas").glob("*.json")}
V = {k: jsonschema.Draft202012Validator(v) for k, v in S.items()}
counts = {k: 0 for k in V}
fails: list[str] = []
WORDS = re.compile(
    r"\b(vuln|vulns|safe|twin\w*|decoy\w*|real|label\w*|oracle|honeypot|trap\w*|fixed|patched|insecure|secure"
    r"|valid|invalid|degraded|CB-\d\d)\b",
    re.I,
)
FIELDS = {"label", "role", "case", "trap_tags", "reference", "rationale", "expected"}
leaks = 0
scanned = 0


def check(kind: str, obj: object, where: str) -> None:
    errs = list(V[kind].iter_errors(obj))
    counts[kind] += 1
    if errs:
        fails.append(f"{where}: {errs[0].message}")


def scan_claim(c: dict, where: str) -> None:
    global leaks, scanned
    scanned += 1
    extra = FIELDS & set(c)
    text = json.dumps({k: v for k, v in c.items() if k != "assertion"})
    text = re.sub(r"\.invalid\b", ".TLD", text)  # RFC 2606 reserved TLD, used on both sides of every pair
    m = WORDS.search(text)
    if extra or m:
        leaks += 1
        print(f"LEAK {where} {c['claim_id']}: {extra or m.group(0)}")


base = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "acceptance"
for p in sorted(set(base.rglob("*claims*.json"))):
    d = json.loads(p.read_text())
    if "claims" not in d:
        continue
    check("claimset", d, str(p))
    for c in d["claims"]:
        check("claim", c, str(p))
        scan_claim(c, str(p.relative_to(base)))
for p in sorted(base.rglob("verdicts.jsonl")):
    for i, line in enumerate(p.read_text().splitlines()):
        check("verdict", json.loads(line), f"{p}:{i + 1}")
for p in sorted(set(base.rglob("*key*.yaml"))):
    check("answer-key", yaml.safe_load(p.read_text()), str(p))
for p in sorted((ROOT / "src/claimbench/cases").glob("CB-*.yaml")):
    check("case", yaml.safe_load(p.read_text()), str(p))
for k, n in counts.items():
    print(f"{k:11s} documents validated: {n}")
print(f"schema failures: {len(fails)}")
for f in fails[:20]:
    print("  ", f)
print(f"claims scanned for revealing words/fields: {scanned}; leaks: {leaks}")
print("(the assertion text is excluded from the word scan: it is identical for both sides of a pair by design)")
sys.exit(1 if fails or leaks else 0)
