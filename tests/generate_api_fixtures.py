"""Write seeded synthetic API fixtures.

Run from the repository root:

    uv run python tests/generate_api_fixtures.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path

SEED = 20261201
OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "api"


def _days(count: int) -> list[str]:
    return [f"2024-06-{day:02d}" for day in range(1, count + 1)]


def _wave(rng: random.Random, count: int) -> list[float]:
    return [round(rng.uniform(-1.0, 1.0), 2) for _ in range(count)]


def _line(block_id: str, count: int, *, early: bool) -> dict[str, object]:
    rng = random.Random(SEED + count)
    return {
        "type": "line",
        "id": block_id,
        "n": count,
        "early": early,
        "days": _days(count),
        "index": _wave(rng, count),
    }


def _blocks(count: int, *, early: bool) -> list[dict[str, object]]:
    rng = random.Random(SEED)
    days = _days(count)
    return [
        _line("fatigue", count, early=early),
        {
            "type": "scatter",
            "id": "weight",
            "n": count,
            "early": early,
            "days": days,
            "kg": [round(1.0 + 0.01 * index, 2) for index in range(count)],
            "weekly_slope": 0.01,
            "slope_low": 0.0,
            "slope_high": 0.02,
        },
        {
            "type": "columns",
            "id": "stress_balance",
            "n": count,
            "early": early,
            "days": days,
            "balance": _wave(rng, count),
        },
        {
            "type": "bars",
            "id": "forest",
            "n": count,
            "early": True,
            "tests": [
                {
                    "exposure": "habit-a",
                    "outcome": "index",
                    "n_with": 4,
                    "n_without": 5,
                    "n": 9,
                    "g": 0.2,
                    "ci_low": -0.1,
                    "ci_high": 0.5,
                    "p": 0.2,
                    "q": 0.4,
                    "early": True,
                }
            ],
        },
        {
            "type": "heatmap",
            "id": "lagmap",
            "n": count,
            "early": True,
            "cells": [
                {
                    "predictor": "series-a",
                    "outcome": "series-b",
                    "lag": 1,
                    "n": count,
                    "rho": 0.1,
                    "p": 0.4,
                    "q": 0.5,
                    "early": early,
                }
            ],
        },
        {
            "type": "stacked",
            "id": "bands",
            "n": count,
            "early": early,
            "days": days,
            "series": [
                {"name": "band-a", "values": [0.2] * count},
                {"name": "band-b", "values": [0.3] * count},
            ],
        },
    ]


def _snapshot(*, quiet: bool, stale: bool, count: int, early: bool) -> dict[str, object]:
    mode = "hold" if quiet else "recover"
    line = (
        "Quiet day. Nothing stands outside the baseline."
        if quiet
        else "Synthetic index moved with the band."
    )
    return {
        "schema_version": "1",
        "stale": stale,
        "meta": {"slot": "weekday_morning", "quiet": quiet},
        "verdict": {"mode": mode, "line": line},
        "blocks": _blocks(count, early=early),
    }


def fixtures() -> dict[str, object]:
    """Return every committed API fixture, keyed by file name."""
    normal = _snapshot(quiet=False, stale=False, count=28, early=False)
    quiet = _snapshot(quiet=True, stale=False, count=28, early=False)
    early = _snapshot(quiet=False, stale=False, count=9, early=True)
    empty = {
        "schema_version": "1",
        "stale": False,
        "meta": {"slot": "weekday_evening", "quiet": False},
        "verdict": {"mode": "hold", "line": "No points to draw."},
        "blocks": [
            {
                "type": "line",
                "id": "fatigue",
                "n": 0,
                "early": True,
                "days": [],
                "index": [],
            }
        ],
    }
    stale = _snapshot(quiet=False, stale=True, count=28, early=False)
    return {
        "normal_day.json": normal,
        "quiet_day.json": quiet,
        "early_signal.json": early,
        "empty_block.json": empty,
        "stale_snapshot.json": stale,
        "status_ok.json": {
            "schema_version": "1",
            "needs_reauth": False,
            "sync_state": "ok",
            "stale": False,
        },
        "status_needs_reauth.json": {
            "schema_version": "1",
            "needs_reauth": True,
            "sync_state": "error",
            "stale": True,
        },
        "consent_yes.json": {
            "schema_version": "1",
            "consented": True,
            "text_version": "2024-01",
            "scopes": ["daily"],
        },
        "consent_no.json": {
            "schema_version": "1",
            "consented": False,
            "text_version": "2024-01",
            "scopes": [],
        },
    }


def main() -> None:
    """Write the fixtures under tests/fixtures/api."""
    OUT.mkdir(parents=True, exist_ok=True)
    for name, payload in fixtures().items():
        path = OUT / name
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(fixtures())} fixtures")


if __name__ == "__main__":
    main()
