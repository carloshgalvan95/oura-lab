"""The sync command selects a mode and reports a held lock."""

from __future__ import annotations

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
