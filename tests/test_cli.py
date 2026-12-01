"""The sync command selects a mode and reports a held lock."""

from __future__ import annotations

import json
import runpy
import subprocess
import sys
import warnings
from pathlib import Path

import pytest
from tests.support import CLIENT_ID, CLIENT_SECRET

from oura_lab.auth import AuthError
from oura_lab.cli import main
from oura_lab.lock import LockError


def _env(monkeypatch: pytest.MonkeyPatch, data_dir: Path) -> None:
    monkeypatch.setenv("OURA_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("OURA_CLIENT_SECRET", CLIENT_SECRET)
    monkeypatch.setenv("OURA_DATA_DIR", str(data_dir))


def test_sync_commands_select_the_mode(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """``sync`` is incremental and ``sync --backfill`` is a backfill."""
    _env(monkeypatch, tmp_path)
    seen: list[str] = []

    def fake_run(settings: object, *, mode: str, **kwargs: object) -> None:
        seen.append(mode)

    monkeypatch.setattr("oura_lab.cli.run_sync", fake_run)
    assert main(["sync"]) == 0
    assert main(["sync", "--backfill"]) == 0
    assert seen == ["incremental", "backfill"]


def test_missing_configuration_exits_without_the_secret(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A missing client id exits 2 and does not print the secret."""
    monkeypatch.delenv("OURA_CLIENT_ID", raising=False)
    monkeypatch.setenv("OURA_CLIENT_SECRET", CLIENT_SECRET)
    monkeypatch.setenv("OURA_DATA_DIR", "relative-data")
    code = main(["sync"])
    assert code == 2
    captured = capsys.readouterr()
    assert "OURA_CLIENT_ID is required" in captured.err
    assert CLIENT_SECRET not in captured.err


def test_held_lock_exits_with_a_message(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A LockError from the run becomes exit code 1."""
    _env(monkeypatch, tmp_path)

    def fake_run(settings: object, *, mode: str, **kwargs: object) -> None:
        raise LockError("another sync is already running")

    monkeypatch.setattr("oura_lab.cli.run_sync", fake_run)
    assert main(["sync"]) == 1
    captured = capsys.readouterr()
    assert "another sync is already running" in captured.err
    assert CLIENT_SECRET not in captured.err


def test_sync_error_exits_3(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An authentication failure exits 3 without printing the secret."""
    _env(monkeypatch, tmp_path)

    def fake_run(settings: object, *, mode: str, **kwargs: object) -> None:
        raise AuthError("token file is missing")

    monkeypatch.setattr("oura_lab.cli.run_sync", fake_run)
    assert main(["sync"]) == 3
    captured = capsys.readouterr()
    assert "token file is missing" in captured.err
    assert CLIENT_SECRET not in captured.err


def test_module_help_lists_sync() -> None:
    """``python -m oura_lab`` prints the sync command."""
    result = subprocess.run(
        [sys.executable, "-m", "oura_lab", "--help"],
        check=False,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0
    assert "sync" in result.stdout
    assert "validate" in result.stdout
    assert "lint-canvas" in result.stdout
    assert "brief" in result.stdout
    assert "canvas" in result.stdout
    assert "coverage" in result.stdout
    assert "context" in result.stdout


def test_validate_command_accepts_the_synthetic_fixture(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A valid synthetic brief exits 0 and prints ok."""
    fixture = Path(__file__).parent / "fixtures" / "synthetic_valid_brief.json"
    assert main(["validate", str(fixture)]) == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == "ok"
    assert captured.err == ""


def test_validate_command_reports_a_rule_failure(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A brief that uses causal language exits 1 with the rule message."""
    path = tmp_path / "broken.json"
    document = json.loads(
        (Path(__file__).parent / "fixtures" / "synthetic_valid_brief.json").read_text(
            encoding="utf-8"
        )
    )
    document["verdict"]["line"] = "This causes a flat line."
    path.write_text(json.dumps(document), encoding="utf-8")
    assert main(["validate", str(path)]) == 1
    captured = capsys.readouterr()
    assert "causal language 'causes' is not allowed" in captured.err
    assert captured.out == ""


def test_validate_command_rejects_unreadable_input(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Missing and invalid JSON exit 2."""
    assert main(["validate", str(tmp_path / "missing.json")]) == 2
    captured = capsys.readouterr()
    assert "cannot read the brief file" in captured.err
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    assert main(["validate", str(broken)]) == 2
    assert "not valid JSON" in capsys.readouterr().err


def test_lint_canvas_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Canvas lint exits 0 for one DATA line and 1 when Table is imported."""
    good = tmp_path / "view.tsx"
    good.write_text(
        'const DATA = {"slot":"am"} as unknown as Brief;\n',
        encoding="utf-8",
    )
    assert main(["lint-canvas", str(good)]) == 0
    assert capsys.readouterr().out.strip() == "ok"
    bad = tmp_path / "table.tsx"
    bad.write_text(
        'import { Table } from "./ui";\nconst DATA = {} as unknown as Brief;\n',
        encoding="utf-8",
    )
    assert main(["lint-canvas", str(bad)]) == 1
    assert "canvas imports Table" in capsys.readouterr().err
    assert main(["lint-canvas", str(tmp_path / "missing.tsx")]) == 2
    assert "cannot read the canvas file" in capsys.readouterr().err


def test_validate_command_reports_a_bad_rules_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A present but invalid rules file exits 2."""
    rules = tmp_path / "rules.json"
    rules.write_text("{", encoding="utf-8")
    monkeypatch.setenv("OURA_LAB_RULES_FILE", str(rules))
    fixture = Path(__file__).parent / "fixtures" / "synthetic_valid_brief.json"
    assert main(["validate", str(fixture)]) == 2
    assert "not valid JSON" in capsys.readouterr().err


def test_validate_help_includes_an_example() -> None:
    """Subcommand help includes a copyable example."""
    result = subprocess.run(
        [sys.executable, "-m", "oura_lab", "validate", "--help"],
        check=False,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0
    assert "oura-lab validate <brief.json>" in result.stdout


def test_importing_the_module_does_not_run_sync() -> None:
    """Importing the module does not start a sync."""
    import oura_lab.__main__ as entry

    assert entry.main is main


def test_main_module_runs_help(monkeypatch: pytest.MonkeyPatch) -> None:
    """Running the package as a module dispatches to the command parser."""
    monkeypatch.setattr(sys, "argv", ["oura_lab", "--help"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        with pytest.raises(SystemExit) as caught:
            runpy.run_module("oura_lab", run_name="__main__")
    assert caught.value.code == 0
