"""Fail when infrastructure code or a workflow holds a cloud identifier literal.

ADR 0013 keeps account ids, ARNs with an account, Cognito pool ids, and domains
out of the public repository. They live in private deployment configuration.

Scanned: ``infra/``, ``.github/workflows/``, and ``src/oura_lab/backend/aws/``.
Python files are checked in their string literals only, so an attribute access
such as ``aws_cdk.aws_s3`` is never read as a domain. Other files are read as
text. A service principal such as ``lambda.amazonaws.com`` has one label before
``amazonaws.com`` and is allowed. A few public registry hosts are allowed too.
The report names the file, the line, and the kind. It never prints the value.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN_ROOTS: tuple[str, ...] = ("infra", ".github/workflows", "src/oura_lab/backend/aws")
SKIP_DIRS = frozenset({"cdk.out", "__pycache__", "node_modules", ".venv"})
TEXT_SUFFIXES = frozenset({".py", ".yml", ".yaml", ".json", ".md", ".txt", ".toml", ".sh"})
TEXT_NAMES = frozenset({"Dockerfile", ".dockerignore"})

ALLOWED_HOSTS = frozenset({"public.ecr.aws", "ghcr.io", "github.com", "registry.npmjs.org"})
TLDS = (
    "com|net|org|io|dev|app|cloud|info|biz|me|co|xyz|ai|aws|invalid|example|test|localhost|"
    "us|uk|de|es|mx|eu|tech"
)

ACCOUNT_ID = re.compile(r"(?<![0-9A-Za-z])\d{12}(?![0-9A-Za-z])")
ARN_WITH_ACCOUNT = re.compile(r"arn:aws[\w-]*:[\w-]*:[\w-]*:\d{12}:")
POOL_ID = re.compile(r"(?<![\w-])[a-z]{2}(?:-[a-z]+)+-\d_[A-Za-z0-9]{9}(?![\w-])")
DOMAIN = re.compile(
    rf"(?<![\w@.-])(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+(?:{TLDS})(?![\w-]|\.\w)",
    re.IGNORECASE,
)
SERVICE_PRINCIPAL = re.compile(r"[a-z0-9-]+\.amazonaws\.com", re.IGNORECASE)


@dataclass(frozen=True)
class Violation:
    """One finding. The matched value is never kept."""

    path: str
    line: int
    kind: str


def scan_text(text: str) -> Iterator[tuple[int, str]]:
    """Yield ``(line, kind)`` for each identifier literal in a block of text."""
    for number, line in enumerate(text.splitlines(), start=1):
        yield from ((number, kind) for kind in _kinds(line))


def _kinds(line: str) -> list[str]:
    found: list[str] = []
    if ARN_WITH_ACCOUNT.search(line):
        found.append("arn with an account id")
    elif ACCOUNT_ID.search(line):
        found.append("account id")
    if POOL_ID.search(line):
        found.append("cognito pool id")
    for match in DOMAIN.finditer(line):
        host = match.group(0).lower()
        if host in ALLOWED_HOSTS or SERVICE_PRINCIPAL.fullmatch(host):
            continue
        found.append("domain")
        break
    return found


def scan_python(source: str) -> Iterator[tuple[int, str]]:
    """Yield findings in the string literals of Python source."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            for offset, kind in scan_text(node.value):
                yield node.lineno + offset - 1, kind


def scan_file(path: Path, display: str) -> list[Violation]:
    """Return the findings of one file. A file that is not UTF-8 text is skipped."""
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    items = scan_python(text) if path.suffix == ".py" else scan_text(text)
    return [Violation(display, line, kind) for line, kind in items]


def iter_files(root: Path, scan_roots: Sequence[str]) -> Iterator[Path]:
    """Yield the text files under the scanned roots, in a stable order."""
    for name in scan_roots:
        base = root / name
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or SKIP_DIRS & set(path.relative_to(root).parts):
                continue
            if path.suffix in TEXT_SUFFIXES or path.name in TEXT_NAMES:
                yield path


def scan(root: Path = ROOT, scan_roots: Sequence[str] = SCAN_ROOTS) -> list[Violation]:
    """Scan the roots under ``root`` and return every finding."""
    return [
        violation
        for path in iter_files(root, scan_roots)
        for violation in scan_file(path, path.relative_to(root).as_posix())
    ]


def main(argv: Sequence[str] | None = None) -> int:
    """Exit 1 when any scanned file holds a cloud identifier literal.

    Args:
        argv: Command-line arguments, excluding the program name.

    Returns:
        Zero when clean, otherwise 1.
    """
    parser = argparse.ArgumentParser(description="Reject cloud identifier literals.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root to scan.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    violations = scan(args.root)
    for violation in violations:
        print(f"{violation.path}:{violation.line}: {violation.kind}", file=sys.stderr)
    if violations:
        return 1
    print("no cloud identifier literals")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
