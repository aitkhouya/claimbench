# What this project claims, and the test that backs each claim

| Claim | Backed by |
| --- | --- |
| Each of the 12 vulnerable endpoints is exploitable and each twin is not, on 20 seeds | `claimbench selftest --seeds 20`, `tests/test_lab.py` |
| Valid and invalid claims of a pair share assertion, family, method and claimed status | `tests/test_generator.py::test_valid_and_invalid_claims_share_the_same_evidence_shape` |
| Claims and lab responses contain no word or field that reveals a case or a side | `tests/test_generator.py::test_no_revealing_words_in_claims`, `tests/test_leak.py` |
| Each twin fools the naive heuristics listed in its case file | `tests/test_baselines.py` |
| The scorer is exact | `tests/test_scorer.py` (16 frozen datasets, property tests) |
| Same seed and versions give the same results | `tests/test_cli.py::test_bench_twice_is_reproducible` |
| claimbench never contacts a non-loopback address | `tests/test_security.py` |
| A dead lab or a broken adapter gives `error`, never `refuted`, and blocks publication | `tests/test_runner.py` |
| The Docker lab has no network, is non-root, read-only, capability-free, loopback-published | `tests/test_docker.py` |
| Schemas in `schemas/` are generated from the code | `tests/test_schemas.py` |
