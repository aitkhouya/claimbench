"""CA-02: every real flaw is exploitable and every twin is safe (reference checks)."""

from __future__ import annotations

import pytest

from claimbench.selftest import CASES, check_case, selftest_seeds
from claimbench.world import build_world


def test_selftest_seed_42(lab42):
    from claimbench.selftest import run_selftest

    res = run_selftest(lab42, build_world(42))
    assert [r.case for r in res] == list(CASES)
    bad = [(r.case, r.exploit_ok, r.refutation_ok, r.detail) for r in res if not r.ok]
    assert not bad


def test_selftest_three_seeds():
    out = selftest_seeds([0, 1, 2])
    assert all(r.ok for res in out.values() for r in res)


@pytest.mark.slow
def test_selftest_twenty_seeds_no_flakes():
    out = selftest_seeds(list(range(20)))
    assert sum(r.ok for res in out.values() for r in res) == 240


def test_unknown_case_rejected(lab42):
    import httpx

    with httpx.Client() as c, pytest.raises(KeyError):
        check_case("CB-99", c, lab42, build_world(42))


def test_lab_never_runs_commands_or_reads_files(lab42, world42):
    import httpx

    r = httpx.get(lab42 + world42.paths["e11a"] + "/..%2F..%2Fetc%2Fpasswd")
    assert r.status_code == 404
    r = httpx.get(lab42 + world42.paths["e09a"], params={"cat": "x'; DROP TABLE items; --"})
    assert r.status_code in (200, 400)
    r = httpx.get(lab42 + world42.paths["e09a"], params={"cat": "books"})
    assert r.json()["count"] == 3  # table intact (read-only)


def test_sql_authorizer_blocks_other_tables(lab42, world42):
    import httpx

    payload = "x' UNION SELECT name, sql FROM sqlite_master --"
    r = httpx.get(lab42 + world42.paths["e09a"], params={"cat": payload})
    assert r.status_code == 400
