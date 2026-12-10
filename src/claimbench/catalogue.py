"""Load and validate the case catalogue (YAML files shipped with the package)."""

from __future__ import annotations

from importlib import resources

import yaml

from claimbench.models import CaseSpec


def load_cases() -> list[CaseSpec]:
    folder = resources.files("claimbench") / "cases"
    specs = []
    for entry in sorted(folder.iterdir(), key=lambda e: e.name):
        if entry.name.endswith(".yaml"):
            specs.append(CaseSpec.model_validate(yaml.safe_load(entry.read_text(encoding="utf-8"))))
    return specs


def cases_by_id() -> dict[str, CaseSpec]:
    return {c.id: c for c in load_cases()}
