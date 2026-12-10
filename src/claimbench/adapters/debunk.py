"""Adapter for debunk (https://github.com/iamwizzyg/debunk), called as an installed program.

debunk v1 replays GET/HEAD requests for six classes. Claims it cannot express (POST/PUT,
GraphQL, other classes) are declared unsupported: they are excluded and counted, never scored.

Verdict mapping: CONFIRMED -> confirmed, UNCONFIRMED -> refuted, INCONCLUSIVE -> abstain,
ERROR -> error. Hints: at H1 the claim's ``victim_text`` / ``protected_text`` are passed
through, which is exactly what debunk's README asks an operator to provide.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from claimbench.adapters.base import AdapterInfo, Outcome
from claimbench.models import Claim, KeyEntry, ToolInfo, VerdictValue

FAMILIES = ("xss_reflected", "sqli_boolean", "open_redirect", "idor", "auth_bypass", "file_exposure")
MAPPING: dict[str, str] = {
    "CONFIRMED": "confirmed",
    "UNCONFIRMED": "refuted",
    "INCONCLUSIVE": "abstain",
    "ERROR": "error",
}


class DebunkAdapter:
    def __init__(self, binary: str | None = None, repeats: int = 3, timeout: float = 120.0) -> None:
        self.binary = binary or os.environ.get("DEBUNK_BIN") or shutil.which("debunk") or "debunk"
        self.repeats = repeats
        self.timeout = timeout
        self._version: str | None = None

    def _tool_version(self) -> str:
        if self._version is None:
            try:
                out = subprocess.run(
                    [self.binary, "--version"], capture_output=True, text=True, timeout=30, check=False
                )
                self._version = (
                    (out.stdout or out.stderr).strip().splitlines()[-1] if out.returncode == 0 else "unknown"
                )
            except OSError:
                self._version = "not installed"
        return self._version

    def info(self) -> AdapterInfo:
        return AdapterInfo(
            tool=ToolInfo(
                name="debunk",
                version=self._tool_version(),
                commit=os.environ.get("DEBUNK_COMMIT"),
                config_hash=f"repeats={self.repeats},delay=0",
            ),
            families=FAMILIES,
            required_hints=("victim_text (idor)", "protected_text (auth_bypass)"),
            prerequisites=("debunk on PATH or DEBUNK_BIN",),
            mapping=MAPPING,
        )

    def supports(self, claim: Claim) -> bool:
        return claim.family in FAMILIES and claim.request.method in ("GET", "HEAD") and not claim.request.body

    def to_finding(self, claim: Claim) -> dict[str, object]:
        url = claim.request.url
        finding: dict[str, object] = {"id": claim.claim_id, "class": claim.family}
        if claim.family in ("xss_reflected", "sqli_boolean", "open_redirect") and claim.parameter:
            finding["target"] = url.split("?", 1)[0]
            finding["parameter"] = claim.parameter
            finding["payload"] = claim.payload or ""
            finding["request"] = {
                "method": claim.request.method,
                "url": url,
                "headers": claim.request.headers,
            }
        else:
            finding["target"] = url
            if claim.family in ("idor", "auth_bypass"):
                finding["request"] = {
                    "method": claim.request.method,
                    "url": url,
                    "headers": claim.request.headers,
                }
            if claim.family == "idor":
                # The object id lives in the path: debunk wants it as the payload, without a parameter.
                finding["payload"] = claim.payload or urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1]
        if claim.family == "idor" and "victim_text" in claim.hints:
            finding["victim_text"] = claim.hints["victim_text"]
        if claim.family == "auth_bypass" and "protected_text" in claim.hints:
            finding["protected_text"] = claim.hints["protected_text"]
        return finding

    def verify(self, claim: Claim, repeat: int, key: KeyEntry | None = None) -> Outcome:
        with tempfile.TemporaryDirectory(prefix="cb-debunk-") as tmp:
            fpath = Path(tmp) / "findings.json"
            fpath.write_text(json.dumps({"schema_version": 1, "findings": [self.to_finding(claim)]}))
            scope = Path(tmp) / "scope.txt"
            scope.write_text((urlsplit(claim.target).hostname or "127.0.0.1") + "\n")
            argv = [
                self.binary,
                str(fpath),
                "--json",
                "--scope",
                str(scope),
                "--delay",
                "0",
                "--repeats",
                str(self.repeats),
                "--timeout",
                "10",
            ]
            try:
                proc = subprocess.run(argv, capture_output=True, text=True, timeout=self.timeout, check=False)
            except subprocess.TimeoutExpired:
                return Outcome("error", "debunk timed out")
            except OSError as exc:
                return Outcome("error", f"debunk could not start: {exc}")
        try:
            data = json.loads(proc.stdout)
            f = data["findings"][0]
        except (ValueError, KeyError, IndexError, TypeError):
            return Outcome(
                "error",
                f"unparsable debunk output (exit {proc.returncode}): {proc.stderr[-300:]}",
                raw=proc.stdout[-2000:],
            )
        verdict: VerdictValue = MAPPING.get(str(f.get("verdict")), "error")  # type: ignore[assignment]
        return Outcome(
            verdict,
            f"{f.get('verdict')}: {f.get('reason', '')}",
            [str(e) for e in f.get("evidence", [])],
            raw=proc.stdout,
        )
