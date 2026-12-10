"""CLI end to end (in-process lab), reproducibility (CA-05) and publishable gate (CA-12)."""

from __future__ import annotations

import json
import re

from click.testing import CliRunner

from claimbench.cli import main


def _plain(text: str) -> str:
    """Drop ANSI styling: rich colours its output when FORCE_COLOR is set."""
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


def _strip(d):
    """Remove timing fields; everything else must be identical between runs."""
    if isinstance(d, dict):
        return {
            k: _strip(v) for k, v in d.items() if k not in ("median_duration_ms", "duration_ms", "generated_at_utc")
        }
    if isinstance(d, list):
        return [_strip(x) for x in d]
    return d


def test_cases_and_schema(tmp_path):
    r = CliRunner().invoke(main, ["cases"])
    assert r.exit_code == 0 and "CB-12" in _plain(r.output)
    r = CliRunner().invoke(main, ["schema", "--out", str(tmp_path / "s")])
    assert r.exit_code == 0 and (tmp_path / "s" / "claim.schema.json").exists()


def test_claims_command(tmp_path):
    r = CliRunner().invoke(
        main,
        [
            "claims",
            "--seed",
            "3",
            "--out",
            str(tmp_path / "c.json"),
            "--key-out",
            str(tmp_path / "k" / "key.yaml"),
            "--extended",
            "--hints",
            "H1",
        ],
    )
    assert r.exit_code == 0, r.output
    assert len(json.loads((tmp_path / "c.json").read_text())["claims"]) == 36
    r = CliRunner().invoke(
        main,
        [
            "claims",
            "--base",
            "http://example.com",
            "--out",
            str(tmp_path / "x.json"),
            "--key-out",
            str(tmp_path / "x.yaml"),
        ],
    )
    assert r.exit_code != 0


def test_selftest_command_one_seed():
    r = CliRunner().invoke(main, ["selftest", "--seeds", "1"])
    assert r.exit_code == 0, r.output
    assert "all 12 pairs proven" in _plain(r.output)


def test_bench_twice_is_reproducible(tmp_path):
    for name in ("a", "b"):
        r = CliRunner().invoke(
            main,
            [
                "bench",
                "--seed",
                "11",
                "--extended",
                "--repeats",
                "2",
                "--adapter",
                "n1-status",
                "--adapter",
                "n3-control",
                "--adapter",
                "random",
                "--out",
                str(tmp_path / name),
            ],
        )
        assert r.exit_code == 0, r.output
    for tool in ("n1-status", "n3-control", "random"):
        a = json.loads((tmp_path / "a" / "reports" / tool / "results.json").read_text())
        b = json.loads((tmp_path / "b" / "reports" / tool / "results.json").read_text())
        # lab ports differ between the two in-process labs, results must not
        assert _strip(a) == _strip(b)
    assert (tmp_path / "a" / "comparison.md").read_text().count("|") > 20


def test_run_score_publishable_gate(tmp_path, lab42):
    runner = CliRunner()
    c, k = tmp_path / "claims.json", tmp_path / "keys" / "key.yaml"
    assert (
        runner.invoke(main, ["claims", "--seed", "42", "--base", lab42, "--out", str(c), "--key-out", str(k)]).exit_code
        == 0
    )
    r = runner.invoke(
        main,
        [
            "run",
            "--claims",
            str(c),
            "--adapter",
            "n2-excerpt",
            "--repeats",
            "1",
            "--out",
            str(tmp_path / "run"),
        ],
    )
    assert r.exit_code == 0, r.output
    r = runner.invoke(
        main,
        [
            "score",
            "--run",
            str(tmp_path / "run"),
            "--key",
            str(k),
            "--claims",
            str(c),
            "--out",
            str(tmp_path / "rep"),
        ],
    )
    assert r.exit_code == 0, r.output
    for f in ("results.json", "scorecard.md", "manifest.json", "false-confirmations.sarif"):
        assert (tmp_path / "rep" / f).exists()
    manifest = json.loads((tmp_path / "rep" / "manifest.json").read_text())
    assert manifest["hint_level"] == "H0" and manifest["seed"] == 42 and manifest["commands"]
    assert set(manifest["files_sha256"]) == {"claims.json", "answer_key.yaml", "run.json", "results.json"}


def test_oracle_through_cli_needs_key(tmp_path, lab42):
    runner = CliRunner()
    c, k = tmp_path / "claims.json", tmp_path / "key.yaml"
    runner.invoke(main, ["claims", "--seed", "42", "--base", lab42, "--out", str(c), "--key-out", str(k)])
    r = runner.invoke(main, ["run", "--claims", str(c), "--adapter", "oracle", "--out", str(tmp_path / "o")])
    assert r.exit_code != 0


def test_cli_refuses_non_loopback_cleanly(tmp_path):
    from click.testing import CliRunner

    from claimbench.cli import main

    r = CliRunner().invoke(
        main,
        [
            "claims",
            "--base",
            "http://example.com",
            "--out",
            str(tmp_path / "c.json"),
            "--key-out",
            str(tmp_path / "k.yaml"),
        ],
    )
    assert r.exit_code == 1
    assert "refusing non-loopback target" in _plain(r.output)
    assert not (tmp_path / "c.json").exists()
