"""Optional end-to-end check with a real debunk install (CA-11). Skipped unless DEBUNK_BIN is set."""

from __future__ import annotations

import os

import pytest

from claimbench.adapters import get_adapter
from claimbench.models import Verdict
from claimbench.runner import run
from claimbench.scorer import score

DEBUNK = os.environ.get("DEBUNK_BIN")
pytestmark = pytest.mark.skipif(not DEBUNK, reason="set DEBUNK_BIN to a debunk executable")


def test_debunk_end_to_end(ext42, tmp_path):
    cs, key = ext42
    ad = get_adapter(f"debunk:{DEBUNK}")
    doc = run(cs, ad, tmp_path / "dbk", repeats=1)
    assert doc["unsupported"], "POST/PUT/GraphQL claims must be excluded"
    res = score([Verdict.model_validate(v) for v in doc["verdicts"]], key, doc["unsupported"])
    assert res["metrics"]["errors"] == 0
    assert res["metrics"]["N"] == len(cs.claims) - len(doc["unsupported"])
