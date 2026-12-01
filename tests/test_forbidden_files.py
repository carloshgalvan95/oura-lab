"""The forbidden-file hook rejects secret and operational names."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]


def _load_hook() -> ModuleType:
    path = ROOT / "scripts" / "check_forbidden_files.py"
    spec = importlib.util.spec_from_file_location("check_forbidden_files", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load check_forbidden_files")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hook = _load_hook()


def test_forbidden_names_match_policy() -> None:
    """Secret and export names are rejected. The example env file is allowed."""
    assert hook.is_forbidden_path("sleep.duckdb")
    assert hook.is_forbidden_path("sleep.duckdb.wal")
    assert hook.is_forbidden_path("local.sqlite")
    assert hook.is_forbidden_path("cache.db")
    assert hook.is_forbidden_path("private.pem")
    assert hook.is_forbidden_path("private.key")
    assert hook.is_forbidden_path("tokens.json")
    assert hook.is_forbidden_path("tokens_prod.json")
    assert hook.is_forbidden_path("brief_today.json")
    assert hook.is_forbidden_path("agenda_today.json")
    assert hook.is_forbidden_path(".env")
    assert hook.is_forbidden_path(".env.local")
    assert hook.is_forbidden_path("nested/.env") is True
    assert hook.is_forbidden_path(".env.example") is False
    assert hook.is_forbidden_path("README.md") is False
    assert hook.is_forbidden_path("tests/fixtures/daily_metric.csv") is False


def test_cli_rejects_a_token_file() -> None:
    """The hook entry point fails when a forbidden name is passed to it."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_forbidden_files.py"), "tokens.json"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "forbidden file type" in result.stderr


def test_cli_allows_the_example_env_file() -> None:
    """The hook entry point accepts the placeholder env file."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_forbidden_files.py"), ".env.example"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
