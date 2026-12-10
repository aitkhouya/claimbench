"""Reports: SARIF 2.1.0 shape, scorecard content, manifest completeness (CA-12)."""

from __future__ import annotations

import json

from claimbench.adapters import get_adapter
from claimbench.models import Verdict
from claimbench.report import build_manifest, build_results, manifest_problems, sarif, scorecard_md
from claimbench.runner import run
from claimbench.scorer import score


def _results(ext42, tmp_path, name="n1-status"):
    cs, key = ext42
    doc = run(cs, get_adapter(name), tmp_path / name, repeats=1, key=key)
    sc = score([Verdict.model_validate(v) for v in doc["verdicts"]], key, doc["unsupported"])
    return cs, key, build_results(sc, doc)


def test_sarif_has_one_result_per_false_confirmation(ext42, tmp_path):
    cs, key, res = _results(ext42, tmp_path)
    claims = {c.claim_id: json.loads(c.model_dump_json()) for c in cs.claims}
    doc = sarif(res, claims)
    assert doc["version"] == "2.1.0"
    run0 = doc["runs"][0]
    assert run0["tool"]["driver"]["name"] == "claimbench"
    assert len(run0["results"]) == res["cells"]["FC"] > 0
    rule_ids = {r["id"] for r in run0["tool"]["driver"]["rules"]}
    for r in run0["results"]:
        assert r["ruleId"] in rule_ids
        assert r["level"] == "error"
        assert r["locations"][0]["physicalLocation"]["artifactLocation"]["uri"].startswith("http://127.0.0.1")
        assert r["message"]["text"]


def test_sarif_empty_for_oracle(ext42, tmp_path):
    cs, key, res = _results(ext42, tmp_path, "oracle")
    assert sarif(res, {})["runs"][0]["results"] == []


def test_scorecard_has_intervals_and_limits(ext42, tmp_path):
    _, _, res = _results(ext42, tmp_path)
    md = scorecard_md(res, {"commands": ["claimbench bench --seed 42"]})
    assert "95 % CI" in md and "False confirmation rate" in md
    assert "zero false positive" not in md.lower()
    assert "not real-world error rates" in md
    assert "claimbench bench --seed 42" in md


def test_manifest_problems(ext42, tmp_path):
    _, _, res = _results(ext42, tmp_path)
    m = build_manifest(res, {}, ["claimbench run ..."])
    m["claimbench"]["commit"] = "abc"
    assert manifest_problems(m) == []
    m2 = dict(m, commands=[])
    assert "commands missing" in manifest_problems(m2)
    m3 = json.loads(json.dumps(m))
    m3["tool"] = {"name": "debunk", "version": "0.1.1", "commit": None}
    assert any("commit" in p for p in manifest_problems(m3))
    m4 = json.loads(json.dumps(m))
    m4["claimbench"]["commit"] = "abc-dirty"
    assert any("uncommitted" in p for p in manifest_problems(m4))
    m5 = json.loads(json.dumps(m))
    m5["hint_level"] = None
    assert "hint level missing" in manifest_problems(m5)
