"""Forecast fans for readiness, night HRV, and total sleep.

The EWMA fan picks an alpha by in-sample one-step error. The sleep fan uses
the mean of the same day type. Both report a leave-in or leave-one-out error
against a naive mean. The optional forecast log is a local CSV. It is never
written into the warehouse, and it is skipped when no path is configured.
"""

from __future__ import annotations

import csv
import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from oura_lab.brief.config import AnalyticsConfig
from oura_lab.brief.frame import BriefError, DayRow
from oura_lab.brief.indices import sample_sd

_ALPHAS = (0.2, 0.3, 0.4, 0.5, 0.6)
_Z80 = 1.2816
_MIN_EWMA = 6
_MIN_SLEEP_ERRORS = 3
_SLEEP_FLOOR = 0.5
_HORIZON = 3
EWMA_METHOD = "Exponential smoothing with an 80% interval from in-sample error"
SLEEP_METHOD = "Day-type mean with an 80% interval from leave-one-out error"
EWMA_LOG_METHOD = "ewma_selected_alpha"
SLEEP_LOG_METHOD = "day_type_mean"
_LOG_FIELDS = ("made_at", "target_day", "metric", "yhat", "method")


@dataclass(frozen=True, slots=True)
class FanPoint:
    """One future day of a forecast fan."""

    day: date
    yhat: float
    low: float
    high: float
    target_h: float | None = None
    p_goal: float | None = None


@dataclass(frozen=True, slots=True)
class EwmaFan:
    """An exponential-smoothing fan for one series."""

    metric: str
    n: int
    early: bool
    alpha: float
    mae: float
    mae_naive: float
    scale: float
    points: tuple[FanPoint, ...]


@dataclass(frozen=True, slots=True)
class SleepFan:
    """A day-type mean fan for total sleep."""

    n: int
    early: bool
    mae: float | None
    mae_naive: float | None
    scale: float
    points: tuple[FanPoint, ...]


@dataclass(frozen=True, slots=True)
class Forecasts:
    """The three fans. A missing fan means the series was too short."""

    n: int
    early: bool
    readiness: EwmaFan | None
    hrv: EwmaFan | None
    total_h: SleepFan | None


@dataclass(frozen=True, slots=True)
class _LogRow:
    made_at: str
    target_day: str
    metric: str
    yhat: str
    method: str


def build_forecasts(
    rows: Sequence[DayRow],
    analytics: AnalyticsConfig,
    *,
    early_below: int,
) -> Forecasts:
    """Forecast the next three calendar days after the last valid night.

    Args:
        rows: Valid nights, oldest first.
        analytics: Targets and the metric floors.
        early_below: ``n`` below this value is an early signal.

    Returns:
        The fans. Readiness and HRV are omitted when fewer than six
        non-missing values exist. Total sleep is omitted when no total exists.
    """
    n = len(rows)
    early = n < early_below
    origin = rows[-1].day if rows else None
    readiness = (
        None
        if origin is None
        else _ewma_fan(
            "readiness",
            [row.readiness for row in rows],
            origin,
            analytics.mad_floors.readiness,
            early_below,
        )
    )
    hrv = (
        None
        if origin is None
        else _ewma_fan(
            "hrv",
            [row.hrv for row in rows],
            origin,
            analytics.mad_floors.hrv,
            early_below,
        )
    )
    total = None if origin is None else _sleep_fan(rows, analytics, origin, early_below)
    return Forecasts(n=n, early=early, readiness=readiness, hrv=hrv, total_h=total)


def write_forecast_log(
    path: Path,
    forecasts: Forecasts,
    *,
    made_at: datetime,
    timezone: ZoneInfo,
) -> None:
    """Replace forecast rows for the same target day and metric.

    Args:
        path: CSV path outside the repository. The parent directory must exist.
        forecasts: Fans to append. Missing fans write nothing.
        made_at: Timestamp stored in the configured timezone.
        timezone: Zone used for ``made_at``.

    Raises:
        BriefError: When the log cannot be read or written. The path is not
            included in the message.
    """
    stamp = made_at.astimezone(timezone).isoformat()
    current = _read_log(path)
    for metric, fan in (
        ("readiness", forecasts.readiness),
        ("hrv", forecasts.hrv),
        ("total_h", forecasts.total_h),
    ):
        if fan is None:
            continue
        method = SLEEP_LOG_METHOD if metric == "total_h" else EWMA_LOG_METHOD
        for point in fan.points:
            key = (point.day.isoformat(), metric)
            current[key] = _LogRow(
                made_at=stamp,
                target_day=key[0],
                metric=metric,
                yhat=f"{point.yhat:.6f}",
                method=method,
            )
    ordered = [current[key] for key in sorted(current)]
    _write_log(path, ordered)


