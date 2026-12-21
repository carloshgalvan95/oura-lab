"""Validate a pull request title, branch, body, and commit messages."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

ALLOWED_TYPES: tuple[str, ...] = (
    "feat",
    "fix",
    "docs",
    "chore",
    "ci",
    "test",
    "refactor",
    "perf",
    "build",
)

REQUIRED_SECTIONS: tuple[str, ...] = (
    "Done",
    "Summary",
    "Changes",
    "Verification",
    "Risks",
    "Rollback",
)

_TYPE_ALT = "|".join(ALLOWED_TYPES)
TITLE_RE = re.compile(rf"^(?:{_TYPE_ALT})(?:\([a-z0-9._/-]+\))?!?: \S(?:.*\S)?$")
BRANCH_RE = re.compile(rf"^(?:{_TYPE_ALT})/[a-z0-9._/-]+$")
DEPENDABOT_BRANCH_RE = re.compile(r"^dependabot/[A-Za-z0-9._/-]+$")
DEPENDABOT_AUTHOR = "dependabot[bot]"
HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$")


def coauthor_marker() -> str:
    """Return the trailer name this guard rejects.

    Returns:
        The trailer name, built so the source does not contain it in one piece.
    """
    return "co-authored" + "-by"


def tool_needles() -> tuple[str, ...]:
    """Return substrings that mark a tool mention in a commit message.

    Returns:
        Lowercase needles. They are split in source so the guard does not trip
        a plain-text search for those names.
    """
    return (
        "cur" + "sor",
        "cl" + "aude",
        "g" + "pt",
        "agent-" + "generated",
        "generated " + "by",
    )


def validate_title(title: str) -> str | None:
    """Check that a pull request title is a Conventional Commit.

    Args:
        title: The pull request title.

    Returns:
        An error message, or None when the title is valid.
    """
    if TITLE_RE.fullmatch(title.strip()):
        return None
    return "pull request title must be a Conventional Commit"


def validate_branch(branch: str) -> str | None:
    """Check that a branch uses an allowed prefix.

    Dependabot branches are accepted because this repository enables Dependabot
    and those branches do not use the human prefixes.

    Args:
        branch: The head branch name.

    Returns:
        An error message, or None when the branch is valid.
    """
    if BRANCH_RE.fullmatch(branch) or DEPENDABOT_BRANCH_RE.fullmatch(branch):
        return None
    return "branch name must start with an allowed prefix"


def _headings(body: str) -> list[str]:
    found: list[str] = []
    for line in body.splitlines():
        match = HEADING_RE.match(line)
        if match:
            found.append(match.group(1).strip().lower())
    return found


def _section_present(headings: list[str], section: str) -> bool:
    key = section.lower()
    for heading in headings:
        if heading == key or heading.startswith(f"{key} ") or heading.startswith(f"{key}("):
            return True
    return False


def missing_sections(body: str) -> list[str]:
    """Return required template sections that the body does not contain.

    Args:
        body: The pull request body in Markdown.

    Returns:
        Section names that are absent, in template order.
    """
    headings = _headings(body)
    return [section for section in REQUIRED_SECTIONS if not _section_present(headings, section)]


def message_violations(message: str) -> list[str]:
    """Return trailer and tool-mention problems in one commit message.

    Args:
        message: A commit message, subject and body together.

    Returns:
        Short labels for each problem. The commit text is not repeated.
    """
    lowered = message.lower()
    found: list[str] = []
    if coauthor_marker() in lowered:
        found.append("co-author trailer")
    for needle in tool_needles():
        if needle in lowered:
            found.append("tool mention")
            break
    return found


def commit_messages(base: str, head: str) -> list[str]:
    """Read commit messages reachable from head but not from base.

    Args:
        base: The base commit SHA.
        head: The head commit SHA.

    Returns:
        Commit messages, oldest last or newest last, as git log emits them.

    Raises:
        subprocess.CalledProcessError: When git log fails.
    """
    result = subprocess.run(
        ["git", "log", "--format=%B%x1e", f"{base}..{head}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return [chunk.strip("\n") for chunk in result.stdout.split("\x1e") if chunk.strip()]


def is_dependabot_pr(author: str, branch: str) -> bool:
    """Tell whether a pull request comes from Dependabot.

    Both the author login and the head branch must match, so a human cannot
    skip the template by naming a branch like Dependabot does.

    Args:
        author: The pull request author login.
        branch: The head branch name.

    Returns:
        True when the author is Dependabot and the branch is a Dependabot branch.
    """
    return author == DEPENDABOT_AUTHOR and DEPENDABOT_BRANCH_RE.fullmatch(branch) is not None


def collect_errors(
    title: str, branch: str, body: str, messages: list[str], author: str = ""
) -> list[str]:
    """Collect every pull request problem.

    Dependabot pull requests are exempt from the template section check only,
    because Dependabot writes its own body.

    Args:
        title: Pull request title.
        branch: Head branch name.
        body: Pull request body.
        messages: Commit messages in the pull request range.
        author: Pull request author login. Empty when unknown.

    Returns:
        Human-readable errors. An empty list means the pull request passed.
    """
    errors: list[str] = []
    title_error = validate_title(title)
    if title_error:
        errors.append(title_error)
    branch_error = validate_branch(branch)
    if branch_error:
        errors.append(branch_error)
    if not is_dependabot_pr(author, branch):
        for section in missing_sections(body):
            errors.append(f"pull request body is missing section: {section}")
    if not messages:
        errors.append("no commits in the pull request range")
    for index, message in enumerate(messages, start=1):
        for violation in message_violations(message):
            errors.append(f"commit {index} contains a {violation}")
    return errors


def _read_body(body: str, body_file: str) -> str:
    if body_file:
        return Path(body_file).read_text(encoding="utf-8")
    return body


def main(argv: Sequence[str] | None = None) -> int:
    """Validate the pull request described by arguments or environment variables.

    Args:
        argv: Command-line arguments, excluding the program name.

    Returns:
        Zero on success, 1 when the pull request fails, 2 when inputs are missing.
    """
    parser = argparse.ArgumentParser(description="Validate pull request metadata.")
    parser.add_argument("--title", default=os.environ.get("PR_TITLE", ""))
    parser.add_argument("--body", default=os.environ.get("PR_BODY", ""))
    parser.add_argument("--body-file", default="")
    parser.add_argument("--branch", default=os.environ.get("PR_HEAD_REF", ""))
    parser.add_argument("--author", default=os.environ.get("PR_AUTHOR", ""))
    parser.add_argument("--base", default=os.environ.get("BASE_SHA", ""))
    parser.add_argument("--head", default=os.environ.get("HEAD_SHA", ""))
    args = parser.parse_args(list(argv) if argv is not None else None)
    if not args.base or not args.head:
        print("BASE_SHA and HEAD_SHA are required", file=sys.stderr)
        return 2
    body = _read_body(args.body, args.body_file)
    try:
        messages = commit_messages(args.base, args.head)
    except subprocess.CalledProcessError as exc:
        print(exc.stderr or "git log failed", file=sys.stderr)
        return 2
    errors = collect_errors(args.title, args.branch, body, messages, args.author)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("pull request guard passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
