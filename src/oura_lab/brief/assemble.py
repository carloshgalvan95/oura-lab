"""Assemble a brief document that passes the validator.

Angles stay empty. Candidates, forecasts, and habit tests are included.
Internal run details stay out of ``meta``.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from oura_lab.brief.candidates import Published, build_drafts, load_shown, rank_candidates
from oura_lab.brief.config import AnalyticsConfig, NamedPeriod
from oura_lab.brief.cycle import CycleReadout, read_cycle
from oura_lab.brief.effects import HabitTest, LagCell, TagRow, habit_tests, lag_tests, load_tags
from oura_lab.brief.experiment import ExperimentReadout, load_protocol, read_experiment
from oura_lab.brief.forecasts import (
    EWMA_METHOD,
    SLEEP_METHOD,
    EwmaFan,
    Forecasts,
    SleepFan,
    build_forecasts,
    write_forecast_log,
)
from oura_lab.brief.frame import BriefError, DayRow, Frame, load_frame, open_warehouse
from oura_lab.brief.indices import Indices, compute_indices
from oura_lab.brief.sleep import (
    Regularity,
    SleepBalance,
    StressBalance,
    sleep_balance,
    sleep_regularity,
    stress_balance,
)
from oura_lab.brief.verdict import VerdictDecision, decide_verdict
from oura_lab.brief.weight import WeightReadout, load_profile_weight, load_weight_log, merge_weight
from oura_lab.validate import EARLY_BELOW

MIN_VALID_NIGHTS = 5
_NO_CHANGE = "No change stands outside your baseline."


def generate_brief(
    database: Path,
    timezone: ZoneInfo,
    analytics: AnalyticsConfig,
    *,
    now: datetime | None = None,
) -> dict[str, object]:
    """Build a brief from a read-only warehouse.

    Args:
        database: Path to the DuckDB file.
        timezone: Zone for the slot and for completeness.
        analytics: Private targets and optional file paths.
        now: Aware clock reading. Defaults to the current time in ``timezone``.

    Returns:
        A brief object with ``meta``, ``verdict``, ``registry``, ``c``,
        ``angles``, ``chat``, and ``candidates``.

    Raises:
        BriefError: When the warehouse is missing, the clock is naive, or
            there are fewer than five valid nights.
        SchemaError: When a required table or column is missing.
        ConfigError: When a configured protocol or correction file is unusable.
    """
    moment = _moment(timezone, now)
    connection = open_warehouse(database)
    try:
        frame = load_frame(connection, analytics, timezone=timezone, today=moment.date())
        tags = load_tags(connection, timezone)
        profile = load_profile_weight(connection, timezone)
    finally:
        connection.close()
    if len(frame.valid_rows) < MIN_VALID_NIGHTS:
        raise BriefError("fewer than 5 valid nights")
    indices = compute_indices(frame.valid_rows, analytics.mad_floors)
    balance = sleep_balance(frame.valid_rows)
    regularity = sleep_regularity(frame.valid_rows)
    stress = stress_balance(frame.rows)
    experiment = _experiment(analytics, frame, moment.date())
    forecasts = build_forecasts(frame.valid_rows, analytics, early_below=EARLY_BELOW)
    if analytics.forecast_log_path is not None:
        write_forecast_log(
            analytics.forecast_log_path,
            forecasts,
            made_at=moment,
            timezone=timezone,
        )
    habits = habit_tests(frame.rows, tags, analytics, early_below=EARLY_BELOW)
    lags = lag_tests(frame.rows, early_below=EARLY_BELOW)
    strong = any(item.strong for item in habits) or any(item.strong for item in lags)
    cycle = _cycle(analytics, frame, indices, tags, timezone)
    weight = merge_weight(profile, load_weight_log(analytics.weight_log_path))
    slot = slot_of(moment)
    last_day = indices.days[-1]
    candidates = rank_candidates(
        build_drafts(
            habits=habits,
            lags=lags,
            anomalies=indices.anomalies,
            last_index=len(indices.days) - 1,
            regime=indices.regime,
            cumulative_h=balance.cumulative_h[-1] if balance.cumulative_h else None,
            last_day=last_day,
            valid_n=len(indices.days),
            cycle=cycle,
            weight=weight,
            early_below=EARLY_BELOW,
        ),
        load_shown(analytics.state_path),
        today=moment.date(),
        run_key=f"{last_day.isoformat()}|{slot}",
    )
    decision = decide_latest(indices, strong_finding=strong)
    return _document(
        slot=slot,
        decision=decision,
        indices=indices,
        balance=balance,
        regularity=regularity,
        stress=stress,
        experiment=experiment,
        forecasts=forecasts,
        habits=habits,
        lags=lags,
        cycle=cycle,
        weight=weight,
        candidates=candidates,
        complete_n=sum(1 for row in frame.rows if row.complete),
        periods=analytics.named_periods,
        calendar_note=analytics.usable_variance is False,
        valid_rows=frame.valid_rows,
    )


def _moment(timezone: ZoneInfo, now: datetime | None) -> datetime:
    if now is None:
        return datetime.now(timezone)
    if now.tzinfo is None:
        raise BriefError("now must be timezone-aware")
    return now.astimezone(timezone)


def slot_of(moment: datetime) -> str:
    """Return the brief slot for a local time: ``weekend``, morning, or evening."""
    if moment.weekday() >= 5:
        return "weekend"
    if moment.hour < 13:
        return "weekday_morning"
    return "weekday_evening"


def _experiment(
    analytics: AnalyticsConfig,
    frame: Frame,
    today: date,
) -> ExperimentReadout | None:
    if analytics.protocol_path is None:
        return None
    protocol = load_protocol(analytics.protocol_path)
    return read_experiment(protocol, frame, today)


def _cycle(
    analytics: AnalyticsConfig,
    frame: Frame,
    indices: Indices,
    tags: tuple[TagRow, ...],
    timezone: ZoneInfo,
) -> CycleReadout | None:
    if analytics.scheduled_cycle is None:
        return None
    return read_cycle(frame.valid_rows, indices, analytics.scheduled_cycle, tags, timezone)


def decide_latest(indices: Indices, *, strong_finding: bool) -> VerdictDecision:
    """Decide the verdict for the last valid night of ``indices``."""
    last = len(indices.fatigue) - 1
    last_z = {
        "hrv": indices.hrv_z[last],
        "rhr_min": indices.rhr_z[last],
        "temp": indices.temp_z[last],
        "readiness": indices.readiness_z[last],
    }
    anomalies = tuple(item for item in indices.anomalies if item.index == last)
    return decide_verdict(
        fatigue=indices.fatigue[last],
        last_z=last_z,
        debt3=indices.debt3[last],
        last_anomalies=anomalies,
        regime=indices.regime,
        strong_finding=strong_finding,
    )


def _document(
    *,
    slot: str,
    decision: VerdictDecision,
    indices: Indices,
    balance: SleepBalance,
    regularity: Regularity,
    stress: StressBalance,
    experiment: ExperimentReadout | None,
    forecasts: Forecasts,
    habits: Sequence[HabitTest],
    lags: Sequence[LagCell],
    cycle: CycleReadout | None,
    weight: WeightReadout | None,
    candidates: Sequence[Published],
    complete_n: int,
    periods: Sequence[NamedPeriod],
    calendar_note: bool,
    valid_rows: Sequence[DayRow],
) -> dict[str, object]:
    n = len(indices.days)
    early = n < EARLY_BELOW
    registry: list[object] = [
        _chart("fatigue", "trend", "fatigue_index", n, early),
        _chart("zlines", "trend", "z_adverse", n, early),
    ]
    blocks: list[object] = [
        _fatigue_block(indices, decision, n, early),
        _z_block(indices, n, early),
    ]
    if stress.days:
        stress_n = len(stress.days)
        stress_early = stress_n < EARLY_BELOW
        registry.append(
            _chart("stress_balance", "derived", "stress_recovery_balance", stress_n, stress_early)
        )
        blocks.append(_stress_block(stress, stress_n, stress_early))
    registry.append(_chart("sleep_goal", "balance", "sleep_cumulative_balance", n, early))
    registry.append(_chart("regularity", "derived", "bedtime_wake_regularity", n, early))
    blocks.append(_sleep_block(balance, n, early))
    blocks.append(_regularity_block(regularity, n, early))
    registry.append(_chart("forecast", "forecast", "next_nights", n, early))
    blocks.append(_forecast_block(forecasts, n, early))
    if complete_n >= 1:
        registry.append(_chart("forest", "effect", "tag_effects", complete_n, True))
        registry.append(_chart("lagmap", "correlation", "lag_spearman", complete_n, True))
        blocks.append(_forest_block(habits, complete_n))
        blocks.append(_lag_block(lags, complete_n))
    if cycle is not None and cycle.n >= 1:
        registry.append(_chart("dose", "dose_phase", "dose_cycle_z", cycle.n, True))
        blocks.append(_cycle_block(cycle))
    if weight is not None and weight.n >= 1:
        registry.append(_chart("weight", "trend", "weight_trend", weight.n, weight.early))
        blocks.append(_weight_block(weight))
    if experiment is not None:
        exp_n = max(1, len(experiment.slots))
        registry.append(_chart("experiment", "experiment", "active_experiment", exp_n, True))
        blocks.append(_experiment_block(experiment, exp_n))
    if calendar_note:
        blocks.append(
            {
                "id": "calendar",
                "note": "Calendar load has no usable variance for correlation.",
            }
        )
    if periods:
        blocks.append(_periods_block(periods, valid_rows))
    document: dict[str, object] = {}
    document["meta"] = {"slot": slot, "quiet": decision.quiet}
    document["verdict"] = {"mode": decision.mode, "line": decision.line}
    document["registry"] = registry
    document["c"] = blocks
    document["angles"] = []
    document["chat"] = _chat(decision, experiment, candidates)
    document["candidates"] = [item.as_dict() for item in candidates]
    return document


def _chat(
    decision: VerdictDecision,
    experiment: ExperimentReadout | None,
    candidates: Sequence[Published],
) -> list[str]:
    if decision.quiet:
        return [decision.line]
    if candidates:
        return [decision.line, candidates[0].summary]
    if experiment is not None and experiment.status == "active":
        second = f"An experiment is active, day {experiment.day_index} of {experiment.span}."
        return [decision.line, second]
    return [decision.line, _NO_CHANGE]


def _chart(chart_id: str, chart_cls: str, metric: str, n: int, early: bool) -> dict[str, object]:
    return {"id": chart_id, "cls": chart_cls, "metric": metric, "n": n, "early": early}


def _fatigue_block(
    indices: Indices,
    decision: VerdictDecision,
    n: int,
    early: bool,
) -> dict[str, object]:
    block: dict[str, object] = {}
    block["id"] = "fatigue"
    block["n"] = n
    block["early"] = early
    block["days"] = _days(indices.days)
    block["index"] = _nums(indices.fatigue)
    block["ewma"] = _nums(indices.ewma)
    block["debt3"] = _optional_nums(indices.debt3)
    block["cited"] = list(decision.cited)
    if indices.regime is None:
        block["regime"] = None
    else:
        block["regime"] = {"dir": indices.regime.direction, "i": indices.regime.index}
    return block


def _z_block(indices: Indices, n: int, early: bool) -> dict[str, object]:
    anomalies: list[object] = []
    for item in indices.anomalies:
        anomalies.append(
            {"metric": item.metric, "i": item.index, "z": _num(item.z), "adv": item.adv}
        )
    block: dict[str, object] = {}
    block["id"] = "zlines"
    block["n"] = n
    block["early"] = early
    block["days"] = _days(indices.days)
    block["hrv"] = _optional_nums(indices.hrv_z)
    block["rhr_min"] = _optional_nums(indices.rhr_z)
    block["temp"] = _optional_nums(indices.temp_z)
    block["readiness"] = _optional_nums(indices.readiness_z)
    block["anomalies"] = anomalies
    return block


def _stress_block(stress: StressBalance, n: int, early: bool) -> dict[str, object]:
    block: dict[str, object] = {}
    block["id"] = "stress_balance"
    block["n"] = n
    block["early"] = early
    block["days"] = _days(stress.days)
    block["stress_min"] = _nums(stress.stress_min)
    block["recovery_min"] = _optional_nums(stress.recovery_min)
    block["balance"] = _optional_nums(stress.balance)
    return block


def _sleep_block(balance: SleepBalance, n: int, early: bool) -> dict[str, object]:
    block: dict[str, object] = {}
    block["id"] = "sleep_goal"
    block["n"] = n
    block["early"] = early
    block["days"] = _days(balance.days)
    block["gap_h"] = _optional_nums(balance.gap_h)
    block["cumulative_h"] = _optional_nums(balance.cumulative_h)
    block["weekday_net_h"] = _num(balance.weekday_net_h)
    block["weekend_net_h"] = _num(balance.weekend_net_h)
    block["weekday_met"] = balance.weekday_met
    block["weekend_met"] = balance.weekend_met
    block["weekday_nights"] = balance.weekday_nights
    block["weekend_nights"] = balance.weekend_nights
    return block


def _regularity_block(regularity: Regularity, n: int, early: bool) -> dict[str, object]:
    block: dict[str, object] = {}
    block["id"] = "regularity"
    block["n"] = n
    block["early"] = early
    block["days"] = _days(regularity.days)
    block["bed_min"] = _optional_nums(regularity.bed_min)
    block["wake_min"] = _optional_nums(regularity.wake_min)
    block["bed_sd_min"] = _num(regularity.bed_sd_min)
    block["wake_sd_min"] = _num(regularity.wake_sd_min)
    block["bed_median_min"] = _num(regularity.bed_median_min)
    block["wake_median_min"] = _num(regularity.wake_median_min)
    block["social_jet_lag_min"] = _num(regularity.social_jet_lag_min)
    return block


def _experiment_block(experiment: ExperimentReadout, n: int) -> dict[str, object]:
    slots: list[object] = []
    for item in experiment.slots:
        slots.append(
            {
                "day": item.day.isoformat(),
                "adherence": item.adherence,
                "lat_min": _num(item.lat_min),
                "night_h": _num(item.night_h),
            }
        )
    block: dict[str, object] = {}
    block["id"] = "experiment"
    block["n"] = n
    block["early"] = True
    block["experiment_id"] = experiment.id
    block["title"] = experiment.title
    block["protocol"] = experiment.protocol
    block["start"] = experiment.start.isoformat()
    block["end"] = experiment.end.isoformat()
    block["status"] = experiment.status
    block["day"] = experiment.day_index
    block["of"] = experiment.span
    block["slots"] = slots
    block["baseline_lat_min"] = _num(experiment.baseline_lat_min)
    block["baseline_night_h"] = _num(experiment.baseline_night_h)
    block["pre_naps"] = experiment.pre_naps
    block["eval_lat_min"] = _num(experiment.eval_lat_min)
    block["eval_night_h"] = _num(experiment.eval_night_h)
    block["adherent"] = experiment.adherent
    block["tracked"] = experiment.tracked
    block["review"] = experiment.review.isoformat()
    if experiment.note is not None:
        block["note"] = experiment.note
    return block


def _forecast_block(forecasts: Forecasts, n: int, early: bool) -> dict[str, object]:
    block: dict[str, object] = {}
    block["id"] = "forecast"
    block["n"] = n
    block["early"] = early
    block["method"] = EWMA_METHOD
    block["sleep_method"] = SLEEP_METHOD
    block["readiness"] = _ewma_payload(forecasts.readiness)
    block["hrv"] = _ewma_payload(forecasts.hrv)
    block["total_h"] = _sleep_payload(forecasts.total_h)
    return block


def _ewma_payload(fan: EwmaFan | None) -> dict[str, object] | None:
    if fan is None:
        return None
    return {
        "n": fan.n,
        "early": fan.early,
        "alpha": fan.alpha,
        "mae": _num(fan.mae),
        "mae_naive": _num(fan.mae_naive),
        "scale": _num(fan.scale),
        "days": _days(tuple(point.day for point in fan.points)),
        "yhat": _nums(tuple(point.yhat for point in fan.points)),
        "low": _nums(tuple(point.low for point in fan.points)),
        "high": _nums(tuple(point.high for point in fan.points)),
    }


def _sleep_payload(fan: SleepFan | None) -> dict[str, object] | None:
    if fan is None:
        return None
    targets: list[float] = []
    goals: list[float] = []
    for point in fan.points:
        if point.target_h is None or point.p_goal is None:
            raise BriefError("sleep forecast is missing a target")
        targets.append(point.target_h)
        goals.append(point.p_goal)
    return {
        "n": fan.n,
        "early": fan.early,
        "mae": _num(fan.mae),
        "mae_naive": _num(fan.mae_naive),
        "scale": _num(fan.scale),
        "days": _days(tuple(point.day for point in fan.points)),
        "yhat": _nums(tuple(point.yhat for point in fan.points)),
        "low": _nums(tuple(point.low for point in fan.points)),
        "high": _nums(tuple(point.high for point in fan.points)),
        "target_h": _nums(targets),
        "p_goal": _nums(goals),
    }


def _forest_block(habits: Sequence[HabitTest], n: int) -> dict[str, object]:
    tests: list[object] = []
    for item in habits:
        tests.append(
            {
                "exposure": item.exposure,
                "outcome": item.outcome,
                "n_with": item.n_with,
                "n_without": item.n_without,
                "n": item.n,
                "g": _num(item.g),
                "ci_low": _num(item.low),
                "ci_high": _num(item.high),
                "p": _num(item.p),
                "q": _num(item.q),
                "early": item.early,
            }
        )
    return {"id": "forest", "n": n, "early": True, "tests": tests}


def _lag_block(lags: Sequence[LagCell], n: int) -> dict[str, object]:
    cells: list[object] = []
    for item in lags:
        cells.append(
            {
                "predictor": item.predictor,
                "outcome": item.outcome,
                "lag": item.lag,
                "n": item.n,
                "rho": _num(item.rho),
                "p": _num(item.p),
                "q": _num(item.q),
                "early": item.early,
            }
        )
    return {"id": "lagmap", "n": n, "early": True, "cells": cells}


def _cycle_block(cycle: CycleReadout) -> dict[str, object]:
    means: list[object] = []
    for mean in cycle.means:
        means.append(
            {
                "outcome": mean.outcome,
                "amount": _num(mean.amount),
                "phase": mean.phase,
                "mean_z": _num(mean.mean_z),
                "n": mean.n,
            }
        )
    contrasts: list[object] = []
    for contrast in cycle.contrasts:
        contrasts.append(
            {
                "outcome": contrast.outcome,
                "diff": _num(contrast.diff),
                "n_early": contrast.n_early,
                "n_rest": contrast.n_rest,
                "mean_early": _num(contrast.mean_early),
                "mean_rest": _num(contrast.mean_rest),
            }
        )
    return {
        "id": "dose",
        "n": cycle.n,
        "early": True,
        "note": "Configured cycle. Figures are z-score contrasts only.",
        "means": means,
        "contrasts": contrasts,
    }


def _weight_block(weight: WeightReadout) -> dict[str, object]:
    block: dict[str, object] = {}
    block["id"] = "weight"
    block["n"] = weight.n
    block["early"] = weight.early
    block["days"] = _days(tuple(point.day for point in weight.points))
    block["kg"] = _nums(tuple(point.kg for point in weight.points))
    block["weekly_slope"] = _num(weight.weekly_slope)
    block["slope_low"] = _num(weight.low)
    block["slope_high"] = _num(weight.high)
    if weight.profile_note:
        block["note"] = "A profile date is the sync day, not a weigh-in day."
    return block


def _periods_block(periods: Sequence[NamedPeriod], rows: Sequence[DayRow]) -> dict[str, object]:
    items: list[object] = []
    for period in periods:
        before = sum(1 for row in rows if row.day <= period.end)
        after = sum(1 for row in rows if row.day > period.end)
        items.append(
            {
                "name": period.id,
                "end": period.end.isoformat(),
                "before": before,
                "after": after,
            }
        )
    return {"id": "periods", "items": items}


def _days(days: Sequence[date]) -> list[str]:
    return [item.isoformat() for item in days]


def _nums(values: Sequence[float]) -> list[float]:
    return [_num_required(item) for item in values]


def _optional_nums(values: Sequence[float | None]) -> list[float | None]:
    return [_num(item) for item in values]


def _num(value: float | None) -> float | None:
    if value is None:
        return None
    return _num_required(value)


def _num_required(value: float) -> float:
    return round(float(value), 6)
