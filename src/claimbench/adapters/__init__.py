"""Adapters turn a claim into a verdict. See docs/ADAPTERS.md for the contract."""

from __future__ import annotations

from claimbench.adapters.base import Adapter, AdapterInfo, Outcome
from claimbench.adapters.baselines import BASELINES, make_baseline
from claimbench.adapters.debunk import DebunkAdapter
from claimbench.adapters.subprocess_json import SubprocessAdapter

__all__ = [
    "BASELINES",
    "Adapter",
    "AdapterInfo",
    "DebunkAdapter",
    "Outcome",
    "SubprocessAdapter",
    "get_adapter",
    "make_baseline",
]


def get_adapter(spec: str, seed: int = 0, timeout: float = 60.0) -> Adapter:
    """``spec`` is a baseline name, ``debunk[:/path/to/debunk]`` or ``cmd:<command line>``.

    ``timeout`` (seconds) applies to each call of a ``cmd:`` adapter.
    """
    if spec in BASELINES:
        return make_baseline(spec, seed)
    if spec == "debunk" or spec.startswith("debunk:"):
        return DebunkAdapter(binary=spec.split(":", 1)[1] if ":" in spec else None)
    if spec.startswith("cmd:"):
        return SubprocessAdapter(spec[4:], timeout=timeout)
    raise ValueError(f"unknown adapter {spec!r}; try one of {sorted(BASELINES)}, debunk, cmd:<command>")
