"""Published schemas are generated from the code (no drift) and validate real artifacts."""

from __future__ import annotations

import json

import jsonschema
from tests.conftest import ROOT

from claimbench.adapters import get_adapter
from claimbench.models import json_schemas
from claimbench.runner import run


def test_committed_schemas_match_code():
    for name, sch in json_schemas().items():
        on_disk = json.loads((ROOT / "schemas" / name).read_text())
        assert on_disk == sch, f"schemas/{name} is stale: run `claimbench schema --out schemas`"


def test_verdicts_validate(ext42, tmp_path):
    cs, key = ext42
    doc = run(cs, get_adapter("n2-excerpt"), tmp_path / "v", repeats=1)
    sch = json_schemas()["verdict.schema.json"]
    for v in doc["verdicts"]:
        jsonschema.validate(v, sch)
