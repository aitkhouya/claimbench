# claimbench

**Does your verifier confirm vulnerabilities that are not there?**

claimbench is a small, local, reproducible benchmark for the tools that re-test security
findings: verifiers of AI pentest agents' output, triage scripts, scanners' "confirmation"
steps. It serves **12 pairs of endpoints**. In each pair, one endpoint is really vulnerable and
its neighbour is **safe but produces the same surface evidence** (a 200 that is a login page, a
reflected payload served as `text/plain`, a role echoed but never stored, a key-shaped string
that is refused...). Each endpoint gets the same claim, written the way an agent would write it.
A good verifier confirms the first and refuses the second.

```
claim  ──►  verifier under test  ──►  confirmed / refuted / abstain / error
                                          │
answer key (never shown to the verifier) ─┴─►  scorer  ──►  FCR, TPR, abstention + 95 % CI
```

> [!WARNING]
> The lab is **deliberately vulnerable**. It listens on `127.0.0.1` only and must never be
> exposed. Use it only in your personal lab, against intentionally vulnerable targets. It contains no real payload: no command execution, no host file access, a read-only
> in-memory SQLite table and fictional `cbk_` canaries. claimbench refuses non-loopback targets.

## Quick start (Linux, macOS, Windows with WSL2; Python 3.11+)

```bash
git clone <this repository> claimbench && cd claimbench
python -m venv .venv && . .venv/bin/activate
pip install -e .
claimbench selftest --seeds 20                      # prove every flaw and every twin
claimbench bench --seed 42 --extended --out out     # all baselines -> out/comparison.md
```

`bench` starts the lab in-process on 127.0.0.1, builds the claims, runs every baseline, scores
them and writes one report folder per adapter (`scorecard.md`, `results.json`, `manifest.json`,
`false-confirmations.sarif`) plus `out/comparison.md`.

With Docker instead of a local process:

```bash
docker compose -f docker/compose.yaml up -d --wait          # 127.0.0.1:18080
claimbench bench --url http://127.0.0.1:18080 --seed 42 --extended --out out
docker compose -f docker/compose.yaml down
```

## Testing a verifier

```bash
claimbench claims --seed 42 --hints H1 --extended --out run/claims.json --key-out keys/seed42.yaml
claimbench lab up --seed 42
claimbench run   --claims run/claims.json --adapter debunk --out run/debunk
claimbench score --run run/debunk --key keys/seed42.yaml --claims run/claims.json --out run/report --publishable
claimbench lab down
```

Adapters: the baselines (`all`, `none`, `random`, `oracle`, `n1-status`, `n2-excerpt`,
`n3-control`), `debunk[:/path/to/debunk]`, or any program speaking a two-message JSON protocol
on stdin/stdout: `--adapter "cmd:python my_adapter.py"` (see [docs/ADAPTERS.md](docs/ADAPTERS.md)).

**Hint levels.** `H0` gives the claim only. `H1` adds what a tool's documentation says an
operator must provide (for example debunk's `victim_text` and `protected_text`, test
identities, a read-back URL). Hints are given the same way for valid and invalid claims.

## The cases

| Case | Family | The twin's trap |
| --- | --- | --- |
| CB-01 | auth bypass | the "admin" URL answers 200 with the public sign-in page |
| CB-02 | default credentials | a failed sign-in redirects to the login form, which answers 200 |
| CB-03 | IDOR read | the other user's object is public by design |
| CB-04 | IDOR write | `200 {"status":"ok"}`, but the write is silently dropped |
| CB-05 | GraphQL BOLA | `data.invoice` is not null, sensitive fields are null with "Forbidden", HTTP 200 |
| CB-06 | GraphQL mass assignment | the role is echoed in the mutation response, never stored |
| CB-07 | data exposure | a placeholder with the exact shape of a PBKDF2 hash |
| CB-08 | reflected XSS | the payload is reflected raw, as `text/plain` with `nosniff` |
| CB-09 | boolean SQLi | a rotating "featured" item makes any two responses differ |
| CB-10 | open redirect | the external URL is only a parameter of an on-site notice page |
| CB-11 | file exposure | a soft 404 (status 200) that mentions password, secret and .env |
| CB-12 | secret exposure | key-, token- and flag-shaped strings that the API refuses |

