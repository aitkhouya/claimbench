# Writing an adapter

An adapter turns one claim into one verdict. Two options:

## 1. External program (any language): `claimbench-adapter/1`

```
claimbench run --claims claims.json --adapter "cmd:python my_adapter.py" --out runs/mine
```

* `my_adapter.py --describe` prints, then exits 0:

  ```json
  {"name": "my-tool", "version": "1.2.0", "commit": "abc123", "families": ["idor", "xss_reflected"],
   "required_hints": ["victim_text"], "mapping": {"OK": "confirmed", "NO": "refuted"}, "deterministic": true}
  ```

  `families: null` means every family. Claims of other families are excluded from the score
  and counted as unsupported.

* For each claim and repeat, the program receives the claim JSON on stdin
  (see `schemas/claim.schema.json`) and prints:

  ```json
  {"verdict": "confirmed", "reason": "short text", "evidence": ["optional", "strings"]}
  ```

* Exit code non-zero, invalid JSON, an unknown verdict or a timeout becomes `error`. The timeout is
  60 s per call by default; change it with `claimbench run --adapter-timeout SECONDS`.
* The program must only contact the loopback URLs found in the claim.

`examples/adapters/status_check.py` is a complete stdlib-only example (it re-implements N1).

## 2. Built-in Python adapter

Implement `info()`, `supports(claim)` and `verify(claim, repeat, key=None) -> Outcome`
(`src/claimbench/adapters/base.py`). See `adapters/debunk.py`.

## debunk

`claimbench run --adapter debunk[:/path/to/debunk]` calls an installed debunk with
`--json --scope <lab host> --delay 0 --repeats 3`. Set `DEBUNK_COMMIT` to record the exact
commit in the manifest. Mapping: CONFIRMED → confirmed, UNCONFIRMED → refuted,
INCONCLUSIVE → abstain, ERROR → error. debunk v1 replays GET/HEAD only, so POST/PUT and
GraphQL claims are unsupported.
