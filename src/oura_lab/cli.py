"""Command line entry points for Oura Lab."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from oura_lab.auth import AuthError
from oura_lab.brief import BriefError, generate_brief, load_analytics
from oura_lab.canvas import StampError, stamp_canvas
from oura_lab.config import ConfigError, load_data_location, load_settings
from oura_lab.coverage import WarehouseError, collect_coverage, render_json, render_text
from oura_lab.http import RetryError
from oura_lab.lock import LockError, ProcessLock
from oura_lab.storage import SchemaError, StorageError
from oura_lab.sync import SyncMode, run_sync
from oura_lab.validate import (
    DocumentError,
    RulesError,
    lint_canvas_file,
    load_rules,
    validate_file,
)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``oura-lab`` command.

    Args:
        argv: Arguments, excluding the program name. Defaults to the process
            arguments.

    Returns:
        A process status code. For sync, 0 is success, 1 is a held lock, 2 is a
        configuration error, and 3 is a sync error. For validate and
        lint-canvas, 0 is valid, 1 is a rule failure, and 2 means the file
        cannot be read. For brief, 0 is a valid brief, 1 means validation
        failed, 2 is configuration or the output path, and 3 is the warehouse.
        For canvas, 0 is a stamped file, 1 is a rule failure, and 2 means a
        file cannot be read or written. For coverage, 0 is a report, 2 is
        configuration, and 3 is a missing database or schema. For context,
        0 is a view, 2 is a bad input, and 3 is the database.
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
    validate_parser = subcommands.add_parser(
        "validate",
        help="Check a brief JSON file against the product rules.",
        description="Check a brief JSON file against the product rules.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  oura-lab validate <brief.json>\n"
            "\n"
            "Exit codes: 0 valid, 1 a rule failed, "
            "2 the file or the rules file cannot be read."
        ),
    )
    validate_parser.add_argument("path", help="Path to a brief JSON file.")
    lint_parser = subcommands.add_parser(
        "lint-canvas",
        help="Check a canvas file for forbidden elements.",
        description="Check a canvas file for forbidden elements and the DATA line.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  oura-lab lint-canvas <file>\n"
            "\n"
            "Exit codes: 0 valid, 1 a rule failed, 2 the file cannot be read."
        ),
    )
    lint_parser.add_argument("path", help="Path to a canvas source file.")
    brief_parser = subcommands.add_parser(
        "brief",
        help="Write a deterministic brief from the local warehouse.",
        description="Write a deterministic brief from the local warehouse.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  oura-lab brief --out <brief.json>\n"
            "\n"
            "Exit codes: 0 valid, 1 the brief failed validation, "
            "2 configuration or the output path, 3 the warehouse."
        ),
    )
    brief_parser.add_argument(
        "--out",
        required=True,
        help="Path to write the brief JSON.",
    )
    canvas_parser = subcommands.add_parser(
        "canvas",
        help="Stamp a brief into the chart template.",
        description="Stamp a brief into the chart template.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  oura-lab canvas --from <brief.json> --out <file>\n"
            "\n"
            "Exit codes: 0 valid, 1 the brief or the canvas failed a rule, "
            "2 a file cannot be read or written."
        ),
    )
    canvas_parser.add_argument("--from", dest="source", required=True, help="Brief JSON file.")
    canvas_parser.add_argument("--out", required=True, help="Path to write the canvas file.")
    canvas_parser.add_argument(
        "--template",
        default="canvas/brief.tsx",
        help="Template path. Defaults to canvas/brief.tsx in the working directory.",
    )
    coverage_parser = subcommands.add_parser(
        "coverage",
        help="Report row counts, date spans, gaps, and freshness.",
        description="Report row counts, date spans, gaps, and freshness.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  oura-lab coverage\n"
            "  oura-lab coverage --json\n"
            "\n"
            "Exit codes: 0 a report, 2 configuration, "
            "3 the database is missing or the schema cannot be read."
        ),
    )
    coverage_parser.add_argument(
        "--json",
        action="store_true",
        help="Print the report as JSON.",
    )
    context_parser = subcommands.add_parser(
        "context",
        help="Build the daily context view from private JSON.",
        description="Build the daily context view from private JSON.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  oura-lab context\n"
            "\n"
            "Exit codes: 0 the view was written, 2 a context file is invalid, "
            "3 the database is missing or cannot be written."
        ),
    )
    context_parser.add_argument(
        "--dir",
        default="",
        help="Context directory. Defaults to OURA_LAB_CONTEXT_DIR.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.command == "validate":
        return _validate(Path(str(args.path)))
    if args.command == "lint-canvas":
        return _lint_canvas(Path(str(args.path)))
    if args.command == "brief":
        return _brief(Path(str(args.out)))
    if args.command == "canvas":
        return _canvas(Path(str(args.source)), Path(str(args.out)), Path(str(args.template)))
    if args.command == "coverage":
        return _coverage(as_json=bool(args.json))
    if args.command == "context":
        return _context(str(args.dir))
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


def _brief(path: Path) -> int:
    try:
        database, timezone = load_data_location()
        analytics = load_analytics()
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    try:
        document = generate_brief(database, timezone, analytics)
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (BriefError, SchemaError, StorageError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    try:
        path.write_text(
            json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
    except (OSError, TypeError, ValueError):
        print("cannot write the brief file", file=sys.stderr)
        return 2
    try:
        result = validate_file(path)
    except (DocumentError, RulesError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return _report(result.ok, [issue.message for issue in result.issues])


def _canvas(source: Path, destination: Path, template: Path) -> int:
    try:
        raw = source.read_text(encoding="utf-8")
    except OSError:
        print("cannot read the brief file", file=sys.stderr)
        return 2
    try:
        document: object = json.loads(raw)
    except json.JSONDecodeError:
        print("brief is not valid JSON", file=sys.stderr)
        return 2
    try:
        template_text = template.read_text(encoding="utf-8")
    except OSError:
        print("cannot read the canvas template", file=sys.stderr)
        return 2
    try:
        rules = load_rules()
    except RulesError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    try:
        stamped = stamp_canvas(document, template_text, rules=rules)
    except StampError as exc:
        for message in exc.messages:
            print(message, file=sys.stderr)
        return 1
    try:
        destination.write_text(stamped, encoding="utf-8")
    except OSError:
        print("cannot write the canvas file", file=sys.stderr)
        return 2
    print("ok")
    return 0


def _coverage(*, as_json: bool) -> int:
    try:
        database, timezone = load_data_location()
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    today = datetime.now(timezone).date()
    try:
        report = collect_coverage(database, timezone, today=today)
    except WarehouseError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    text = render_json(report) if as_json else render_text(report)
    print(text, end="")
    return 0


def _context(directory: str) -> int:
    try:
        database, _timezone = load_data_location()
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    chosen = directory.strip() or os.environ.get("OURA_LAB_CONTEXT_DIR", "").strip()
    if chosen == "":
        print("OURA_LAB_CONTEXT_DIR is required", file=sys.stderr)
        return 2
    from oura_lab.context import ContextError, build_context_view

    try:
        count, unnamed = build_context_view(database, Path(chosen))
    except ContextError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    print(f"context days {count}")
    print(f"unnamed tags {unnamed}")
    return 0


def _validate(path: Path) -> int:
    try:
        result = validate_file(path)
    except (DocumentError, RulesError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return _report(result.ok, [issue.message for issue in result.issues])


def _lint_canvas(path: Path) -> int:
    try:
        result = lint_canvas_file(path)
    except DocumentError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return _report(result.ok, [issue.message for issue in result.issues])


def _report(ok: bool, messages: list[str]) -> int:
    if ok:
        print("ok")
        return 0
    for message in messages:
        print(message, file=sys.stderr)
    return 1
