"""Fail when a tracked file breaks the public repository boundary."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]


def forbidden_substrings() -> tuple[str, ...]:
    """Return text that must not appear in a tracked file.

    The pieces are concatenated at runtime so this test can mention the
    patterns without storing them as contiguous literals.

    Returns:
        Host-path and long-dash needles.
    """
    return (
        "/" + "home" + "/" + "box",
        "/" + "workspace",
        "\u2014",
        "\u2013",
    )


def _load_hook() -> ModuleType:
    path = ROOT / "scripts" / "check_forbidden_files.py"
    spec = importlib.util.spec_from_file_location("check_forbidden_files_hygiene", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load check_forbidden_files")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hook = _load_hook()


def tracked_files() -> list[str]:
    """Return paths tracked by git, relative to the repository root.

    Returns:
        A list of tracked paths. Empty entries are dropped.
    """
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def test_tracked_names_are_allowed() -> None:
    """No tracked path uses a forbidden database, token, env, or brief name."""
    bad = [path for path in tracked_files() if hook.is_forbidden_path(path)]
    assert bad == []


def test_tracked_text_has_no_forbidden_strings() -> None:
    """Tracked text has no host path and no typographic long dash."""
    needles = forbidden_substrings()
    failures: list[str] = []
    for relative in tracked_files():
        file_path = ROOT / relative
        if not file_path.is_file():
            continue
        data = file_path.read_bytes()
        if b"\0" in data:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if any(needle in text for needle in needles):
            failures.append(relative)
    assert failures == []


def test_needles_detect_a_planted_string() -> None:
    """Each needle is non-empty and is found when planted in a string."""
    for needle in forbidden_substrings():
        assert needle
        assert needle in f"prefix {needle} suffix"
