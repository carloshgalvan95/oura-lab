"""Candidate fingerprints, novelty, and cooldown.

A candidate is an observational result with ``n``. Fewer than 14 observations
are an early signal. Novelty comes from a private state file of fingerprints
already shown. The file is read and is not written here. A missing file means
nothing has been shown.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from oura_lab.brief.config import load_json_value
from oura_lab.brief.cycle import CycleContrast, CycleReadout
from oura_lab.brief.effects import HabitTest, LagCell
from oura_lab.brief.indices import Anomaly, Regime
from oura_lab.brief.weight import WeightReadout
from oura_lab.config import ConfigError

_MIN_SIDES = 4
_TOP = 4
_DEBT_MIN = 0.05
_COOLDOWN_DAYS = 5
_COOLDOWN_GROWTH = 3
_EARLY_FACTOR = 0.8
_STATE_KEYS = frozenset({"shown"})
_RECORD_KEYS = frozenset({"day", "n_ev", "run"})
_OUTCOME_LABELS = {
    "hrv": "HRV",
    "rhr_min": "resting heart rate",
    "temp": "temperature",
    "readiness": "readiness",
    "lat_min": "sleep latency",
    "night_h": "night sleep",
    "stress_high_min": "daytime stress",
}
_PREDICTOR_LABELS = {
    "steps": "steps",
    "active_min": "medium or high activity",
    "sed_min": "sedentary time",
    "stress_high_min": "daytime stress",
    "recovery_high_min": "daytime recovery",
    "stress_bal": "recovery minus stress",
    "nap_h": "nap hours",
    "bed_min": "bedtime",
}


@dataclass(frozen=True, slots=True)
class Shown:
    """One previously shown fingerprint."""

    day: date
    n_ev: int
    run: str


@dataclass(frozen=True, slots=True)
class Draft:
    """A candidate before novelty is applied."""

    fingerprint: str
    score: float
    n: int
    early: bool
    evidence: dict[str, object]
    summary: str


@dataclass(frozen=True, slots=True)
class Published:
    """A candidate in the public shape, plus the rank score."""

    fingerprint: str
    novelty: float
    evidence: dict[str, object]
    summary: str
    rank_score: float

    def as_dict(self) -> dict[str, object]:
        """Return the four public keys."""
        return {
            "fingerprint": self.fingerprint,
            "novelty": self.novelty,
            "evidence": self.evidence,
            "summary": self.summary,
        }


def load_shown(path: Path | None) -> dict[str, Shown]:
    """Load previously shown fingerprints.

    Args:
        path: Private JSON file. None, or a path that does not exist yet,
            means an empty history.

    Returns:
        Fingerprint to the last shown record.

    Raises:
        ConfigError: When the file exists but is not usable.
    """
    if path is None or not path.exists():
        return {}
    if not path.is_file():
        raise ConfigError("brief state file is missing")
    loaded = load_json_value(path, "brief state")
    if not isinstance(loaded, dict):
        raise ConfigError("brief state file must be a JSON object")
    mapping = {str(key): value for key, value in loaded.items()}
    extra = set(mapping) - _STATE_KEYS
    if extra:
        name = sorted(extra)[0]
        raise ConfigError(f"brief state file has unknown key '{name}'")
    raw_shown = mapping.get("shown", {})
    if not isinstance(raw_shown, dict):
        raise ConfigError("brief state shown must be a JSON object")
    found: dict[str, Shown] = {}
    for key, value in raw_shown.items():
        if not isinstance(key, str) or key.strip() == "":
            raise ConfigError("brief state fingerprints must be strings")
        found[key] = _shown_record(value)
    return found


def build_drafts(
    *,
    habits: Sequence[HabitTest],
    lags: Sequence[LagCell],
    anomalies: Sequence[Anomaly],
    last_index: int,
    regime: Regime | None,
    cumulative_h: float | None,
    last_day: date,
    valid_n: int,
    cycle: CycleReadout | None,
    weight: WeightReadout | None,
    early_below: int,
) -> tuple[Draft, ...]:
    """Collect the ranked sources before novelty.

    Args:
        habits: Habit tests, including ones that are not promoted.
        lags: Lag cells with a defined correlation.
        anomalies: Anomalies on the valid nights.
        last_index: Index of the last valid night.
        regime: Latest CUSUM regime, if one exists.
        cumulative_h: Cumulative sleep gap on the last valid night.
        last_day: Date of that night.
        valid_n: Number of valid nights.
        cycle: Cycle readout, or None when the config is absent.
        weight: Weight readout, or None when no series exists.
        early_below: ``n`` below this value is an early signal.

    Returns:
        Drafts. Habit and lag drafts are the top four with a positive score.
        A habit draft also needs at least four observations on each side.
    """
    drafts: list[Draft] = []
    habit_family = len(habits)
    promoted = [
        item for item in habits if item.n_with >= _MIN_SIDES and item.n_without >= _MIN_SIDES
    ]
    for habit in _top_habits(promoted):
        drafts.append(_habit_draft(habit, habit_family))
    lag_family = len(lags)
    for cell in _top_lags(lags):
        drafts.append(_lag_draft(cell, lag_family))
    for anomaly in anomalies:
        if anomaly.index == last_index:
            drafts.append(_anomaly_draft(anomaly, valid_n, early_below))
    if regime is not None:
        drafts.append(_regime_draft(regime, valid_n, early_below))
    if cumulative_h is not None and abs(cumulative_h) >= _DEBT_MIN:
        drafts.append(_debt_draft(cumulative_h, last_day, valid_n, early_below))
    if cycle is not None:
        for contrast in cycle.contrasts:
            if contrast.offered:
                drafts.append(_cycle_draft(contrast))
    if weight is not None and weight.weekly_slope is not None:
        drafts.append(_weight_draft(weight))
    return tuple(drafts)


def rank_candidates(
    drafts: Sequence[Draft],
    shown: Mapping[str, Shown],
    *,
    today: date,
    run_key: str,
) -> tuple[Published, ...]:
    """Apply novelty and sort by rank score.

    Args:
        drafts: Candidates before novelty.
        shown: Previously shown fingerprints.
        today: Local date of this run.
        run_key: ``{last valid day}|{slot}``. The same key keeps novelty at 1.

    Returns:
        Published candidates, highest rank score first. Ties use the
        fingerprint.
    """
    ranked: list[Published] = []
    for draft in drafts:
        novelty = novelty_of(draft.fingerprint, draft.n, shown, today=today, run_key=run_key)
        factor = _EARLY_FACTOR if draft.early else 1.0
        ranked.append(
            Published(
                fingerprint=draft.fingerprint,
                novelty=novelty,
                evidence=draft.evidence,
                summary=draft.summary,
                rank_score=draft.score * novelty * factor,
            )
        )
    ranked.sort(key=lambda item: (-item.rank_score, item.fingerprint))
    return tuple(ranked)


def novelty_of(
    fingerprint: str,
    n: int,
    shown: Mapping[str, Shown],
    *,
    today: date,
    run_key: str,
) -> float:
    """Return 1, 0, or 0.7 for one fingerprint.

    Args:
        fingerprint: Candidate id.
        n: Current evidence count.
        shown: Previously shown fingerprints.
        today: Local date of this run.
        run_key: Run id. A repeat of the same run stays at 1.

    Returns:
        1 when the fingerprint is new or belongs to this run, 0 when it was
        shown fewer than five days ago and ``n`` grew by fewer than three,
        otherwise 0.7.
    """
    record = shown.get(fingerprint)
    if record is None or record.run == run_key:
        return 1.0
    age = (today - record.day).days
    if age < _COOLDOWN_DAYS and n - record.n_ev < _COOLDOWN_GROWTH:
        return 0.0
    return 0.7


def _top_habits(items: Sequence[HabitTest]) -> list[HabitTest]:
    ordered = sorted(items, key=lambda item: item.score, reverse=True)
    return [item for item in ordered if item.score > 0.0][:_TOP]


def _top_lags(items: Sequence[LagCell]) -> list[LagCell]:
    ordered = sorted(items, key=lambda item: item.score, reverse=True)
    return [item for item in ordered if item.score > 0.0][:_TOP]


def _habit_draft(item: HabitTest, family: int) -> Draft:
    shown_g = _round(item.g, 2)
    evidence: dict[str, object] = {
        "n": item.n,
        "g": shown_g,
        "ci_low": _round(item.low, 2),
        "ci_high": _round(item.high, 2),
        "p": _round(item.p, 4),
        "q": _round(item.q, 4),
        "early": item.early,
        "tests": family,
    }
    label = _OUTCOME_LABELS.get(item.outcome, item.outcome)
    text = f"Difference of {shown_g:.2f} in {label} with the habit {item.exposure} (n={item.n})."
    return Draft(
        fingerprint=f"effect:{item.exposure}:{item.outcome}",
        score=item.score,
        n=item.n,
        early=item.early,
        evidence=evidence,
        summary=_with_early(text, item.early),
    )


def _lag_draft(item: LagCell, family: int) -> Draft:
    shown = _round(item.rho, 2)
    evidence: dict[str, object] = {
        "n": item.n,
        "rho": shown,
        "p": _round(item.p, 4),
        "q": _round(item.q, 4),
        "early": item.early,
        "tests": family,
    }
    predictor = _PREDICTOR_LABELS.get(item.predictor, item.predictor)
    outcome = _OUTCOME_LABELS.get(item.outcome, item.outcome)
    text = (
        f"Rank correlation of {predictor} with {outcome} at lag {item.lag} "
        f"is {shown:.2f} (n={item.n})."
    )
    return Draft(
        fingerprint=f"lag:{item.predictor}:{item.outcome}:{item.lag}",
        score=item.score,
        n=item.n,
        early=item.early,
        evidence=evidence,
        summary=_with_early(text, item.early),
    )


def _anomaly_draft(item: Anomaly, valid_n: int, early_below: int) -> Draft:
    shown = _round(item.z, 1)
    early = valid_n < early_below
    side = "above" if item.z > 0 else "below"
    label = _OUTCOME_LABELS.get(item.metric, item.metric)
    evidence: dict[str, object] = {"n": valid_n, "z": shown, "early": early}
    text = f"{label} is {shown:.1f} deviations {side} your baseline (n={valid_n})."
    return Draft(
        fingerprint=f"anomaly:{item.metric}:{item.day.isoformat()}",
        score=abs(item.z) * 3.0,
        n=valid_n,
        early=early,
        evidence=evidence,
        summary=_with_early(text, early),
    )


def _regime_draft(regime: Regime, valid_n: int, early_below: int) -> Draft:
    early = valid_n < early_below
    evidence: dict[str, object] = {"n": valid_n, "early": early, "direction": regime.direction}
    text = f"A fatigue regime shifted {regime.direction} (n={valid_n})."
    return Draft(
        fingerprint=f"regime:{regime.day.isoformat()}",
        score=5.0,
        n=valid_n,
        early=early,
        evidence=evidence,
        summary=_with_early(text, early),
    )


def _debt_draft(cumulative_h: float, last_day: date, valid_n: int, early_below: int) -> Draft:
    shown = _round(cumulative_h, 1)
    early = valid_n < early_below
    evidence: dict[str, object] = {"n": valid_n, "cumulative_h": shown, "early": early}
    text = f"The cumulative sleep gap is {shown:.1f} h (n={valid_n})."
    return Draft(
        fingerprint=f"debt:{last_day.isoformat()}",
        score=abs(cumulative_h) / 3.0,
        n=valid_n,
        early=early,
        evidence=evidence,
        summary=_with_early(text, early),
    )


def _cycle_draft(contrast: CycleContrast) -> Draft:
    shown = _round(contrast.diff, 2)
    evidence: dict[str, object] = {
        "n": contrast.n,
        "effect": shown,
        "early": True,
    }
    label = _OUTCOME_LABELS.get(contrast.outcome, contrast.outcome)
    text = f"A configured cycle contrast for {label} is {shown:.2f} (n={contrast.n})."
    return Draft(
        fingerprint=f"cycle:{contrast.outcome}",
        score=abs(contrast.diff) * 2.0,
        n=contrast.n,
        early=True,
        evidence=evidence,
        summary=_with_early(text, True),
    )


def _weight_draft(weight: WeightReadout) -> Draft:
    slope = 0.0 if weight.weekly_slope is None else weight.weekly_slope
    shown = _round(slope, 2)
    evidence: dict[str, object] = {
        "n": weight.n,
        "weekly_slope": shown,
        "early": weight.early,
    }
    text = f"The weekly weight slope is {shown:.2f} kg (n={weight.n})."
    return Draft(
        fingerprint=f"weight:{weight.n}",
        score=1.5,
        n=weight.n,
        early=weight.early,
        evidence=evidence,
        summary=_with_early(text, weight.early),
    )


def _shown_record(value: object) -> Shown:
    if not isinstance(value, dict):
        raise ConfigError("brief state record must be a JSON object")
    mapping = {str(key): item for key, item in value.items()}
    extra = set(mapping) - _RECORD_KEYS
    if extra:
        name = sorted(extra)[0]
        raise ConfigError(f"brief state record has unknown key '{name}'")
    if "day" not in mapping or "n_ev" not in mapping or "run" not in mapping:
        raise ConfigError("brief state record needs day, n_ev, and run")
    day = mapping["day"]
    if not isinstance(day, str):
        raise ConfigError("brief state day must be a date string")
    try:
        parsed = date.fromisoformat(day)
    except ValueError:
        raise ConfigError("brief state day must be a date string") from None
    n_ev = mapping["n_ev"]
    if isinstance(n_ev, bool) or not isinstance(n_ev, int) or n_ev < 0:
        raise ConfigError("brief state n_ev must be a non-negative integer")
    run = mapping["run"]
    if not isinstance(run, str) or run.strip() == "":
        raise ConfigError("brief state run must be a string")
    return Shown(day=parsed, n_ev=n_ev, run=run)


def _with_early(text: str, early: bool) -> str:
    if early:
        return text + " Early signal."
    return text


def _round(value: float, digits: int) -> float:
    return float(f"{value:.{digits}f}")