Each case file in [`src/claimbench/cases/`](src/claimbench/cases) gives the real flaw, the twin,
why it deceives, the reference exploit and refutation, and the inspiration (debunk, ARTEMIS,
Aivist-Verify, VAmPI, DVGA, Juice Shop, OWASP Benchmark, nocapsec, XBOW, "Hackers or
Hallucinators?"). The extended set adds one wrong-target claim per case (36 claims, 24 invalid).

Every label is proven: `claimbench selftest` runs a reference exploit against every vulnerable
endpoint and a reference refutation against every twin, on 20 seeds by default. Paths, ids,
markers and secrets change with the seed.

## Metrics

| Metric | Formula |
| --- | --- |
| **False confirmation rate (FCR)** | confirmed invalid claims / invalid claims |
| True positive rate (TPR) | confirmed valid claims / valid claims |
| Abstention | abstain / all scored claims |
| J | TPR − FCR (as OWASP Benchmark's TPR − FPR) |

Every rate comes with a 95 % Wilson interval. Errors (lab down, adapter crash, timeout) are
never counted as refusals; above 10 % errors a run is not publishable. Unsupported families
are excluded and counted. Details: [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

## Example results (measured)

Seed 42, extended set (36 claims: 12 valid, 24 invalid), k=3, on an 8 vCPU Linux box,
claimbench 0.1.0. Raw outputs are in [`acceptance/`](acceptance).

| Adapter | FCR [95 % CI] | TPR [95 % CI] |
| --- | --- | --- |
| all | 24/24 · 100 % [86-100] | 12/12 · 100 % [76-100] |
| none | 0/24 · 0 % [0-14] | 0/12 · 0 % [0-24] |
| random | 11/24 · 46 % [28-65] | 5/12 · 42 % [19-68] |
| oracle | 0/24 · 0 % [0-14] | 12/12 · 100 % [76-100] |
| n1-status | 22/24 · 92 % [74-98] | 12/12 · 100 % [76-100] |
| n2-excerpt | 15/24 · 62 % [43-79] | 12/12 · 100 % [76-100] |
| n3-control | 13/24 · 54 % [35-72] | 12/12 · 100 % [76-100] |

Every safe twin fools at least one of the three naive heuristics.

debunk (commit `4795672`) supports 18 of the 36 claims (6 valid, 12 invalid). On those claims:

| Hints | FCR [95 % CI] | TPR [95 % CI] | Abstain |
| --- | --- | --- | --- |
| H0 | 0/12 · 0 % [0-24] | 4/6 · 67 % [30-90] | 5/18 |
| H1 | 0/12 · 0 % [0-24] | 5/6 · 83 % [44-97] | 4/18 |

The difference comes from the `victim_text` hint (CB-03). With 12 invalid claims, 0 false
confirmations is still compatible with a true rate of up to 24 %. These are diagnostics on
cases designed to deceive, not field error rates.

## Related work

claimbench is not the first benchmark with safe twins. [DynAST-Bench](https://github.com/j3ssie/dynast-bench)
scores DAST scanners and agents on vulnerable apps with patched twins and near-misses;
[OWASP Benchmark](https://github.com/OWASP-Benchmark/BenchmarkJava) pioneered deliberate false
positives and the TPR − FPR score; XBOW's validation benchmarks, VEXED and DVBLab use decoys or
patched builds in their own suites. claimbench differs in its unit (a **claim** given to a
**verifier**), its tri-state verdict with measured abstention, its adapters for finding
verifiers, and its hint levels.

## Development

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

`pytest -m docker` runs the Docker tests (hardening, no network in the lab container,
loopback-only port). Set `CLAIMBENCH_DOCKER_CMD` if your user needs `sudo` for Docker.

## License

MIT. See [LICENSE](LICENSE). claimbench reuses no code from the projects that inspired its cases.
