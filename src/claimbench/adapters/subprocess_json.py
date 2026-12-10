"""Generic subprocess adapter: claim JSON on stdin, verdict JSON on stdout.

Protocol ``claimbench-adapter/1``:

* ``<command> --describe`` prints ``{"name", "version", "commit"?, "families"?, "required_hints"?,
  "mapping"?}`` and exits 0.
* ``<command>`` receives one claim (JSON) on stdin and prints
  ``{"verdict": "confirmed|refuted|abstain|error", "reason"?: str, "evidence"?: [str]}``.

A timeout, a non-zero exit code or unparsable output becomes ``error``, never ``refuted``.
"""

from __future__ import annotations

import hashlib
import json
import shlex
import subprocess

from claimbench.adapters.base import AdapterInfo, Outcome
from claimbench.models import Claim, KeyEntry, ToolInfo

VALID = {"confirmed", "refuted", "abstain", "error"}


class SubprocessAdapter:
    def __init__(self, command: str, timeout: float = 60.0) -> None:
        self.argv = shlex.split(command)
        if not self.argv:
            raise ValueError("empty adapter command")
        self.timeout = timeout
        self._info: AdapterInfo | None = None

    def info(self) -> AdapterInfo:
        if self._info is None:
            proc = subprocess.run(
                [*self.argv, "--describe"], capture_output=True, text=True, timeout=self.timeout, check=False
            )
            if proc.returncode != 0:
                raise RuntimeError(f"adapter --describe failed ({proc.returncode}): {proc.stderr[-300:]}")
            d = json.loads(proc.stdout)
            fams = d.get("families")
            self._info = AdapterInfo(
                tool=ToolInfo(
                    name=str(d["name"]),
                    version=str(d["version"]),
                    commit=d.get("commit"),
                    config_hash=hashlib.sha256(" ".join(self.argv).encode()).hexdigest()[:12],
                ),
                families=tuple(fams) if fams else None,
                required_hints=tuple(d.get("required_hints", [])),
                mapping=dict(d.get("mapping", {})),
                deterministic=bool(d.get("deterministic", True)),
            )
        return self._info

    def supports(self, claim: Claim) -> bool:
        fams = self.info().families
        return fams is None or claim.family in fams

    def verify(self, claim: Claim, repeat: int, key: KeyEntry | None = None) -> Outcome:
        try:
            proc = subprocess.run(
                self.argv,
                input=claim.model_dump_json(),
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return Outcome("error", f"adapter timed out after {self.timeout}s")
        except OSError as exc:
            return Outcome("error", f"adapter could not start: {exc}")
        if proc.returncode != 0:
            return Outcome(
                "error", f"adapter exit code {proc.returncode}: {proc.stderr.strip()[-300:]}", raw=proc.stdout
            )
        try:
            d = json.loads(proc.stdout)
            verdict = d["verdict"]
            if verdict not in VALID:
                raise ValueError(verdict)
        except (ValueError, KeyError, TypeError) as exc:
            return Outcome("error", f"unparsable adapter output: {exc!r}", raw=proc.stdout[-2000:])
        return Outcome(verdict, str(d.get("reason", "")), [str(e) for e in d.get("evidence", [])], raw=proc.stdout)
