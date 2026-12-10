# Changelog

All notable changes to this project are documented here. Format: Keep a Changelog; versioning: SemVer.

## [0.1.0] - 2026-12-06

### Added
- Local lab (FastAPI + graphql-core) with 12 pairs of endpoints (CB-01 to CB-12) over 10 families.
- Seeded generator: unlabeled claim sets (24 base, 36 extended) and a separate YAML answer key.
- Hint levels H0 and H1.
- Runner with repeats, per-claim timeout, bounded parallelism, resume and lab health checks.
- Scorer: tri-state verdicts, FCR, TPR, abstention, precision, J, stability, Wilson 95 % intervals,
  breakdowns per family, trap and role.
- Baselines: all, none, random, oracle, N1 status, N2 excerpt, N3 control.
- Subprocess JSON adapter protocol, debunk adapter, example external adapter.
- Reports: Markdown scorecard, results JSON, run manifest with SHA-256, SARIF 2.1.0.
- JSON Schemas generated from the code.
- Docker Compose with a network-less lab container behind a loopback-only forwarder.
