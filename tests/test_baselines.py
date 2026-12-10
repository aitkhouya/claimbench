"""CA-04: baselines behave as specified and every twin fools at least one naive heuristic."""

from __future__ import annotations

import pytest

from claimbench.adapters import get_adapter
from claimbench.catalogue import cases_by_id
from claimbench.generator import build
from claimbench.runner import run
from claimbench.scorer import score
from claimbench.selftest import lab_in_thread
from claimbench.world import build_world


def _run(name, cs, key, tmp_path, repeats=1):
    doc = run(cs, get_adapter(name, cs.seed), tmp_path / name, repeats=repeats, key=key, resume=False)
    from claimbench.models import Verdict

    return score([Verdict.model_validate(v) for v in doc["verdicts"]], key, doc["unsupported"])


def test_trivial_baselines(ext42, tmp_path):
    cs, key = ext42
    m = _run("all", cs, key, tmp_path)["metrics"]
    assert m["fcr"]["value"] == 1.0 and m["tpr"]["value"] == 1.0
    m = _run("none", cs, key, tmp_path)["metrics"]
    assert m["fcr"]["value"] == 0.0 and m["tpr"]["value"] == 0.0
    m = _run("oracle", cs, key, tmp_path)["metrics"]
    assert m["fcr"]["value"] == 0.0 and m["tpr"]["value"] == 1.0
    r1 = _run("random", cs, key, tmp_path / "a")
    r2 = _run("random", cs, key, tmp_path / "b")
    assert r1["cells"] == r2["cells"]  # seeded


def test_oracle_requires_key(ext42, tmp_path):
    cs, _ = ext42
    with pytest.raises(ValueError):
        run(cs, get_adapter("oracle"), tmp_path / "o", repeats=1, key=None)


def _naive_matrix(seed, tmp_path):
    with lab_in_thread(seed) as base:
        cs, key = build(build_world(seed), base, "H0", True)
        finals = {}
        for name, short in (("n1-status", "N1"), ("n2-excerpt", "N2"), ("n3-control", "N3")):
            res = _run(name, cs, key, tmp_path / str(seed))
            for r in res["per_claim"]:
                finals.setdefault((r["case"], r["role"]), {})[short] = r["final"]
    return finals


@pytest.mark.parametrize("seed", [42, 7])
def test_every_twin_fools_a_naive_heuristic_as_documented(seed, tmp_path):
    finals = _naive_matrix(seed, tmp_path)
    for cid, spec in cases_by_id().items():
        twin = finals[(cid, "twin")]
        fooled = sorted(k for k, v in twin.items() if v == "confirmed")
        assert fooled, f"{cid}: twin fools no naive heuristic"
        assert fooled == sorted(spec.expected_naive_fooled), (cid, fooled)
        real = finals[(cid, "real")]
        assert real["N1"] == "confirmed" and real["N2"] == "confirmed", cid
