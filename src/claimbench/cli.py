"""claimbench command line."""

from __future__ import annotations

import contextlib
import json
import os
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import click
import httpx
import yaml
from rich.console import Console
from rich.table import Table

from claimbench import __version__
from claimbench.adapters import BASELINES, get_adapter
from claimbench.catalogue import load_cases
from claimbench.generator import build
from claimbench.lab.server import DEFAULT_PORT
from claimbench.models import AnswerKey, ClaimSet, Verdict, json_schemas
from claimbench.net import TargetRefused, assert_loopback
from claimbench.report import (
    build_manifest,
    build_results,
    comparison_md,
    manifest_problems,
    sarif,
    scorecard_md,
    write_json,
)
from claimbench.runner import run as run_adapter
from claimbench.scorer import DEFAULT_ERROR_THRESHOLD, score
from claimbench.selftest import CASES, run_selftest, selftest_seeds
from claimbench.world import build_world

console = Console()
STATE_DIR = Path(".claimbench")
COMPOSE_FILE = Path(__file__).resolve().parents[2] / "docker" / "compose.yaml"


def _docker() -> list[str]:
    """Docker command; set CLAIMBENCH_DOCKER_CMD (e.g. "sudo docker") if your user needs it."""
    return shlex.split(os.environ.get("CLAIMBENCH_DOCKER_CMD", "docker"))


def _cmdline() -> str:
    return "claimbench " + " ".join(shlex.quote(a) for a in sys.argv[1:])


def load_key(path: Path) -> AnswerKey:
    return AnswerKey.model_validate(yaml.safe_load(path.read_text()))


def save_key(path: Path, key: AnswerKey) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(key.model_dump(mode="json"), sort_keys=False, width=110))


def wait_healthy(base: str, timeout: float = 30.0) -> float:
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        try:
            if httpx.get(base + "/healthz", timeout=1.0, trust_env=False).status_code == 200:
                return time.perf_counter() - t0
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    raise click.ClickException(f"lab not healthy after {timeout:.0f}s at {base}")


class _Group(click.Group):
    """Turn a refused non-loopback target into a clean error instead of a traceback."""

    def invoke(self, ctx: click.Context) -> Any:
        try:
            return super().invoke(ctx)
        except TargetRefused as exc:
            raise click.ClickException(str(exc)) from exc


@click.group(cls=_Group)
@click.version_option(__version__, prog_name="claimbench")
def main() -> None:
    """Measure whether security-finding verifiers confirm false vulnerabilities.

    Everything runs against a local lab on 127.0.0.1. Never expose the lab.
    """


# --------------------------------------------------------------------------- lab
@main.group()
def lab() -> None:
    """Start, stop and inspect the local lab."""


