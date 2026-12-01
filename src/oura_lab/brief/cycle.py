"""Optional scheduled-cycle contrast.

Event times come from matching tags when any exist. Otherwise they come from
the configured weekday and hour. The chart stores mean z-scores by amount and
phase. Summaries talk about a configured cycle only.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from oura_lab.brief.config import ScheduledCycle
from oura_lab.brief.effects import TagRow
from oura_lab.brief.frame import DayRow
from oura_lab.brief.indices import Indices

_OUTCOMES = ("hrv", "rhr_min", "temp", "readiness")
_CONTRAST = 0.4


@dataclass(frozen=True, slots=True)
class PhaseMean:
    """Mean z-score for one outcome, amount, and phase."""

    outcome: str
    amount: float | None
    phase: int
    mean_z: float
    n: int


@dataclass(frozen=True, slots=True)
class CycleContrast:
    """Phases 0-1 compared with phases 2-6 for one outcome."""

    outcome: str
    diff: float
    n_early: int
    n_rest: int
    mean_early: float
    mean_rest: float

    @property
    def n(self) -> int:
        """Return the number of nights in the contrast."""
        return self.n_early + self.n_rest

    @property
    def offered(self) -> bool:
        """Return True when the contrast is large enough to rank."""
        return abs(self.diff) >= _CONTRAST and self.n_early >= 3 and self.n_rest >= 3


@dataclass(frozen=True, slots=True)
class CycleReadout:
    """The cycle chart contents. ``n`` is the valid-night count."""

    n: int
    means: tuple[PhaseMean, ...]
    contrasts: tuple[CycleContrast, ...]


def read_cycle(
    rows: Sequence[DayRow],
    indices: Indices,
    cycle: ScheduledCycle,
    tags: Sequence[TagRow],
    timezone: ZoneInfo,
) -> CycleReadout:
    """Score z-scores by phase of a configured cycle.

    Args:
        rows: Valid nights, oldest first, aligned with ``indices``.
        indices: Z-scores for those nights.
        cycle: Private schedule and amount steps.
        tags: Tag events. A matching tag replaces the assumed schedule.
        timezone: Zone for an assumed event.

    Returns:
        Means and the phase contrasts. The caller omits the chart when this
        config is absent.
    """
    events = _events(rows, cycle, tags, timezone)
    series = _z_series(indices)
    buckets: dict[tuple[str, float | None, int], list[float]] = {}
    contrast_values: dict[str, list[tuple[int, float]]] = {name: [] for name in _OUTCOMES}
    for index, row in enumerate(rows):
        wake = _wake(row, cycle.hour, timezone)
        placed = _phase(wake, events)
        if placed is None:
            continue
        phase, amount = placed
        for outcome in _OUTCOMES:
            value = series[outcome][index]
            if value is None:
                continue
            key = (outcome, amount, phase)
            buckets.setdefault(key, []).append(value)
            contrast_values[outcome].append((phase, value))
    means = tuple(
        PhaseMean(
            outcome=outcome,
            amount=amount,
            phase=phase,
            mean_z=_mean(values),
            n=len(values),
        )
        for (outcome, amount, phase), values in sorted(
            buckets.items(),
            key=lambda item: (item[0][0], item[0][2], _amount_key(item[0][1])),
        )
    )
    contrasts = tuple(
        item
        for item in (_contrast(outcome, pairs) for outcome, pairs in contrast_values.items())
        if item is not None
    )
    return CycleReadout(n=len(rows), means=means, contrasts=contrasts)


def _events(
    rows: Sequence[DayRow],
    cycle: ScheduledCycle,
    tags: Sequence[TagRow],
    timezone: ZoneInfo,
) -> tuple[tuple[datetime, float | None], ...]:
    matched = [tag for tag in tags if _matches(tag, cycle)]
    if matched:
        return tuple((tag.start, _amount(cycle, tag.start.date())) for tag in matched)
    if not rows:
        return ()
    start = rows[0].day
    end = rows[-1].day
    if cycle.steps:
        start = min(start, min(step.start for step in cycle.steps))
    events: list[tuple[datetime, float | None]] = []
    day = start
    while day <= end:
        if day.weekday() == cycle.weekday:
            moment = datetime(day.year, day.month, day.day, cycle.hour, 0, tzinfo=timezone)
            events.append((moment, _amount(cycle, day)))
        day += timedelta(days=1)
    return tuple(events)


def _matches(tag: TagRow, cycle: ScheduledCycle) -> bool:
    if cycle.tag_code is not None and tag.code == cycle.tag_code:
        return True
    if cycle.comment_pattern is not None and tag.comment is not None:
        return cycle.comment_pattern.casefold() in tag.comment.casefold()
    return False


def _amount(cycle: ScheduledCycle, day: date) -> float | None:
    chosen: float | None = None
    chosen_start: date | None = None
    for step in cycle.steps:
        if step.start <= day and (chosen_start is None or step.start >= chosen_start):
            chosen = step.amount
            chosen_start = step.start
    return chosen


def _wake(row: DayRow, hour: int, timezone: ZoneInfo) -> datetime:
    if row.bedtime_end is not None:
        return row.bedtime_end
    return datetime(row.day.year, row.day.month, row.day.day, hour, 0, tzinfo=timezone)


def _phase(
    wake: datetime,
    events: Sequence[tuple[datetime, float | None]],
) -> tuple[int, float | None] | None:
    prior = [event for event in events if event[0] <= wake]
    if not prior:
        return None
    moment, amount = max(prior, key=lambda item: item[0])
    phase = (wake.date() - moment.date()).days
    if phase < 0 or phase > 6:
        return None
    return phase, amount


def _z_series(indices: Indices) -> dict[str, Sequence[float | None]]:
    return {
        "hrv": indices.hrv_z,
        "rhr_min": indices.rhr_z,
        "temp": indices.temp_z,
        "readiness": indices.readiness_z,
    }


def _contrast(outcome: str, pairs: Sequence[tuple[int, float]]) -> CycleContrast | None:
    early = [value for phase, value in pairs if phase <= 1]
    rest = [value for phase, value in pairs if phase >= 2]
    if len(early) < 3 or len(rest) < 3:
        return None
    mean_early = _mean(early)
    mean_rest = _mean(rest)
    return CycleContrast(
        outcome=outcome,
        diff=mean_early - mean_rest,
        n_early=len(early),
        n_rest=len(rest),
        mean_early=mean_early,
        mean_rest=mean_rest,
    )


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def _amount_key(amount: float | None) -> tuple[int, float]:
    if amount is None:
        return (1, 0.0)
    return (0, amount)
