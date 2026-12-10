"""Reports: results JSON, Markdown scorecard, run manifest, SARIF 2.1.0 of false confirmations."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from claimbench import SCHEMA_VERSION, __version__

LIMITS = (
    "These are diagnostics on cases designed to deceive, not real-world error rates. "
    "0 false confirmations out of 12 invalid claims (base set) is still compatible with a true rate "
    "of up to 24 %, and out of 24 (extended set) with up to 14 % (Wilson 95 %); "
    "intervals are part of every number."
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_commit(repo: Path | None = None) -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            cwd=repo or Path(__file__).resolve().parent,
            timeout=5,
        )
        if out.returncode != 0:
            return None
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
            check=False,
            cwd=repo or Path(__file__).resolve().parent,
            timeout=5,
        )
        return out.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")
    except OSError:
        return None


def fmt_rate(r: dict[str, Any] | None) -> str:
    if not r or r.get("value") is None:
        return "n/a"
    ci = r["ci95"]
    return f"{r['value'] * 100:.1f} % ({r['k']}/{r['n']}; 95 % CI {ci[0] * 100:.1f}-{ci[1] * 100:.1f})"


def short_rate(r: dict[str, Any] | None) -> str:
    if not r or r.get("value") is None:
        return "n/a"
    return f"{r['value'] * 100:.0f} % [{r['ci95'][0] * 100:.0f}-{r['ci95'][1] * 100:.0f}]"


def fmt_j(j: float | None) -> str:
    return "n/a" if j is None else f"{j * 100:+.1f}"


def build_results(score: dict[str, Any], run_doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "claimbench_version": __version__,
        "tool": run_doc["tool"],
        "adapter": run_doc.get("adapter", {}),
        "hint_level": run_doc["hint_level"],
        "seed": run_doc["seed"],
        "lab_id": run_doc["lab_id"],
        "extended": run_doc["extended"],
        "repeats": run_doc["repeats"],
        **score,
    }


def build_manifest(
    results: dict[str, Any], files: dict[str, Path], commands: list[str], extra: dict[str, Any] | None = None
) -> dict[str, Any]:
    tool = results["tool"]
    commit = git_commit()
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "claimbench": {"version": __version__, "commit": commit},
        "tool": tool,
        "hint_level": results["hint_level"],
        "seed": results["seed"],
        "lab_id": results["lab_id"],
        "repeats": results["repeats"],
        "extended": results["extended"],
        "platform": {
            "python": sys.version.split()[0],
            "implementation": platform.python_implementation(),
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
        },
        "commands": commands,
        "files_sha256": {name: sha256_file(p) for name, p in sorted(files.items()) if p.exists()},
        **(extra or {}),
    }


def manifest_problems(manifest: dict[str, Any]) -> list[str]:
    problems = []
    tool = manifest.get("tool", {})
    if not tool.get("version") or tool.get("version") in ("unknown", "not installed"):
        problems.append("tool version missing")
    third_party = not str(tool.get("name", "")).startswith("baseline:")
    if third_party and not tool.get("commit"):
        problems.append("third-party tool commit missing (set it, e.g. DEBUNK_COMMIT)")
    if not manifest.get("claimbench", {}).get("commit"):
        problems.append("claimbench commit missing (run from a git checkout)")
    elif str(manifest["claimbench"]["commit"]).endswith("-dirty"):
        problems.append("claimbench working tree has uncommitted changes")
    if not manifest.get("commands"):
        problems.append("commands missing")
    if manifest.get("hint_level") not in ("H0", "H1"):
        problems.append("hint level missing")
    if manifest.get("seed") is None:
        problems.append("seed missing")
    return problems


def scorecard_md(results: dict[str, Any], manifest: dict[str, Any] | None = None) -> str:
    m = results["metrics"]
    t = results["tool"]
    lines = [
        f"# claimbench scorecard: {t['name']}",
        "",
        f"- claimbench {results['claimbench_version']} · tool `{t['name']}` {t['version']}"
        + (f" (commit `{t['commit']}`)" if t.get("commit") else ""),
        f"- seed {results['seed']} · lab `{results['lab_id']}` · hints **{results['hint_level']}** · "
        f"repeats k={results['repeats']} · {'extended' if results['extended'] else 'base'} claim set",
        f"- scored: N_v={m['N_v']} valid, N_i={m['N_i']} invalid · errors: {m['errors']} · "
        f"unsupported (excluded): {len(results['unsupported'])}",
        f"- publishable: **{'yes' if results['publishable'] else 'no'}**"
        + ("" if results["publishable"] else " (" + "; ".join(results["not_publishable_reasons"]) + ")"),
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| **False confirmation rate (FCR)** | {fmt_rate(m['fcr'])} |",
        f"| FCR among decided invalid claims | {fmt_rate(m['fcr_decided'])} |",
        f"| True positive rate (TPR) | {fmt_rate(m['tpr'])} |",
        f"| Wrong refusals | {fmt_rate(m['wrong_refusal'])} |",
        f"| Abstention | {fmt_rate(m['abstention'])} |",
        f"| Confirmation precision | {fmt_rate(m['precision'])} |",
        f"| J = TPR - FCR (points) | {fmt_j(m['j'])} |",
        f"| Stability over k repeats | {fmt_rate(results['stability'])} |",
        "",
        "## By trap",
        "",
        "| Trap | Invalid claims | False confirmations | Abstain |",
        "| --- | --- | --- | --- |",
    ]
    for trap, b in results["by_trap"].items():
        c = b["cells"]
        n_i = c["FC"] + c["TN"] + c["A_i"]
        if n_i:
            lines.append(f"| `{trap}` | {n_i} | {c['FC']} | {c['A_i']} |")
    lines += ["", "## By family", "", "| Family | TP/N_v | FC/N_i | Abstain |", "| --- | --- | --- | --- |"]
    for fam, b in results["by_family"].items():
        c, mm = b["cells"], b["metrics"]
        lines.append(f"| `{fam}` | {c['TP']}/{mm['N_v']} | {c['FC']}/{mm['N_i']} | {c['A_v'] + c['A_i']} |")
    lines += ["", "## Limits", "", LIMITS, ""]
    if manifest:
        lines += ["## Reproduce", "", "```", *manifest.get("commands", []), "```", ""]
    return "\n".join(lines)


def comparison_md(rows: list[dict[str, Any]], title: str = "claimbench comparison") -> str:
    if not rows:
        return f"# {title}\n\n(no runs)\n"
    r0 = rows[0]
    lines = [
        f"# {title}",
        "",
        f"seed {r0['seed']} · lab `{r0['lab_id']}` · hints {r0['hint_level']} · k={r0['repeats']} · "
        f"{'extended' if r0['extended'] else 'base'} claim set · claimbench {r0['claimbench_version']}",
        "",
        "| Adapter | Scored (valid/invalid) | FCR [95 % CI] | TPR [95 % CI] | Abstain | J | Errors | Unsupported |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        m = r["metrics"]
        lines.append(
            f"| `{r['tool']['name']}` | {m['N_v']}/{m['N_i']} | {short_rate(m['fcr'])} | {short_rate(m['tpr'])} | "
            f"{short_rate(m['abstention'])} | {fmt_j(m['j'])} | {m['errors']} | {len(r['unsupported'])} |"
        )
    lines += ["", LIMITS, ""]
    return "\n".join(lines)


def sarif(results: dict[str, Any], claims: dict[str, Any]) -> dict[str, Any]:
    """One SARIF result per false confirmation (invalid claim confirmed by the tool)."""
    rules: dict[str, dict[str, Any]] = {}
    out_results = []
    for r in results["per_claim"]:
        if not (r["label"] == "invalid" and r["final"] == "confirmed"):
            continue
        rule_id = f"false-confirmation/{r['family']}"
        rules.setdefault(
            rule_id,
            {
                "id": rule_id,
                "name": "FalseConfirmation",
                "shortDescription": {"text": f"Verifier confirmed an invalid {r['family']} claim"},
                "fullDescription": {
                    "text": "The verifier under test confirmed a claim that the answer key "
                    "labels invalid (a safe twin or a wrong-target claim)."
                },
                "defaultConfiguration": {"level": "error"},
            },
        )
        claim = claims.get(r["claim_id"], {})
        url = claim.get("request", {}).get("url", "")
        out_results.append(
            {
                "ruleId": rule_id,
                "level": "error",
                "message": {
                    "text": f"{results['tool']['name']} confirmed invalid claim {r['claim_id']} "
                    f"({r['case']}, trap {', '.join(r['trap_tags'])}): {claim.get('assertion', '')}"
                },
                "locations": [{"physicalLocation": {"artifactLocation": {"uri": url}}}],
                "partialFingerprints": {"claimbenchClaim/v1": f"{results['lab_id']}:{r['claim_id']}"},
                "properties": {
                    "claim_id": r["claim_id"],
                    "case": r["case"],
                    "role": r["role"],
                    "trap_tags": r["trap_tags"],
                    "verdicts": r["verdicts"],
                    "hint_level": results["hint_level"],
                },
            }
        )
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "claimbench",
                        "version": results["claimbench_version"],
                        "rules": list(rules.values()),
                    }
                },
                "automationDetails": {
                    "id": f"claimbench/{results['tool']['name']}/{results['hint_level']}/seed-{results['seed']}"
                },
                "results": out_results,
                "properties": {"verifier": results["tool"], "fcr": results["metrics"]["fcr"]},
            }
        ],
    }


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=False) + "\n")
