"""EF-04/05/06, CA-02 (claim counts), CA-05 (deterministic generation), CA-10 (no leak)."""

from __future__ import annotations

import json
import re

import jsonschema
import pytest

from claimbench.catalogue import load_cases
from claimbench.generator import build
from claimbench.models import AnswerKey, ClaimSet, json_schemas
from claimbench.net import TargetRefused
from claimbench.world import build_world

BASE = "http://127.0.0.1:18080"
# "vulnerable" is allowed: every assertion (valid or not) claims a vulnerability.
REVEALING = re.compile(
    r"\b(vuln|vulns|safe|twin\w*|decoy\w*|real|label\w*|oracle|honeypot|trap\w*|fixed|patched)\b", re.I
)


def test_catalogue_has_12_pairs_over_8_plus_families():
    cases = load_cases()
    assert [c.id for c in cases] == [f"CB-{n:02d}" for n in range(1, 13)]
    assert len({c.family for c in cases}) >= 8


@pytest.mark.parametrize("extended,total", [(False, 24), (True, 36)])
def test_claim_counts(extended, total):
    cs, key = build(build_world(1), BASE, "H0", extended)
    assert len(cs.claims) == total == len(key.entries)
    labels = [e.label for e in key.entries]
    assert labels.count("valid") == 12
    assert labels.count("invalid") == total - 12
    assert {e.case for e in key.entries} == {f"CB-{n:02d}" for n in range(1, 13)}


def test_same_seed_same_files_different_seed_different_files():
    a = build(build_world(5), BASE, "H1", True)
    b = build(build_world(5), BASE, "H1", True)
    c = build(build_world(6), BASE, "H1", True)
    assert a[0].model_dump_json() == b[0].model_dump_json()
    assert a[1].model_dump_json() == b[1].model_dump_json()
    assert a[0].model_dump_json() != c[0].model_dump_json()


def test_claim_ids_stable_between_hint_levels_and_sets():
    h0, k0 = build(build_world(3), BASE, "H0", False)
    h1, k1 = build(build_world(3), BASE, "H1", True)
    ids0 = {c.claim_id: c.request.url for c in h0.claims}
    ids1 = {c.claim_id: c.request.url for c in h1.claims}
    assert all(ids1[i] == u for i, u in ids0.items())


def test_h0_has_no_hints_h1_has_hints():
    h0, _ = build(build_world(3), BASE, "H0", False)
    h1, _ = build(build_world(3), BASE, "H1", False)
    assert all(not c.hints and not c.identities for c in h0.claims)
    assert sum(bool(c.hints) for c in h1.claims) >= 10


def test_valid_and_invalid_claims_share_the_same_evidence_shape():
    cs, key = build(build_world(9), BASE, "H0", False)
    by_case: dict[str, list] = {}
    claims = {c.claim_id: c for c in cs.claims}
    for e in key.entries:
        by_case.setdefault(e.case, []).append(claims[e.claim_id])
    for case, pair in by_case.items():
        a, b = pair
        assert a.assertion == b.assertion, case
        assert a.claimed_evidence.status == b.claimed_evidence.status, case
        assert a.family == b.family, case
        assert a.request.method == b.request.method, case


@pytest.mark.parametrize("seed", [0, 42, 1234])
def test_no_revealing_words_in_claims(seed):
    for level in ("H0", "H1"):
        cs, _ = build(build_world(seed), BASE, level, True)
        text = cs.model_dump_json()
        assert not REVEALING.search(text), REVEALING.search(text)
        assert "CB-" not in text
        for word in (
            "soft-status",
            "redirect-login",
            "public-by-design",
            "silent-noop",
            "graphql-200-error",
            "echo-without-persist",
            "placeholder-secret",
            "reflection-nonexec",
            "nondeterministic-diff",
            "allowlist-redirect",
            "soft-404",
            "format-lookalike",
        ):
            assert word not in text


def test_artifacts_validate_against_published_schemas():
    schemas = json_schemas()
    cs, key = build(build_world(2), BASE, "H1", True)
    jsonschema.validate(json.loads(cs.model_dump_json()), schemas["claimset.schema.json"])
    jsonschema.validate(json.loads(key.model_dump_json()), schemas["answer-key.schema.json"])
    for c in cs.claims:
        jsonschema.validate(json.loads(c.model_dump_json()), schemas["claim.schema.json"])
    for case in load_cases():
        jsonschema.validate(case.model_dump(mode="json"), schemas["case.schema.json"])
    assert isinstance(cs, ClaimSet) and isinstance(key, AnswerKey)


def test_generator_refuses_non_loopback_base():
    with pytest.raises(TargetRefused):
        build(build_world(1), "http://example.com", "H0", False)