def _ewma_fan(
    metric: str,
    values: Sequence[float | None],
    origin: date,
    floor: float,
    early_below: int,
) -> EwmaFan | None:
    present = [float(item) for item in values if item is not None]
    if len(present) < _MIN_EWMA:
        return None
    alpha, level, scored = _select_alpha(present)
    scale = max(math.sqrt(sum(item * item for item in scored) / len(scored)), floor)
    mae = sum(abs(item) for item in scored) / len(scored)
    naive_errors = [
        abs(present[index] - _mean(present[:index])) for index in range(3, len(present))
    ]
    mae_naive = _mean(naive_errors)
    points: list[FanPoint] = []
    for step in range(_HORIZON):
        half = _Z80 * scale * math.sqrt(1.0 + step * alpha * alpha)
        points.append(
            FanPoint(
                day=origin + timedelta(days=step + 1),
                yhat=level,
                low=level - half,
                high=level + half,
            )
        )
    return EwmaFan(
        metric=metric,
        n=len(present),
        early=len(present) < early_below,
        alpha=alpha,
        mae=mae,
        mae_naive=mae_naive,
        scale=scale,
        points=tuple(points),
    )


def _select_alpha(values: Sequence[float]) -> tuple[float, float, list[float]]:
    best_alpha = _ALPHAS[0]
    best_sse = math.inf
    best_level = values[-1]
    best_scored: list[float] = []
    for alpha in _ALPHAS:
        errors, level = _one_step(values, alpha)
        scored = errors[2:] if len(errors) > 4 else list(errors)
        sse = sum(item * item for item in scored)
        if sse < best_sse:
            best_alpha = alpha
            best_sse = sse
            best_level = level
            best_scored = scored
    return best_alpha, best_level, best_scored


def _one_step(values: Sequence[float], alpha: float) -> tuple[list[float], float]:
    level = values[0]
    errors: list[float] = []
    for value in values[1:]:
        errors.append(value - level)
        level = alpha * value + (1.0 - alpha) * level
    return errors, level


def _sleep_fan(
    rows: Sequence[DayRow],
    analytics: AnalyticsConfig,
    origin: date,
    early_below: int,
) -> SleepFan | None:
    series = [(row.day, float(row.total_h)) for row in rows if row.total_h is not None]
    if not series:
        return None
    day_errors: list[float] = []
    naive_errors: list[float] = []
    for index, (day, value) in enumerate(series):
        same = [
            other
            for position, (other_day, other) in enumerate(series)
            if position != index and _weekend(other_day) == _weekend(day)
        ]
        if same:
            day_errors.append(value - _mean(same))
        else:
            others = [other for position, (_, other) in enumerate(series) if position != index]
            if others:
                day_errors.append(value - _mean(others))
        others = [other for position, (_, other) in enumerate(series) if position != index]
        if others:
            naive_errors.append(abs(value - _mean(others)))
    if len(day_errors) >= _MIN_SLEEP_ERRORS:
        scale = max(sample_sd(day_errors), _SLEEP_FLOOR)
    else:
        scale = _SLEEP_FLOOR
    points: list[FanPoint] = []
    values = [item[1] for item in series]
    for step in range(_HORIZON):
        day = origin + timedelta(days=step + 1)
        same = [value for historic, value in series if _weekend(historic) == _weekend(day)]
        center = _mean(same) if same else _mean(values)
        half = _Z80 * scale
        target = (
            analytics.weekend_sleep_target_hours
            if _weekend(day)
            else analytics.weekday_sleep_target_hours
        )
        points.append(
            FanPoint(
                day=day,
                yhat=center,
                low=center - half,
                high=center + half,
                target_h=target,
                p_goal=1.0 - _phi((target - center) / scale),
            )
        )
    mae = _mean([abs(item) for item in day_errors]) if day_errors else None
    mae_naive = _mean(naive_errors) if naive_errors else None
    return SleepFan(
        n=len(series),
        early=len(series) < early_below,
        mae=mae,
        mae_naive=mae_naive,
        scale=scale,
        points=tuple(points),
    )


def _weekend(day: date) -> bool:
    return day.weekday() >= 5


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def _phi(value: float) -> float:
    return 0.5 * (1.0 + math.erf(value / math.sqrt(2.0)))


def _read_log(path: Path) -> dict[tuple[str, str], _LogRow]:
    if not path.exists():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise BriefError("cannot read the forecast log") from None
    if text.strip() == "":
        return {}
    reader = csv.DictReader(text.splitlines())
    fieldnames = reader.fieldnames
    if fieldnames is None or tuple(fieldnames) != _LOG_FIELDS:
        raise BriefError("forecast log is not usable")
    found: dict[tuple[str, str], _LogRow] = {}
    for raw in reader:
        row = _log_row(raw)
        found[(row.target_day, row.metric)] = row
    return found


def _log_row(raw: dict[str, str | None]) -> _LogRow:
    values = [raw.get(name) for name in _LOG_FIELDS]
    if any(item is None or item.strip() == "" for item in values):
        raise BriefError("forecast log is not usable")
    texts = [str(item) for item in values]
    return _LogRow(
        made_at=texts[0],
        target_day=texts[1],
        metric=texts[2],
        yhat=texts[3],
        method=texts[4],
    )


def _write_log(path: Path, rows: Sequence[_LogRow]) -> None:
    lines = [",".join(_LOG_FIELDS)]
    for row in rows:
        lines.append(",".join((row.made_at, row.target_day, row.metric, row.yhat, row.method)))
    try:
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        raise BriefError("cannot write the forecast log") from None
