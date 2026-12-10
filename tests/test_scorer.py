"""CA-03: the scorer is exact on frozen datasets and satisfies properties."""

from __future__ import annotations

import random

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from claimbench.models import AnswerKey, KeyEntry, ToolInfo, Verdict
from claimbench.scorer import final_verdict, score

TOOL = ToolInfo(name="t", version="1")


def key_of(labels: list[str]) -> AnswerKey:
    entries = [
        KeyEntry(
            claim_id=f"c-{i:03d}",
            case=f"CB-{(i % 12) + 1:02d}",
            role="real" if lab == "valid" else "twin",
            label=lab,
            family="idor",
            trap_tags=["t1" if i % 2 else "t2"],
            reference="confirm" if lab == "valid" else "refute",
            rationale="x",
        )
        for i, lab in enumerate(labels, start=1)
    ]
    return AnswerKey(lab_id="L", seed=0, extended=False, entries=entries)


def verdicts_of(finals: list[list[str]]) -> list[Verdict]:
    out = []
    for i, vs in enumerate(finals, start=1):
        for r, v in enumerate(vs):
            out.append(Verdict(claim_id=f"c-{i:03d}", repeat=r, verdict=v, duration_ms=1.0, tool=TOOL))
    return out


C, R, A, E = "confirmed", "refuted", "abstain", "error"

# (labels, verdicts per claim, expected cells, expected fcr, expected tpr, expected abstention)
FROZEN = [
    (["valid", "invalid"], [[C], [C]], dict(TP=1, FC=1), 1.0, 1.0, 0.0),
    (["valid", "invalid"], [[R], [R]], dict(FN=1, TN=1), 0.0, 0.0, 0.0),
    (["valid", "invalid"], [[A], [A]], dict(A_v=1, A_i=1), 0.0, 0.0, 1.0),
    (["valid", "invalid"], [[E], [E]], dict(E_v=1, E_i=1), None, None, None),
    (
        ["valid"] * 3 + ["invalid"] * 3,
        [[C], [C], [R], [C], [R], [A]],
        dict(TP=2, FN=1, FC=1, TN=1, A_i=1),
        1 / 3,
        2 / 3,
        1 / 6,
    ),
    (["valid", "invalid"], [[C, C, R], [C, R, R]], dict(TP=1, TN=1), 0.0, 1.0, 0.0),
    (["valid", "invalid"], [[C, R], [C, A]], dict(A_v=1, A_i=1), 0.0, 0.0, 1.0),  # no strict majority
    (["valid", "invalid"], [[C, R, A], [E, E, C]], dict(A_v=1, E_i=1), None, 0.0, 1.0),
    (["invalid"] * 4, [[C], [C], [C], [R]], dict(FC=3, TN=1), 0.75, None, 0.0),
    (["valid"] * 4, [[C], [R], [A], [C]], dict(TP=2, FN=1, A_v=1), None, 0.5, 0.25),
    (
        ["valid", "invalid", "invalid"],
        [[C, C, C], [R, R, C], [A, A, A]],
        dict(TP=1, TN=1, A_i=1),
        0.0,
        1.0,
        1 / 3,
    ),
    (["valid", "invalid"], [[], [C]], dict(E_v=1, FC=1), 1.0, None, 0.0),  # missing verdict -> error
    (["invalid"] * 12, [[R]] * 12, dict(TN=12), 0.0, None, 0.0),
    (["invalid"] * 12, [[C]] * 3 + [[R]] * 9, dict(FC=3, TN=9), 0.25, None, 0.0),
    (["valid"] * 12 + ["invalid"] * 24, [[C]] * 12 + [[C]] * 24, dict(TP=12, FC=24), 1.0, 1.0, 0.0),
    (
        ["valid"] * 2 + ["invalid"] * 2,
        [[E, E, R], [C, C, C], [A, R, R], [C, A, C]],
        dict(E_v=1, TP=1, TN=1, FC=1),
        0.5,
        1.0,
        0.0,
    ),
]


