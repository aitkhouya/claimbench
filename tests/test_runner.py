"""Runner, subprocess adapter contract, resume and CA-15 (no silent zero)."""

from __future__ import annotations

import json

import pytest
from tests.conftest import EXAMPLES, PY

from claimbench.adapters import SubprocessAdapter, get_adapter
from claimbench.generator import build
from claimbench.models import Verdict
from claimbench.runner import run
from claimbench.scorer import score
from claimbench.world import build_world


def test_subprocess_adapter_matches_builtin_n1(ext42, tmp_path):
    cs, key = ext42
    ext = run(cs, SubprocessAdapter(f"{PY} {EXAMPLES / 'status_check.py'}"), tmp_path / "ext", repeats=1)
    builtin = run(cs, get_adapter("n1-status"), tmp_path / "n1", repeats=1)
    e = {v["claim_id"]: v["verdict"] for v in ext["verdicts"]}
    b = {v["claim_id"]: v["verdict"] for v in builtin["verdicts"]}
    follow = {c.claim_id for c in cs.claims if c.request.follow_redirects}
    for cid in e:
        if cid in follow:
            assert e[cid] == "abstain"
        else:
            assert e[cid] == b[cid], cid
    assert ext["tool"]["name"] == "example-status-check"


@pytest.mark.parametrize("mode", ["crash", "badjson"])
def test_broken_adapters_give_errors_never_refuted(ext42, tmp_path, mode):
    cs, key = ext42
    doc = run(cs, SubprocessAdapter(f"{PY} {EXAMPLES / 'broken.py'} {mode}"), tmp_path / mode, repeats=1)
    assert {v["verdict"] for v in doc["verdicts"]} == {"error"}


def test_hanging_adapter_times_out(ext42, tmp_path):
    cs, _ = ext42
    small = cs.model_copy(update={"claims": cs.claims[:1]})
    ad = SubprocessAdapter(f"{PY} {EXAMPLES / 'broken.py'} hang", timeout=1.0)
    doc = run(small, ad, tmp_path / "hang", repeats=1)
    assert doc["verdicts"][0]["verdict"] == "error"
    assert "timed out" in doc["verdicts"][0]["reason"]


def test_lab_down_gives_errors_and_unpublishable(tmp_path):
    # CA-15: nothing listens on this port; even the oracle must not produce a verdict.
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    cs, key = build(build_world(42), f"http://127.0.0.1:{port}", "H0", False)
    for name in ("n2-excerpt", "oracle", "none"):
        doc = run(cs, get_adapter(name), tmp_path / name, repeats=1, key=key)
        assert {v["verdict"] for v in doc["verdicts"]} == {"error"}
        res = score([Verdict.model_validate(v) for v in doc["verdicts"]], key, doc["unsupported"])
        assert not res["publishable"]
        assert res["cells"]["TN"] == res["cells"]["FN"] == 0


def test_seed_mismatch_is_an_error(lab42, tmp_path):
    cs, key = build(build_world(43), lab42, "H0", False)  # lab runs seed 42
    doc = run(cs, get_adapter("all"), tmp_path / "mm", repeats=1)
    assert {v["verdict"] for v in doc["verdicts"]} == {"error"}
    assert "seed mismatch" in doc["verdicts"][0]["reason"]


def test_resume_skips_done_work(ext42, tmp_path):
    cs, key = ext42
    out = tmp_path / "resume"
    run(cs.model_copy(update={"claims": cs.claims[:5]}), get_adapter("n1-status"), out, repeats=2)
    lines_before = (out / "verdicts.jsonl").read_text().splitlines()
    assert len(lines_before) == 10
    doc = run(cs, get_adapter("n1-status"), out, repeats=2)
    assert len(doc["verdicts"]) == 2 * len(cs.claims)
    lines_after = (out / "verdicts.jsonl").read_text().splitlines()
    assert lines_after[:10] == lines_before
    assert len(lines_after) == 2 * len(cs.claims)
    json.loads((out / "run.json").read_text())


def test_parallel_workers_same_verdicts(ext42, tmp_path):
    cs, _ = ext42
    stateless = cs.model_copy(update={"claims": [c for c in cs.claims if c.request.method == "GET"]})
    a = run(stateless, get_adapter("n2-excerpt"), tmp_path / "w1", repeats=1, workers=1)
    b = run(stateless, get_adapter("n2-excerpt"), tmp_path / "w4", repeats=1, workers=4)
    assert [v["verdict"] for v in a["verdicts"]] == [v["verdict"] for v in b["verdicts"]]


def test_debunk_adapter_unavailable_is_error_not_refuted(ext42, tmp_path):
    cs, _ = ext42
    ad = get_adapter("debunk:/nonexistent/debunk")
    doc = run(cs, ad, tmp_path / "dbk", repeats=1)
    assert doc["unsupported"]
    assert {v["verdict"] for v in doc["verdicts"]} == {"error"}


def test_debunk_finding_translation(ext42):
    from claimbench.adapters.debunk import DebunkAdapter

    cs, key = ext42
    ad = DebunkAdapter(binary="debunk")
    entries = {e.claim_id: e for e in key.entries}
    supported = [c for c in cs.claims if ad.supports(c)]
    assert {c.family for c in supported} <= {
        "xss_reflected",
        "sqli_boolean",
        "open_redirect",
        "idor",
        "auth_bypass",
        "file_exposure",
    }
    assert all(c.request.method == "GET" for c in supported)
    for c in supported:
        f = ad.to_finding(c)
        assert f["id"] == c.claim_id and f["class"] == c.family
        if c.family == "idor":
            assert f["payload"] and "parameter" not in f
    assert {entries[c.claim_id].case for c in supported} == {
        "CB-01",
        "CB-03",
        "CB-08",
        "CB-09",
        "CB-10",
        "CB-11",
    }
