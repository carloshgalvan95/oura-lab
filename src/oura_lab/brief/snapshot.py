"""Chart snapshot for the v1 API, built from the local warehouse.

This is the producer for ``api/schemas/snapshot.schema.json``. It reuses the
brief engine: the frame, the indices, the verdict, the habit and lag tests.
Two choices keep a multi-user backend neutral. There is no private analytics
file, so sleep targets are a generic default, and habit tags are never read,
so only the structural exposures (naps and a steps split) can reach the forest
block. The optional ``domains`` key carries the personal hub facts that ADR 0019,
ADR 0020, ADR 0021, and ADR 0022 allow: ``domains.sleep``, ``domains.night_vitals``,
``domains.activity``, and ``domains.heart``. A missing value stays missing and is
never replaced by zero.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from oura_lab.brief.activity_hub import activity_domain, load_activity_extras
from oura_lab.brief.assemble import MIN_VALID_NIGHTS, decide_latest, slot_of
from oura_lab.brief.config import AnalyticsConfig, MadFloors
from oura_lab.brief.derived import (
    cumulative_sum,
    series_modes,
    stacked_total,
    theil_sen_anchor,
    weekday_mean_and_n,
    window_dates,
)
from oura_lab.brief.effects import FOREST_CI_LEVEL, HabitTest, LagCell, habit_tests, lag_tests
from oura_lab.brief.frame import BriefError, DayRow, load_frame, open_warehouse
from oura_lab.brief.heart_hub import HEART_ZONE, heart_domain, load_heart_extras
from oura_lab.brief.indices import Indices, compute_indices
from oura_lab.brief.sleep import StressBalance, stress_balance
from oura_lab.brief.sleep_hub import load_optimal_windows, sleep_domain
from oura_lab.brief.verdict import PUSH_AT, RECOVER_AT
from oura_lab.brief.vitals_hub import load_vitals_extras, night_vitals_domain
from oura_lab.brief.weight import WEIGHT_CI_LEVEL, WeightReadout, load_profile_weight, merge_weight
from oura_lab.validate import EARLY_BELOW

SCHEMA_VERSION = "1"
MAX_WINDOW_NIGHTS = 90
MAX_ASSOCIATION_DAYS = 180
GENERIC_SLEEP_TARGET_HOURS = 8.0
NO_NIGHTS_LINE = "No nights are available yet."
FEW_NIGHTS_LINE = "Not enough nights yet for a verdict."

_OUTCOME_LABELS = {
    "hrv": "HRV",
    "rhr_min": "Resting heart rate",
    "temp": "Temperature deviation",
    "readiness": "Readiness",
    "lat_min": "Sleep latency",
    "night_h": "Night sleep hours",
    "stress_high_min": "High stress minutes",
}
_PREDICTOR_LABELS = {
    "steps": "Steps",
    "active_min": "Active minutes",
    "sed_min": "Sedentary minutes",
    "stress_high_min": "High stress minutes",
    "recovery_high_min": "High recovery minutes",
    "stress_bal": "Stress balance",
    "nap_h": "Nap hours",
    "bed_min": "Bedtime",
}
_LAG_LABELS = {**_OUTCOME_LABELS, **_PREDICTOR_LABELS}
_STAGES = (
    ("deep", "Deep"),
    ("rem", "REM"),
    ("light", "Light"),
    ("awake", "Awake"),
)


def generic_analytics() -> AnalyticsConfig:
    """Return the neutral settings used when no private file exists.

    The sleep targets are a generic 8 hours, not a person's target. Nothing
    else is configured: no habit names, no cycle, no log paths.
    """
    return AnalyticsConfig(
        weekday_sleep_target_hours=GENERIC_SLEEP_TARGET_HOURS,
        weekend_sleep_target_hours=GENERIC_SLEEP_TARGET_HOURS,
        mad_floors=MadFloors(),
        protocol_path=None,
        correction_notes_path=None,
    )


def build_snapshot(
    database: Path,
    timezone: ZoneInfo,
    *,
    now: datetime,
    analytics: AnalyticsConfig | None = None,
) -> dict[str, object]:
    """Build a v1 snapshot from a read-only warehouse.

    The window of every series is the latest 90 valid nights, or fewer when
    the warehouse holds fewer. The habit and lag tests read the latest 180
    days, which bounds the permutation cost of one sync run. A warehouse with
    no valid night gives an empty snapshot. A warehouse with fewer than 5
    valid nights gives the charts it can and no verdict. Every block reports
    its own ``n`` and sets ``early`` when ``n`` is below 14.

    Args:
        database: Path to the DuckDB file.
        timezone: Zone for the slot and for day completeness.
        now: Aware clock reading.
        analytics: Neutral settings. Defaults to ``generic_analytics()``.

    Returns:
        A snapshot document.

    Raises:
        BriefError: When the warehouse is missing or unreadable, or ``now``
            is naive.
        SchemaError: When a required table or column is missing.
    """
    if now.tzinfo is None:
        raise BriefError("now must be timezone-aware")
    moment = now.astimezone(timezone).replace(microsecond=0)
    settings = generic_analytics() if analytics is None else analytics
    connection = open_warehouse(database)
    try:
        frame = load_frame(connection, settings, timezone=timezone, today=moment.date())
        profile = load_profile_weight(connection, timezone)
        windows = load_optimal_windows(connection)
        vitals = load_vitals_extras(connection, frame.valid_rows, timezone)
        activity = load_activity_extras(connection, moment.date())
        heart = load_heart_extras(connection, now.astimezone(HEART_ZONE).date(), HEART_ZONE)
    finally:
        connection.close()
    valid = frame.valid_rows
    if not valid:
        return _document(moment, "hold", NO_NIGHTS_LINE, True, [_empty_fatigue()])
    indices = compute_indices(valid, settings.mad_floors)
    recent = frame.rows[-MAX_ASSOCIATION_DAYS:]
    habits = habit_tests(recent, (), settings, early_below=EARLY_BELOW)
    lags = lag_tests(recent, early_below=EARLY_BELOW)
    if len(valid) < MIN_VALID_NIGHTS:
        mode, line, quiet = "hold", FEW_NIGHTS_LINE, True
    else:
        strong = any(item.strong for item in habits) or any(item.strong for item in lags)
        decision = decide_latest(indices, strong_finding=strong)
        mode, line, quiet = decision.mode, decision.line, decision.quiet
    blocks: list[dict[str, object]] = [_fatigue_block(indices)]
    stress = stress_balance(frame.rows)
    if stress.days:
        blocks.append(_stress_block(stress))
    weight = merge_weight(profile, ())
    if weight is not None and weight.n >= 1:
        blocks.append(_weight_block(weight))
    complete = [row for row in recent if row.complete]
    if complete:
        blocks.append(_forest_block(habits, complete))
        blocks.append(_lag_block(lags, complete))
    stages = _stage_block(valid)
    if stages is not None:
        blocks.append(stages)
    domains: dict[str, object] = {}
    sleep = sleep_domain(valid, windows)
    if sleep is not None:
        domains["sleep"] = sleep
    night_vitals = night_vitals_domain(valid, vitals)
    if night_vitals is not None:
        domains["night_vitals"] = night_vitals
    activity_block = activity_domain(activity, frame.rows, moment.date())
    if activity_block is not None:
        domains["activity"] = activity_block
    heart_block = heart_domain(heart, now.astimezone(HEART_ZONE).date(), HEART_ZONE)
    if heart_block is not None:
        domains["heart"] = heart_block
    return _document(moment, mode, line, quiet, blocks, domains)


def _document(
    moment: datetime,
    mode: str,
    line: str,
    quiet: bool,
    blocks: list[dict[str, object]],
    domains: dict[str, object] | None = None,
) -> dict[str, object]:
    document: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "stale": False,
        "generated_at": moment.isoformat(),
        "meta": {"slot": slot_of(moment), "quiet": quiet},
        "verdict": {"mode": mode, "line": line},
        "blocks": list(blocks),
    }
    if domains:
        document["domains"] = domains
    return document


def _caption(n: int) -> str:
    text = f"n {n} nights in this window."
    return f"{text} Early signal." if n < EARLY_BELOW else text


def _round(value: float) -> float:
    return round(float(value), 6)


def _rounded(values: Sequence[float | None]) -> list[float | None]:
    return [None if item is None else _round(item) for item in values]


def _iso(days: Sequence[date]) -> list[str]:
    return [item.isoformat() for item in days]


def _tail(count: int) -> int:
    return max(0, count - MAX_WINDOW_NIGHTS)


def _empty_fatigue() -> dict[str, object]:
    return {
        "type": "line",
        "id": "fatigue",
        "n": 0,
        "early": True,
        "days": [],
        "index": [],
    }


def _fatigue_block(indices: Indices) -> dict[str, object]:
    start = _tail(len(indices.days))
    days = indices.days[start:]
    values = indices.fatigue[start:]
    adverse = {item.index - start for item in indices.anomalies if item.adv and item.index >= start}
    count = len(days)
    block: dict[str, object] = {
        "type": "line",
        "id": "fatigue",
        "n": count,
        "early": count < EARLY_BELOW,
        "days": _iso(days),
        "index": _rounded(values),
        "ewma": _rounded(indices.ewma[start:]),
        "hold_low": PUSH_AT,
        "hold_high": RECOVER_AT,
        "modes": series_modes(values, [position in adverse for position in range(count)]),
        "title": "Fatigue index",
        "unit": "index",
        "caption": _caption(count),
    }
    regime = indices.regime
    if regime is not None and regime.index >= start:
        block["regime"] = {"dir": regime.direction, "i": regime.index - start}
    return block


def _stress_block(stress: StressBalance) -> dict[str, object]:
    start = _tail(len(stress.days))
    days = _iso(stress.days[start:])
    balance = list(stress.balance[start:])
    means, counts = weekday_mean_and_n(days, balance)
    count = len(days)
    return {
        "type": "columns",
        "id": "stress_balance",
        "n": count,
        "early": count < EARLY_BELOW,
        "days": days,
        "stress_min": _rounded(stress.stress_min[start:]),
        "recovery_min": _rounded(stress.recovery_min[start:]),
        "balance": _rounded(balance),
        "cumulative": _rounded(cumulative_sum(balance)),
        "weekday_mean": _rounded(means),
        "weekday_n": counts,
        "title": "Stress balance",
        "unit": "min",
        "caption": _caption(count),
    }


def _weight_block(weight: WeightReadout) -> dict[str, object]:
    points = weight.points[_tail(len(weight.points)) :]
    days = _iso([point.day for point in points])
    kilograms: list[float | None] = [point.kg for point in points]
    count = len(days)
    block: dict[str, object] = {
        "type": "scatter",
        "id": "weight",
        "n": count,
        "early": count < EARLY_BELOW,
        "days": days,
        "kg": _rounded(kilograms),
        "ci_level": WEIGHT_CI_LEVEL,
        "title": "Weight",
        "unit": "kg",
    }
    for key, value in (
        ("weekly_slope", weight.weekly_slope),
        ("slope_low", weight.low),
        ("slope_high", weight.high),
    ):
        if value is not None:
            block[key] = _round(value)
    anchor = theil_sen_anchor(days, kilograms)
    if anchor is not None:
        block["anchor_day"] = anchor[0]
        block["anchor_kg"] = _round(anchor[1])
    if weight.profile_note:
        block["note"] = "A profile date is the sync day, not a weigh-in day."
        block["source"] = "Oura profile"
    return block


def _forest_block(habits: Sequence[HabitTest], complete: Sequence[DayRow]) -> dict[str, object]:
    tests: list[dict[str, object]] = []
    for item in habits:
        tests.append(
            {
                "exposure": item.exposure,
                "exposure_label": item.exposure,
                "outcome": item.outcome,
                "outcome_label": _OUTCOME_LABELS.get(item.outcome, item.outcome),
                "n_with": item.n_with,
                "n_without": item.n_without,
                "n": item.n,
                "g": _round(item.g),
                "ci_low": _round(item.low),
                "ci_high": _round(item.high),
                "p": _round(item.p),
                "q": _round(item.q),
                "early": item.early,
            }
        )
    block: dict[str, object] = {
        "type": "bars",
        "id": "forest",
        "n": len(complete),
        "early": True,
        "ci_level": FOREST_CI_LEVEL,
        "tests": tests,
        "title": "Associations",
        "caption": "Observed associations between daily exposures and outcomes. Early signal.",
    }
    window = window_dates(_iso([row.day for row in complete]))
    if window is not None:
        block["window_start"], block["window_end"] = window
    return block


def _lag_block(lags: Sequence[LagCell], complete: Sequence[DayRow]) -> dict[str, object]:
    cells: list[dict[str, object]] = []
    labels: dict[str, str] = {}
    for item in lags:
        cells.append(
            {
                "predictor": item.predictor,
                "outcome": item.outcome,
                "lag": item.lag,
                "n": item.n,
                "rho": _round(item.rho),
                "p": _round(item.p),
                "q": _round(item.q),
                "early": item.early,
            }
        )
        for name in (item.predictor, item.outcome):
            labels[name] = _LAG_LABELS.get(name, name.replace("_", " "))
    return {
        "type": "heatmap",
        "id": "lagmap",
        "n": len(complete),
        "early": True,
        "cells": cells,
        "labels": labels,
        "window_days": len(complete),
        "title": "Lags",
    }


def _stage_block(valid: Sequence[DayRow]) -> dict[str, object] | None:
    rows = valid[_tail(len(valid)) :]
    columns: dict[str, list[float | None]] = {
        "deep": [row.deep_h for row in rows],
        "rem": [row.rem_h for row in rows],
        "light": [row.light_h for row in rows],
        "awake": [row.awake_h for row in rows],
    }
    totals = stacked_total([columns[name] for name, _ in _STAGES])
    count = sum(1 for item in totals if item is not None)
    if count == 0:
        return None
    return {
        "type": "stacked",
        "id": "bands",
        "n": count,
        "early": count < EARLY_BELOW,
        "days": _iso([row.day for row in rows]),
        "series": [
            {"name": name, "label": label, "unit": "h", "values": _rounded(columns[name])}
            for name, label in _STAGES
        ],
        "total": _rounded(totals),
        "ramp_order": [name for name, _ in _STAGES],
        "title": "Sleep stages",
        "caption": _caption(count),
    }
