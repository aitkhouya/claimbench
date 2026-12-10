from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from claimbench.generator import build
from claimbench.models import AnswerKey, ClaimSet
from claimbench.selftest import lab_in_thread
from claimbench.world import World, build_world

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples" / "adapters"
PY = sys.executable


@pytest.fixture(scope="session")
def lab42() -> Iterator[str]:
    with lab_in_thread(42) as base:
        yield base


@pytest.fixture(scope="session")
def world42() -> World:
    return build_world(42)


@pytest.fixture(scope="session")
def ext42(lab42: str, world42: World) -> tuple[ClaimSet, AnswerKey]:
    return build(world42, lab42, "H0", extended=True)