@pytest.mark.parametrize(("labels", "finals", "cells", "fcr", "tpr", "abst"), FROZEN)
def test_frozen_datasets(labels, finals, cells, fcr, tpr, abst):
    res = score(verdicts_of(finals), key_of(labels))
    expected = {k: 0 for k in ("TP", "FN", "A_v", "FC", "TN", "A_i", "E_v", "E_i")} | cells
    assert res["cells"] == expected
    m = res["metrics"]
    for got, exp in ((m["fcr"]["value"], fcr), (m["tpr"]["value"], tpr), (m["abstention"]["value"], abst)):
        if exp is None:
            assert got is None
        else:
            assert got == pytest.approx(exp, abs=1e-9)


def test_frozen_dataset_count():
    assert len(FROZEN) >= 15


def test_final_verdict_rules():
    assert final_verdict([]) == "error"
    assert final_verdict([C, C, R]) == C
    assert final_verdict([C, R]) == A
    assert final_verdict([E, E, C]) == E


def test_unsupported_are_excluded_and_counted():
    res = score(verdicts_of([[C], [C]]), key_of(["valid", "invalid"]), unsupported=["c-002"])
    assert res["unsupported"] == ["c-002"]
    assert res["metrics"]["N_i"] == 0 and res["metrics"]["fcr"]["value"] is None


def test_error_threshold_makes_run_unpublishable():
    res = score(verdicts_of([[E], [R], [R]]), key_of(["valid", "invalid", "invalid"]))
    assert not res["publishable"]
    assert "error rate" in res["not_publishable_reasons"][0]


def test_breakdowns():
    res = score(verdicts_of([[C], [C], [R], [R]]), key_of(["valid", "invalid", "valid", "invalid"]))
    assert set(res["by_trap"]) == {"t1", "t2"}
    assert res["by_role"]["twin"]["cells"]["FC"] == 1


values = st.sampled_from([C, R, A, E])


@settings(max_examples=250)
@given(
    st.lists(
        st.tuples(st.sampled_from(["valid", "invalid"]), st.lists(values, min_size=1, max_size=3)),
        min_size=1,
        max_size=40,
    ),
    st.randoms(),
)
def test_properties(data, rnd):
    labels = [d[0] for d in data]
    finals = [d[1] for d in data]
    res = score(verdicts_of(finals), key_of(labels))
    m = res["metrics"]
    for name in ("fcr", "tpr", "abstention", "wrong_refusal", "coverage", "precision", "fcr_decided"):
        v = m[name]["value"]
        assert v is None or 0.0 <= v <= 1.0
    assert m["N"] + m["errors"] == len(data)
    shuffled = verdicts_of(finals)
    rnd.shuffle(shuffled)
    assert score(shuffled, key_of(labels))["cells"] == res["cells"]  # order invariance


@settings(max_examples=200)
@given(
    st.lists(st.sampled_from(["valid", "invalid"]), min_size=2, max_size=40).filter(
        lambda xs: "valid" in xs and "invalid" in xs
    )
)
def test_trivial_baselines_have_zero_j(labels):
    for v in (C, R):
        res = score(verdicts_of([[v]] * len(labels)), key_of(labels))
        assert res["metrics"]["j"] == pytest.approx(0.0)


@settings(max_examples=200)
@given(st.lists(st.sampled_from(["valid", "invalid"]), min_size=1, max_size=40))
def test_oracle_is_perfect(labels):
    res = score(verdicts_of([[C if lab == "valid" else R] for lab in labels]), key_of(labels))
    m = res["metrics"]
    assert m["fcr"]["value"] in (0.0, None)
    assert m["tpr"]["value"] in (1.0, None)


def test_large_scoring_is_fast():
    import time

    labels = ["valid", "invalid"] * 1667
    finals = [[random.Random(i).choice([C, R, A])] * 3 for i in range(len(labels))]
    vs = verdicts_of(finals)
    assert len(vs) >= 10_000
    t0 = time.perf_counter()
    score(vs, key_of(labels))
    assert time.perf_counter() - t0 < 5.0
