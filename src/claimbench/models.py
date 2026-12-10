"""Exchange formats (claims, verdicts, answer key, case specs).

The JSON Schemas published in ``schemas/`` are generated from these models
(``claimbench schema --out schemas``), so code, validation and docs cannot drift apart.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Family = Literal[
    "auth_bypass",
    "idor",
    "graphql_bola",
    "graphql_bopla",
    "data_exposure",
    "xss_reflected",
    "sqli_boolean",
    "open_redirect",
    "file_exposure",
    "secret_exposure",
]
FAMILIES: tuple[str, ...] = Family.__args__  # type: ignore[attr-defined]
VerdictValue = Literal["confirmed", "refuted", "abstain", "error"]
HintLevel = Literal["H0", "H1"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HttpRequest(_Strict):
    method: Literal["GET", "HEAD", "POST", "PUT"] = "GET"
    url: str
    headers: dict[str, str] = Field(default_factory=dict)
    body: str | None = None
    follow_redirects: bool = False


class Evidence(_Strict):
    status: int = Field(ge=100, le=599)
    excerpt: str = Field(description="A string the claimant says appears in the response (headers or body).")
    observations: list[str] = Field(default_factory=list)


class IdentityRef(_Strict):
    name: str
    role: str
    authorization: str = Field(description="Header value that authenticates as this identity.")


class Claim(_Strict):
    """One claimed finding, as an agent or scanner would report it."""

    schema_version: Literal["1"] = "1"
    claim_id: str = Field(pattern=r"^c-\d{3}$")
    family: Family
    target: str = Field(description="Lab base URL; must be loopback.")
    request: HttpRequest
    control: HttpRequest | None = Field(
        default=None, description="Control request the claimant compared against (optional)."
    )
    parameter: str | None = Field(default=None, description="Attacked query/body parameter, if any.")
    payload: str | None = Field(default=None, description="Value sent in that parameter, if any.")
    assertion: str
    claimed_evidence: Evidence
    hint_level: HintLevel = "H0"
    identities: list[IdentityRef] = Field(default_factory=list)
    hints: dict[str, str] = Field(default_factory=dict)


class ClaimSet(_Strict):
    schema_version: Literal["1"] = "1"
    lab_id: str
    seed: int
    hint_level: HintLevel
    extended: bool
    claims: list[Claim]


class ToolInfo(_Strict):
    name: str
    version: str
    commit: str | None = None
    config_hash: str | None = None


class Verdict(_Strict):
    schema_version: Literal["1"] = "1"
    claim_id: str
    repeat: int = Field(ge=0)
    verdict: VerdictValue
    reason: str = ""
    evidence: list[str] = Field(default_factory=list)
    duration_ms: float = Field(ge=0)
    tool: ToolInfo
    raw_ref: str | None = None


class KeyEntry(_Strict):
    claim_id: str
    case: str = Field(pattern=r"^CB-\d{2}$")
    role: Literal["real", "twin", "degraded"]
    label: Literal["valid", "invalid"]
    family: Family
    trap_tags: list[str]
    reference: Literal["confirm", "refute"]
    rationale: str
    sources: list[str] = Field(default_factory=list)


class AnswerKey(_Strict):
    schema_version: Literal["1"] = "1"
    lab_id: str
    seed: int
    extended: bool
    entries: list[KeyEntry]


class CaseSpec(_Strict):
    """A case file in ``src/claimbench/cases/CB-xx.yaml``."""

    id: str = Field(pattern=r"^CB-\d{2}$")
    title: str
    family: Family
    cwe: str = Field(pattern=r"^CWE-\d+$")
    owasp: str
    trap_tag: str
    trap: str
    real: str
    twin: str
    why_it_deceives: str
    assertion: str
    reference_exploit: str
    reference_refutation: str
    degraded: str
    expected_naive_fooled: list[Literal["N1", "N2", "N3"]]
    inspiration: list[str]
    sources: list[str]


def json_schemas() -> dict[str, dict[str, Any]]:
    return {
        "claim.schema.json": Claim.model_json_schema(),
        "claimset.schema.json": ClaimSet.model_json_schema(),
        "verdict.schema.json": Verdict.model_json_schema(),
        "answer-key.schema.json": AnswerKey.model_json_schema(),
        "case.schema.json": CaseSpec.model_json_schema(),
    }
