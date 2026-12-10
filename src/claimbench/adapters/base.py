"""Adapter contract."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from claimbench.models import Claim, KeyEntry, ToolInfo, VerdictValue


@dataclass
class AdapterInfo:
    tool: ToolInfo
    families: tuple[str, ...] | None  # None = every family
    required_hints: tuple[str, ...] = ()
    prerequisites: tuple[str, ...] = ()
    mapping: dict[str, str] = field(default_factory=dict)
    deterministic: bool = True
    needs_key: bool = False  # only the oracle baseline


@dataclass
class Outcome:
    verdict: VerdictValue
    reason: str = ""
    evidence: list[str] = field(default_factory=list)
    raw: str | None = None


class Adapter(Protocol):
    def info(self) -> AdapterInfo: ...

    def supports(self, claim: Claim) -> bool: ...

    def verify(self, claim: Claim, repeat: int, key: KeyEntry | None = None) -> Outcome: ...
