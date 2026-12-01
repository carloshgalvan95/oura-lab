"""The pull request guard fails on a bad title, branch, body, or commit."""

from __future__ import annotations

import importlib.util
import os
import subprocess
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]

VALID_BODY = """
## Done

- [x] skeleton

## Summary

Short summary.

## Changes

- Added the guard.

## Verification (evidence)

`make check`

## Risks

Low.

## Rollback

Revert the commit.
"""


def _load() -> ModuleType:
    path = ROOT / "scripts" / "pr_guard.py"
    spec = importlib.util.spec_from_file_location("pr_guard", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load pr_guard")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pr_guard = _load()


def test_title_accepts_conventional_commits() -> None:
    """A type, an optional scope, and a subject are accepted."""
    assert pr_guard.validate_title("feat: add ingestion") is None
    assert pr_guard.validate_title("fix(sync): handle an empty page") is None
    assert pr_guard.validate_title("chore!: rebuild the lockfile") is None


def test_title_rejects_non_conventional_commits() -> None:
    """Missing type, wrong case, and an empty subject are rejected."""
    assert pr_guard.validate_title("add ingestion") is not None
    assert pr_guard.validate_title("Feat: add ingestion") is not None
    assert pr_guard.validate_title("feat:") is not None
    assert pr_guard.validate_title("feat: ") is not None


def test_branch_accepts_allowed_prefixes() -> None:
    """Human prefixes and Dependabot branches are accepted."""
    assert pr_guard.validate_branch("chore/repo-scaffold") is None
    assert pr_guard.validate_branch("feat/ingestion") is None
    assert pr_guard.validate_branch("dependabot/uv/ruff-1.2.3") is None


def test_branch_rejects_unknown_prefixes() -> None:
    """Main and a tool-default prefix are rejected."""
    assert pr_guard.validate_branch("main") is not None
    assert pr_guard.validate_branch("feature/ingestion") is not None
    assert pr_guard.validate_branch("feat/") is not None


def test_body_requires_template_sections() -> None:
    """The template headings must all be present."""
    assert pr_guard.missing_sections(VALID_BODY) == []
    trimmed = VALID_BODY.replace("## Rollback", "## Later")
    assert pr_guard.missing_sections(trimmed) == ["Rollback"]


def test_commit_message_flags_trailer_and_tool_mention() -> None:
    """A trailer or a tool mention in a commit message is a violation."""
    assert pr_guard.message_violations("chore: tidy the makefile") == []
    trailer = "chore: tidy\n\n" + pr_guard.coauthor_marker() + ": someone <a@b.c>\n"
    assert "co-author trailer" in pr_guard.message_violations(trailer)
    tool_line = "chore: tidy " + pr_guard.tool_needles()[0]
    assert pr_guard.message_violations(tool_line) == ["tool mention"]


def _git(repo: Path, env: dict[str, str], *args: str) -> None:
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *args],
        cwd=repo,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


def test_main_accepts_a_clean_range_and_rejects_a_trailer(tmp_path: Path) -> None:
    """git log wiring passes a clean commit and fails a commit with a trailer."""
    repo = tmp_path / "repo"
    repo.mkdir()
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "Test User",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test User",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
    )
    _git(repo, env, "init", "-b", "test/guard")
    readme = repo / "readme.txt"
    readme.write_text("one\n", encoding="utf-8")
    _git(repo, env, "add", "readme.txt")
    _git(repo, env, "commit", "-m", "test: add the readme")
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    readme.write_text("two\n", encoding="utf-8")
    _git(repo, env, "add", "readme.txt")
    _git(repo, env, "commit", "-m", "test: update the readme")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

    passed = subprocess.run(
        [
            "python3",
            str(ROOT / "scripts" / "pr_guard.py"),
            "--title",
            "test: update the readme",
            "--branch",
            "test/guard",
            "--body",
            VALID_BODY,
            "--base",
            base,
            "--head",
            head,
        ],
        cwd=repo,
        check=False,
        capture_output=True,
        text=True,
    )
    assert passed.returncode == 0, passed.stderr

    readme.write_text("three\n", encoding="utf-8")
    _git(repo, env, "add", "readme.txt")
    bad_message = "test: update again\n\n" + pr_guard.coauthor_marker() + ": someone\n"
    _git(repo, env, "commit", "-m", bad_message)
    bad_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    failed = subprocess.run(
        [
            "python3",
            str(ROOT / "scripts" / "pr_guard.py"),
            "--title",
            "test: update again",
            "--branch",
            "test/guard",
            "--body",
            VALID_BODY,
            "--base",
            base,
            "--head",
            bad_head,
        ],
        cwd=repo,
        check=False,
        capture_output=True,
        text=True,
    )
    assert failed.returncode == 1
    assert "co-author trailer" in failed.stderr