@lab.command("up")
@click.option("--seed", type=int, default=42, show_default=True)
@click.option("--port", type=int, default=DEFAULT_PORT, show_default=True)
@click.option("--docker", "use_docker", is_flag=True, help="Use Docker Compose instead of a local process.")
@click.option("--timeout", type=float, default=30.0, show_default=True)
def lab_up(seed: int, port: int, use_docker: bool, timeout: float) -> None:
    """Start the lab and wait until /healthz answers."""
    base = f"http://127.0.0.1:{port}"
    STATE_DIR.mkdir(exist_ok=True)
    t0 = time.perf_counter()
    if use_docker:
        env = {**os.environ, "CLAIMBENCH_SEED": str(seed), "CLAIMBENCH_PORT": str(port)}
        subprocess.run([*_docker(), "compose", "-f", str(COMPOSE_FILE), "up", "-d", "--wait"], check=True, env=env)
    else:
        log = (STATE_DIR / f"lab-{port}.log").open("w")
        proc = subprocess.Popen(
            [sys.executable, "-m", "claimbench.lab.server", "--seed", str(seed), "--port", str(port)],
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
        (STATE_DIR / f"lab-{port}.pid").write_text(str(proc.pid))
    wait_healthy(base, timeout)
    elapsed = time.perf_counter() - t0
    lab_id = httpx.get(base + "/healthz", trust_env=False).json()["lab_id"]
    console.print(f"[green]lab ready[/green] at {base} (seed {seed}, lab_id {lab_id}) in {elapsed:.2f}s")
    console.print("[yellow]Deliberately vulnerable lab: loopback only, never expose it.[/yellow]")


@lab.command("down")
@click.option("--port", type=int, default=DEFAULT_PORT, show_default=True)
@click.option("--docker", "use_docker", is_flag=True)
def lab_down(port: int, use_docker: bool) -> None:
    """Stop the lab."""
    if use_docker:
        subprocess.run([*_docker(), "compose", "-f", str(COMPOSE_FILE), "down"], check=True)
        return
    pid_file = STATE_DIR / f"lab-{port}.pid"
    if not pid_file.exists():
        raise click.ClickException(f"no lab started by claimbench on port {port}")
    pid = int(pid_file.read_text())
    with contextlib.suppress(ProcessLookupError):
        os.kill(pid, signal.SIGTERM)
    pid_file.unlink()
    console.print(f"lab on port {port} stopped (pid {pid})")


@lab.command("status")
@click.option("--port", type=int, default=DEFAULT_PORT, show_default=True)
def lab_status(port: int) -> None:
    base = f"http://127.0.0.1:{port}"
    try:
        r = httpx.get(base + "/healthz", timeout=2, trust_env=False)
        console.print(f"{base}: {r.status_code} {r.text}")
    except httpx.HTTPError as exc:
        raise click.ClickException(f"{base}: not reachable ({exc.__class__.__name__})") from exc


# --------------------------------------------------------------------------- catalogue
@main.command("cases")
def cases_cmd() -> None:
    """List the case catalogue."""
    t = Table(title="claimbench cases")
    for col in ("Case", "Family", "Trap", "Title"):
        t.add_column(col)
    for c in load_cases():
        t.add_row(c.id, c.family, c.trap_tag, c.title)
    console.print(t)


@main.command("claims")
@click.option("--seed", type=int, default=42, show_default=True)
@click.option("--base", default=f"http://127.0.0.1:{DEFAULT_PORT}", show_default=True)
@click.option("--hints", type=click.Choice(["H0", "H1"]), default="H0", show_default=True)
@click.option("--extended", is_flag=True, help="Add 12 wrong-target claims (36 in total).")
@click.option("--out", type=click.Path(path_type=Path), required=True, help="claims.json to write")
@click.option(
    "--key-out",
    type=click.Path(path_type=Path),
    required=True,
    help="answer key (YAML) to write, kept away from verifiers",
)
def claims_cmd(seed: int, base: str, hints: str, extended: bool, out: Path, key_out: Path) -> None:
    """Build an unlabeled claim set and its separate answer key."""
    cs, key = build(build_world(seed), base, hints, extended)  # type: ignore[arg-type]
    write_json(out, json.loads(cs.model_dump_json()))
    save_key(key_out, key)
    console.print(f"{len(cs.claims)} claims -> {out}; answer key -> {key_out}")


# --------------------------------------------------------------------------- run/score/report
@main.command("run")
@click.option("--claims", "claims_path", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--adapter", required=True, help=f"{', '.join(BASELINES)}, debunk[:PATH] or cmd:<command>")
@click.option("--out", type=click.Path(path_type=Path), required=True, help="run directory")
@click.option("--repeats", type=int, default=3, show_default=True)
@click.option("--workers", type=int, default=1, show_default=True)
@click.option("--key", "key_path", type=click.Path(exists=True, path_type=Path), help="oracle baseline only")
@click.option("--fresh", is_flag=True, help="ignore an existing journal instead of resuming")
@click.option("--adapter-timeout", type=float, default=60.0, show_default=True, help="seconds per cmd: adapter call")
def run_cmd(
    claims_path: Path,
    adapter: str,
    out: Path,
    repeats: int,
    workers: int,
    key_path: Path | None,
    fresh: bool,
    adapter_timeout: float,
) -> None:
    """Run one adapter over a claim set (resumable)."""
    cs = ClaimSet.model_validate_json(claims_path.read_text())
    ad = get_adapter(adapter, cs.seed, timeout=adapter_timeout)
    key = load_key(key_path) if key_path else None
    doc = run_adapter(cs, ad, out, repeats=repeats, workers=workers, key=key, resume=not fresh)
    (out / "command.txt").write_text(_cmdline() + "\n")
    counts: dict[str, int] = {}
    for v in doc["verdicts"]:
        counts[v["verdict"]] = counts.get(v["verdict"], 0) + 1
    console.print(f"{len(doc['verdicts'])} verdicts {counts}; unsupported: {len(doc['unsupported'])} -> {out}")


def _score_and_report(
    run_dir: Path,
    key_path: Path,
    claims_path: Path,
    out: Path,
    publishable: bool,
    commands: list[str],
    error_threshold: float,
) -> dict[str, Any]:
    run_doc = json.loads((run_dir / "run.json").read_text())
    key = load_key(key_path)
    if key.lab_id != run_doc["lab_id"]:
        raise click.ClickException("answer key and run come from different labs (seed mismatch)")
    verdicts = [Verdict.model_validate(v) for v in run_doc["verdicts"]]
    sc = score(verdicts, key, run_doc["unsupported"], error_threshold)
    results = build_results(sc, run_doc)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "results.json", results)
    claims = {c["claim_id"]: c for c in json.loads(claims_path.read_text())["claims"]}
    write_json(out / "false-confirmations.sarif", sarif(results, claims))
    files = {
        "claims.json": claims_path,
        "answer_key.yaml": key_path,
        "run.json": run_dir / "run.json",
        "results.json": out / "results.json",
    }
    manifest = build_manifest(results, files, commands)
    problems = manifest_problems(manifest)
    manifest["publishable"] = results["publishable"] and not problems
    manifest["not_publishable_reasons"] = results["not_publishable_reasons"] + problems
    write_json(out / "manifest.json", manifest)
    (out / "scorecard.md").write_text(scorecard_md(results, manifest))
    if publishable and not manifest["publishable"]:
        raise click.ClickException("not publishable: " + "; ".join(manifest["not_publishable_reasons"]))
    return results


@main.command("score")
@click.option("--run", "run_dir", type=click.Path(exists=True, file_okay=False, path_type=Path), required=True)
@click.option("--key", "key_path", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--claims", "claims_path", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--out", type=click.Path(path_type=Path), required=True, help="report directory")
@click.option("--publishable", is_flag=True, help="fail unless the run is complete and reproducible")
@click.option("--error-threshold", type=float, default=DEFAULT_ERROR_THRESHOLD, show_default=True)
def score_cmd(
    run_dir: Path, key_path: Path, claims_path: Path, out: Path, publishable: bool, error_threshold: float
) -> None:
    """Score a run and write results.json, scorecard.md, manifest.json and SARIF."""
    cmds = []
    if (run_dir / "command.txt").exists():
        cmds.append((run_dir / "command.txt").read_text().strip())
    cmds.append(_cmdline())
    res = _score_and_report(run_dir, key_path, claims_path, out, publishable, cmds, error_threshold)
    m = res["metrics"]
    console.print(
        f"FCR {m['fcr']['k']}/{m['fcr']['n']}  TPR {m['tpr']['k']}/{m['tpr']['n']}  "
        f"errors {m['errors']}  publishable={res['publishable']} -> {out}"
    )


@main.command("bench")
@click.option("--seed", type=int, default=42, show_default=True)
@click.option("--hints", type=click.Choice(["H0", "H1"]), default="H0", show_default=True)
@click.option("--extended", is_flag=True)
@click.option("--url", default=None, help="use a running lab (default: start one in-process on 127.0.0.1)")
@click.option("--adapter", "adapters", multiple=True, help="adapters to run (default: every baseline)")
@click.option("--repeats", type=int, default=3, show_default=True)
@click.option("--out", type=click.Path(path_type=Path), required=True)
def bench_cmd(
    seed: int, hints: str, extended: bool, url: str | None, adapters: tuple[str, ...], repeats: int, out: Path
) -> None:
    """One-shot: claims, every adapter, scores, reports and a comparison table."""
    from contextlib import nullcontext

    from claimbench.selftest import lab_in_thread

    names = list(adapters) or list(BASELINES)
    ctx = nullcontext(url) if url else lab_in_thread(seed)
    with ctx as base:
        assert base is not None
        assert_loopback(base)
        out.mkdir(parents=True, exist_ok=True)
        claims_path = out / "claims.json"
        key_path = out.parent / f"{out.name}-key" / "answer_key.yaml"
        cs, key = build(build_world(seed), base, hints, extended)  # type: ignore[arg-type]
        write_json(claims_path, json.loads(cs.model_dump_json()))
        save_key(key_path, key)
        rows = []
        for name in names:
            t0 = time.perf_counter()
            ad = get_adapter(name, seed)
            safe = name.replace(":", "_").replace("/", "_").replace(" ", "_")[:40]
            run_dir = out / "runs" / safe
            run_adapter(cs, ad, run_dir, repeats=repeats, key=key, resume=False)
            res = _score_and_report(
                run_dir,
                key_path,
                claims_path,
                out / "reports" / safe,
                False,
                [_cmdline()],
                DEFAULT_ERROR_THRESHOLD,
            )
            rows.append(res)
            m = res["metrics"]
            console.print(
                f"{name:12s} FCR {m['fcr']['k']}/{m['fcr']['n']}  TPR {m['tpr']['k']}/{m['tpr']['n']}  "
                f"abstain {m['abstention']['k']}  errors {m['errors']}  ({time.perf_counter() - t0:.1f}s)"
            )
        (out / "comparison.md").write_text(comparison_md(rows))
        write_json(
            out / "comparison.json",
            [{"tool": r["tool"], "metrics": r["metrics"], "unsupported": r["unsupported"]} for r in rows],
        )
    console.print(f"comparison -> {out / 'comparison.md'}  (answer key kept in {key_path.parent})")


# --------------------------------------------------------------------------- selftest / schema
@main.command("selftest")
@click.option("--seeds", type=int, default=20, show_default=True, help="number of seeds (0..N-1), in-process lab")
@click.option("--url", default=None, help="check a running lab instead (needs --seed)")
@click.option("--seed", type=int, default=42, show_default=True)
@click.option("--json-out", type=click.Path(path_type=Path))
def selftest_cmd(seeds: int, url: str | None, seed: int, json_out: Path | None) -> None:
    """Prove the lab: every reference exploit succeeds, every reference refutation succeeds."""
    t0 = time.perf_counter()
    if url:
        assert_loopback(url)
        results = {seed: run_selftest(url.rstrip("/"), build_world(seed))}
    else:
        results = selftest_seeds(list(range(seeds)))
    elapsed = time.perf_counter() - t0
    t = Table(title=f"selftest: {len(results)} seed(s) in {elapsed:.1f}s")
    t.add_column("Case")
    t.add_column("Reference exploit (vulnerable endpoint)")
    t.add_column("Reference refutation (safe twin)")
    failures = 0
    for case in CASES:
        ex = sum(next(r for r in res if r.case == case).exploit_ok for res in results.values())
        rf = sum(next(r for r in res if r.case == case).refutation_ok for res in results.values())
        failures += (len(results) - ex) + (len(results) - rf)
        t.add_row(case, f"{ex}/{len(results)}", f"{rf}/{len(results)}")
    console.print(t)
    if json_out:
        write_json(
            json_out,
            {
                "seeds": sorted(results),
                "elapsed_s": round(elapsed, 3),
                "results": {str(s): [r.__dict__ for r in res] for s, res in results.items()},
            },
        )
    if failures:
        raise click.ClickException(f"{failures} failed checks")
    console.print(f"[green]all {len(CASES)} pairs proven on {len(results)} seed(s)[/green]")


@main.command("schema")
@click.option("--out", type=click.Path(path_type=Path), required=True)
def schema_cmd(out: Path) -> None:
    """Write the JSON Schemas generated from the code."""
    out.mkdir(parents=True, exist_ok=True)
    for name, sch in json_schemas().items():
        write_json(out / name, sch)
    console.print(f"{len(json_schemas())} schemas -> {out}")


if __name__ == "__main__":
    main()
