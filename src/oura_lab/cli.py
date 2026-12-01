"""Command line entry points for Oura Lab."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

from oura_lab.auth import AuthError
from oura_lab.config import ConfigError, load_settings
from oura_lab.http import RetryError
from oura_lab.lock import LockError, ProcessLock
from oura_lab.storage import StorageError
from oura_lab.sync import SyncMode, run_sync


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``oura-lab`` command.

    Args:
        argv: Arguments, excluding the program name. Defaults to the process
            arguments.

    Returns:
        A process status code. 0 is success, 1 is a held lock, 2 is a
        configuration error, and 3 is a sync error.
    """
    parser = argparse.ArgumentParser(prog="oura-lab", description="Oura Lab commands.")
    subcommands = parser.add_subparsers(dest="command", required=True)
    sync_parser = subcommands.add_parser(
        "sync",
        help="Pull Oura API v2 collections into the local database.",
    )
    sync_parser.add_argument(
        "--backfill",
        action="store_true",
        help="Pull from 2018-01-01 instead of today plus the previous overlap days.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    return _sync(backfill=bool(args.backfill))


def _sync(*, backfill: bool) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    mode: SyncMode = "backfill" if backfill else "incremental"
    try:
        with ProcessLock(settings.lock_path):
            run_sync(settings, mode=mode)
    except LockError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (AuthError, StorageError, ConfigError, RetryError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    return 0
