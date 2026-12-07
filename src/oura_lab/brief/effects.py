"""Habit contrasts and lagged Spearman correlations.

Habit effect sizes use Hedges' g with the pooled standard deviation floored
at half the metric floor. The interval is a bootstrap percentile interval, and
the p-value is a two-sided permutation test of the difference of means. This
is not the normal interval from ``stats.hedges_g``.

Lag cells use ``stats.spearman``. Benjamini-Hochberg q-values are computed
here because ``stats.benjamini_hochberg`` returns a rejection mask. One family
is the habit tests. The other is the lag cells. Language around the results
stays observational.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import duckdb

from oura_lab.brief.config import AnalyticsConfig, MadFloors
from oura_lab.brief.frame import BriefError, DayRow
from oura_lab.stats import spearman

_PERMUTATIONS = 1500
_BOOTSTRAPS = 500
FOREST_CI_LEVEL = 0.90
FOREST_CI_LOW_FRACTION = (1.0 - FOREST_CI_LEVEL) / 2.0
FOREST_CI_HIGH_FRACTION = 1.0 - (1.0 - FOREST_CI_LEVEL) / 2.0
_SEED = 11
_LAG_SEED = 7
_LAG_PERMUTATIONS = 1000
_MIN_TEST = 3
_MIN_LAG_PAIRS = 7
_MIN_STEP_DAYS = 6
_Q = 0.2
_STRONG_P = 0.01
_STRONG_N = 8
_EXPOSURE_OFFSET = timedelta(hours=6)
_OUTCOMES = (
    "hrv",
    "rhr_min",
    "temp",
    "readiness",
    "lat_min",
    "night_h",
    "stress_high_min",
)
_LAG_PREDICTORS = (
    "steps",
    "active_min",
    "sed_min",
    "stress_high_min",
    "recovery_high_min",
    "stress_bal",
    "nap_h",
)
_TAG_COLUMNS = ("id", "tag_type_code", "custom_name", "comment", "start_time", "start_day")


@dataclass(frozen=True, slots=True)
class TagRow:
    """One tag exposure. The code is not published."""

    code: str
    start: datetime
    comment: str | None


@dataclass(frozen=True, slots=True)
class HabitTest:
    """One two-group contrast. ``g`` is mean(with) minus mean(without)."""

    exposure: str
    outcome: str
    n_with: int
    n_without: int
    g: float
    low: float
    high: float
    p: float
    q: float
    early: bool

    @property
    def n(self) -> int:
        """Return the number of observations in both groups."""
        return self.n_with + self.n_without

    @property
    def strong(self) -> bool:
        """Return True when the result meets the quiet-day bar."""
        return _strong(self.p, self.q, self.n)

    @property
    def score(self) -> float:
        """Return the candidate score."""
        return min(abs(self.g), 2.0) * math.sqrt(min(self.n_with, self.n_without))


@dataclass(frozen=True, slots=True)
class LagCell:
    """One lagged rank correlation."""

    predictor: str
    outcome: str
    lag: int
    n: int
    rho: float
    p: float
    q: float
    early: bool

    @property
    def strong(self) -> bool:
        """Return True when the result meets the quiet-day bar."""
        return _strong(self.p, self.q, self.n)

    @property
    def score(self) -> float:
        """Return the candidate score."""
        return abs(self.rho) * math.sqrt(self.n)


def load_tags(connection: duckdb.DuckDBPyConnection, timezone: ZoneInfo) -> tuple[TagRow, ...]:
    """Read habit tags. A missing table yields no tags.

    Args:
        connection: An open DuckDB connection. Only tag columns are read.
        timezone: Zone for ``start_time``.

    Returns:
        Tags that have a code and a start time.

    Raises:
        BriefError: When a stored timestamp has an unexpected type.
    """
    rows = _fetch_tags(connection)
    if rows is None:
        return ()
    found: list[TagRow] = []
    for row in rows:
        code = row.get("tag_type_code")
        if not isinstance(code, str) or code.strip() == "":
            continue
        start = _timestamp(row.get("start_time"), timezone)
        if start is None:
            continue
        comment = row.get("comment")
        text = comment.strip() if isinstance(comment, str) and comment.strip() else None
        found.append(TagRow(code=code.strip(), start=start, comment=text))
    return tuple(found)


def habit_tests(
    rows: Sequence[DayRow],
    tags: Sequence[TagRow],
    analytics: AnalyticsConfig,
    *,
    early_below: int,
) -> tuple[HabitTest, ...]:
    """Test each exposure against each outcome.

    Args:
        rows: The daily frame, oldest first.
        tags: Tag events. Sensitive codes stay inside the private label.
        analytics: Names, floors, and the late-window cutoff.
        early_below: ``n`` below this value is an early signal.

    Returns:
        One test per exposure and outcome that has at least three values on
        each side. q-values cover this family.
    """
    exposures = _exposures(rows, tags, analytics)
    by_day = {row.day: row for row in rows}
    floors = analytics.mad_floors
    drafts: list[_HabitDraft] = []
    for name in sorted(exposures):
        days = exposures[name]
        for outcome in _OUTCOMES:
            grouped = _split(rows, by_day, days, outcome)
            if grouped is None:
                continue
            left, right = grouped
            draft = _draft_habit(name, outcome, left, right, floors, early_below)
            if draft is not None:
                drafts.append(draft)
    return tuple(_finish_habits(drafts))


def lag_tests(rows: Sequence[DayRow], *, early_below: int) -> tuple[LagCell, ...]:
    """Build the lagged rank matrix.

    Args:
        rows: The daily frame, oldest first.
        early_below: ``n`` below this value is an early signal on the cell.

    Returns:
        Cells with a defined coefficient and p-value. q-values cover this
        family. Bedtime is paired at lag 0 and is not paired with stress.
    """
    by_day = {row.day: row for row in rows}
    drafts: list[_LagDraft] = []
    for predictor in _LAG_PREDICTORS:
        for lag in (1, 2):
            for outcome in _OUTCOMES:
                draft = _lag_draft(rows, by_day, predictor, outcome, lag, early_below)
                if draft is not None:
                    drafts.append(draft)
    for outcome in _OUTCOMES:
        if outcome == "stress_high_min":
            continue
        draft = _lag_draft(rows, by_day, "bed_min", outcome, 0, early_below)
        if draft is not None:
            drafts.append(draft)
    return tuple(_finish_lags(drafts))


def adjusted_q(pvalues: Sequence[float | None]) -> list[float | None]:
    """Return Benjamini-Hochberg q-values in input order.

    ``q_i = min(1, min over k >= i of p_(k) * m / k)`` on the ascending
    p-values. A missing p-value stays missing and is not part of ``m``.

    Args:
        pvalues: P-values in ``[0, 1]``, or None.

    Returns:
        One q-value per input.
    """
    present: list[tuple[int, float]] = []
    for index, value in enumerate(pvalues):
        if value is None:
            continue
        present.append((index, value))
    result: list[float | None] = [None] * len(pvalues)
    count = len(present)
    if count == 0:
        return result
    present.sort(key=lambda item: (item[1], item[0]))
    running = 1.0
    adjusted = [0.0] * count
    for rank in range(count, 0, -1):
        raw = present[rank - 1][1] * count / rank
        running = min(running, raw)
        adjusted[rank - 1] = min(1.0, running)
    for position, (index, _) in enumerate(present):
        result[index] = adjusted[position]
    return result


@dataclass(frozen=True, slots=True)
class _HabitDraft:
    exposure: str
    outcome: str
    n_with: int
    n_without: int
    g: float
    low: float
    high: float
    p: float
    early: bool


@dataclass(frozen=True, slots=True)
class _LagDraft:
    predictor: str
    outcome: str
    lag: int
    n: int
    rho: float
    p: float
    early: bool


def _exposures(
    rows: Sequence[DayRow],
    tags: Sequence[TagRow],
    analytics: AnalyticsConfig,
) -> dict[str, set[date]]:
    complete = {row.day for row in rows if row.complete}
    found: dict[str, set[date]] = {}

    def add(name: str, day: date) -> None:
        if day in complete:
            found.setdefault(name, set()).add(day)

    sensitive = set(analytics.sensitive_tag_codes)
    late_codes = set(analytics.late_window_codes)
    for tag in tags:
        exposure_day = (tag.start - _EXPOSURE_OFFSET).date()
        if tag.code in sensitive:
            add("Private habit", exposure_day)
            continue
        label = _display_name(tag.code, analytics.tag_names)
        if label is None:
            continue
        add(label, exposure_day)
        if tag.code in late_codes and tag.start.hour >= analytics.late_habit_hour:
            add(f"Late {label}", exposure_day)
    for row in rows:
        if not row.complete:
            continue
        if row.nap_h > 0.1:
            add("Any nap", row.day)
        if any(
            nap.start_h >= analytics.late_habit_hour or nap.hours > analytics.long_nap_hours
            for nap in row.naps
        ):
            add("Late or long nap", row.day)
    step_days = [row for row in rows if row.complete and row.steps is not None]
    if len(step_days) >= _MIN_STEP_DAYS:
        midpoint = _median([float(row.steps) for row in step_days if row.steps is not None])
        for row in step_days:
            if row.steps is not None and float(row.steps) > midpoint:
                add("Steps above your median", row.day)
    return found


def _display_name(code: str, names: Mapping[str, str]) -> str | None:
    if code in names:
        return names[code]
    if code.startswith("tag_generic_"):
        return _title(code.removeprefix("tag_generic_"))
    if code.startswith("tag_"):
        return _title(code.removeprefix("tag_"))
    return None


def _title(suffix: str) -> str | None:
    parts = [part for part in suffix.split("_") if part]
    if not parts:
        return None
    return " ".join(part[:1].upper() + part[1:] for part in parts)


def _split(
    rows: Sequence[DayRow],
    by_day: Mapping[date, DayRow],
    exposed: set[date],
    outcome: str,
) -> tuple[list[float], list[float]] | None:
    left: list[float] = []
    right: list[float] = []
    for row in rows:
        if not row.complete:
            continue
        value = _outcome(row, by_day, outcome)
        if value is None:
            continue
        if row.day in exposed:
            left.append(value)
        else:
            right.append(value)
    if len(left) < _MIN_TEST or len(right) < _MIN_TEST:
        return None
    return left, right


def _outcome(row: DayRow, by_day: Mapping[date, DayRow], outcome: str) -> float | None:
    if outcome == "stress_high_min":
        return row.stress_high_min
    target = by_day.get(row.day + timedelta(days=1))
    if target is None or not target.valid:
        return None
    value = getattr(target, outcome)
    if value is None:
        return None
    return float(value)


def _draft_habit(
    name: str,
    outcome: str,
    left: Sequence[float],
    right: Sequence[float],
    floors: MadFloors,
    early_below: int,
) -> _HabitDraft | None:
    floor = 0.5 * float(getattr(floors, outcome))
    effect = _hedges(left, right, floor)
    if effect is None:
        return None
    low, high = _bootstrap(left, right, floor)
    n = len(left) + len(right)
    return _HabitDraft(
        exposure=name,
        outcome=outcome,
        n_with=len(left),
        n_without=len(right),
        g=effect,
        low=low,
        high=high,
        p=_permutation_p(left, right),
        early=n < early_below,
    )


def _hedges(left: Sequence[float], right: Sequence[float], floor_sd: float) -> float | None:
    n_a = len(left)
    n_b = len(right)
    if n_a < 2 or n_b < 2:
        return None
    df = n_a + n_b - 2
    pooled_sum = (n_a - 1) * _variance(left) + (n_b - 1) * _variance(right)
    pooled = math.sqrt(pooled_sum / df) if pooled_sum > 0.0 else 0.0
    pooled = max(pooled, floor_sd)
    if pooled <= 0.0:
        return None
    d = (_mean(left) - _mean(right)) / pooled
    correction = 1.0 - 3.0 / (4.0 * df - 1.0)
    return correction * d


def _permutation_p(left: Sequence[float], right: Sequence[float]) -> float:
    observed = abs(_mean(left) - _mean(right))
    pooled = list(left) + list(right)
    n_a = len(left)
    generator = random.Random(_SEED)
    count = 0
    for _ in range(_PERMUTATIONS):
        generator.shuffle(pooled)
        diff = abs(_mean(pooled[:n_a]) - _mean(pooled[n_a:]))
        if diff + 1e-12 >= observed:
            count += 1
    return (count + 1) / (_PERMUTATIONS + 1)


def _bootstrap(
    left: Sequence[float],
    right: Sequence[float],
    floor_sd: float,
) -> tuple[float, float]:
    generator = random.Random(_SEED)
    n_a = len(left)
    n_b = len(right)
    samples: list[float] = []
    for _ in range(_BOOTSTRAPS):
        drawn_a = [left[generator.randrange(n_a)] for _ in range(n_a)]
        drawn_b = [right[generator.randrange(n_b)] for _ in range(n_b)]
        effect = _hedges(drawn_a, drawn_b, floor_sd)
        if effect is not None:
            samples.append(effect)
    samples.sort()
    return (
        _percentile(samples, FOREST_CI_LOW_FRACTION),
        _percentile(samples, FOREST_CI_HIGH_FRACTION),
    )


def _lag_draft(
    rows: Sequence[DayRow],
    by_day: Mapping[date, DayRow],
    predictor: str,
    outcome: str,
    lag: int,
    early_below: int,
) -> _LagDraft | None:
    xs: list[float] = []
    ys: list[float] = []
    for row in rows:
        pair = _lag_pair(row, by_day, predictor, outcome, lag)
        if pair is None:
            continue
        xs.append(pair[0])
        ys.append(pair[1])
    if len(xs) < _MIN_LAG_PAIRS:
        return None
    result = spearman(xs, ys, seed=_LAG_SEED, n_perm=_LAG_PERMUTATIONS)
    if result.coefficient is None or result.p_value is None:
        return None
    return _LagDraft(
        predictor=predictor,
        outcome=outcome,
        lag=lag,
        n=result.n,
        rho=result.coefficient,
        p=result.p_value,
        early=result.n < early_below,
    )


def _lag_pair(
    row: DayRow,
    by_day: Mapping[date, DayRow],
    predictor: str,
    outcome: str,
    lag: int,
) -> tuple[float, float] | None:
    if lag == 0:
        if not row.valid:
            return None
        target = row
    else:
        if not row.complete:
            return None
        found = by_day.get(row.day + timedelta(days=lag))
        if found is None:
            return None
        if outcome == "stress_high_min":
            if not found.complete:
                return None
        elif not found.valid:
            return None
        target = found
    raw_x = getattr(row, predictor)
    raw_y = getattr(target, outcome)
    if raw_x is None or raw_y is None:
        return None
    return float(raw_x), float(raw_y)


def _finish_habits(drafts: Sequence[_HabitDraft]) -> list[HabitTest]:
    qvalues = adjusted_q([item.p for item in drafts])
    finished: list[HabitTest] = []
    for item, q_value in zip(drafts, qvalues, strict=True):
        finished.append(
            HabitTest(
                exposure=item.exposure,
                outcome=item.outcome,
                n_with=item.n_with,
                n_without=item.n_without,
                g=item.g,
                low=item.low,
                high=item.high,
                p=item.p,
                q=1.0 if q_value is None else q_value,
                early=item.early,
            )
        )
    return finished


def _finish_lags(drafts: Sequence[_LagDraft]) -> list[LagCell]:
    qvalues = adjusted_q([item.p for item in drafts])
    finished: list[LagCell] = []
    for item, q_value in zip(drafts, qvalues, strict=True):
        finished.append(
            LagCell(
                predictor=item.predictor,
                outcome=item.outcome,
                lag=item.lag,
                n=item.n,
                rho=item.rho,
                p=item.p,
                q=1.0 if q_value is None else q_value,
                early=item.early,
            )
        )
    return finished


def _strong(p_value: float, q_value: float, n: int) -> bool:
    return q_value < _Q or (p_value < _STRONG_P and n >= _STRONG_N)


def _fetch_tags(connection: duckdb.DuckDBPyConnection) -> list[dict[str, object]] | None:
    probe = connection.execute(
        """
        SELECT COUNT(*) FROM information_schema.tables
        WHERE table_name = 'enhanced_tag'
        """
    )
    found = probe.fetchone()
    if found is None or int(found[0]) == 0:
        return None
    quoted = ", ".join(f'"{name}"' for name in _TAG_COLUMNS)
    cursor = connection.execute(f'SELECT {quoted} FROM "enhanced_tag" ORDER BY "id"')
    rows: list[dict[str, object]] = []
    for raw in cursor.fetchall():
        rows.append({_TAG_COLUMNS[index]: raw[index] for index in range(len(_TAG_COLUMNS))})
    return rows


def _timestamp(value: object, timezone: ZoneInfo) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        text = value.strip()
        if text == "":
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            raise BriefError("column start_time is not a valid timestamp") from None
    else:
        raise BriefError("column start_time is not a valid timestamp")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone)
    return parsed.astimezone(timezone)


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def _variance(values: Sequence[float]) -> float:
    center = _mean(values)
    return sum((item - center) ** 2 for item in values) / (len(values) - 1)


def _median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _percentile(ordered: Sequence[float], fraction: float) -> float:
    if not ordered:
        return 0.0
    position = fraction * (len(ordered) - 1)
    low = math.floor(position)
    high = math.ceil(position)
    if low == high:
        return ordered[low]
    weight = position - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight
