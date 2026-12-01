"""Reject file names that must never be committed."""

from __future__ import annotations

import argparse
import fnmatch
import sys
from collections.abc import Sequence
from pathlib import Path

FORBIDDEN_SUFFIXES: tuple[str, ...] = (
    ".duckdb",
    ".duckdb.wal",
    ".db",
    ".sqlite",
    ".sqlite3",
    ".pem",
    ".key",
)

FORBIDDEN_GLOBS: tuple[str, ...] = (
    "tokens*.json",
    "brief*.json",
    "agenda*.json",
)


def is_forbidden_path(path: str) -> bool:
    """Return True when the file name is a secret or an operational export.

    Args:
        path: A path from the hook or from a tracked-file listing.

    Returns:
        True when the basename is forbidden.
    """
    name = Path(path).name.lower()
    if name.endswith(FORBIDDEN_SUFFIXES):
        return True
    for pattern in FORBIDDEN_GLOBS:
        if fnmatch.fnmatch(name, pattern):
            return True
    if name == ".env":
        return True
    if name.startswith(".env.") and name != ".env.example":
        return True
    return False


def main(argv: Sequence[str] | None = None) -> int:
    """Exit 1 when any argument is a forbidden file name.

    Args:
        argv: Command-line arguments, excluding the program name.

    Returns:
        Zero when every path is allowed, otherwise 1.
    """
    parser = argparse.ArgumentParser(description="Reject forbidden file types.")
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args(list(argv) if argv is not None else None)
    forbidden = [path for path in args.paths if is_forbidden_path(path)]
    if not forbidden:
        return 0
    for path in forbidden:
        print(f"forbidden file type: {path}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
