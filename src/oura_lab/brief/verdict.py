"""Verdict mode, the one-line text, and the quiet-day rule.

The mode is ``recover``, ``push``, or ``hold``. The line is one English
sentence of at most 140 characters. It describes where the last night sits
relative to the person's baseline. It is not medical advice.

``strong_finding`` is the habit and lag clause. This part of the engine
always passes False. A later part supplies the real flag.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from oura_lab.brief.indices import Anomaly, Regime
from oura_lab.validate import VERDICT_LINE_MAX, VerdictMode

MetricName = Literal["hrv", "rhr_min", "temp", "readiness"]

_RECOVER_AT = 0.75
_PUSH_AT = -0.5
_DRIVER_Z = 1.0
_DEBT_AT = 0.75
_SIGNS: dict[MetricName, float] = {
    "hrv": -1.0,
    "rhr_min": 1.0,
    "temp": 1.0,
    "readiness": -1.0,
}
_ORDER: dict[str, int] = {
    "hrv": 0,
    "rhr_min": 1,
    "temp": 2,
    "readiness": 3,
    "debt": 4,
}


@dataclass(frozen=True, slots=True)
class _Driver:
    magnitude: float
    text: str
    cited: float
    order: int


@dataclass(frozen=True, slots=True)
class VerdictDecision:
    """The public verdict plus the numbers the line cites.

    ``cited`` holds the one-decimal figures that appear in ``line``, so a
    chat copy of the line stays grounded in the brief.
    """

    mode: VerdictMode
    line: str
    quiet: bool
    cited: tuple[float, ...]


def decide_verdict(
    *,
    fatigue: float,
    last_z: Mapping[str, float | None],
    debt3: float | None,
    last_anomalies: Sequence[Anomaly],
    regime: Regime | None,
    strong_finding: bool,
) -> VerdictDecision:
    """Choose the mode, the line, and whether the day is quiet.

    Args:
        fatigue: Fatigue index of the last valid night.
        last_z: Z-scores of that night for the four metrics.
        debt3: Three-day sleep debt of that night.
        last_anomalies: Anomalies on that night, adverse or not.
        regime: A CUSUM regime anywhere in the sample, or None.
        strong_finding: True when a later step found a strong habit or lag
            result. Pass False when that step has not run.

    Returns:
        The decision. ``quiet`` is true only for a hold with no anomaly, no
        regime, and no strong finding.
    """
    adverse = any(item.adv for item in last_anomalies)
    if fatigue >= _RECOVER_AT or adverse:
        mode: VerdictMode = "recover"
    elif fatigue <= _PUSH_AT:
        mode = "push"
    else:
        mode = "hold"
    drivers = _drivers(last_z, debt3)
    line, cited = _line(mode, drivers)
    quiet = mode == "hold" and not last_anomalies and regime is None and not strong_finding
    return VerdictDecision(mode=mode, line=line, quiet=quiet, cited=cited)


def _drivers(
    last_z: Mapping[str, float | None],
    debt3: float | None,
) -> list[_Driver]:
    found: list[_Driver] = []
    for metric, sign in _SIGNS.items():
        value = last_z.get(metric)
        if value is None:
            continue
        magnitude = sign * float(value)
        if magnitude > _DRIVER_Z:
            shown = _one_decimal(abs(float(value)))
            found.append(
                _Driver(
                    magnitude=magnitude,
                    text=_z_text(metric, shown),
                    cited=shown,
                    order=_ORDER[metric],
                )
            )
    if debt3 is not None and debt3 >= _DEBT_AT:
        shown_debt = _one_decimal(float(debt3))
        found.append(
            _Driver(
                magnitude=float(debt3),
                text=f"sleep debt of {shown_debt:.1f} h/day over 3 days",
                cited=shown_debt,
                order=_ORDER["debt"],
            )
        )
    found.sort(key=lambda item: (-item.magnitude, item.order))
    return found


def _z_text(metric: MetricName, shown: float) -> str:
    if metric == "hrv":
        return f"HRV {shown:.1f} deviations below your baseline"
    if metric == "rhr_min":
        return f"resting heart rate {shown:.1f} deviations above your baseline"
    if metric == "temp":
        return f"temperature {shown:.1f} deviations above your baseline"
    return f"readiness {shown:.1f} deviations below your baseline"


def _line(mode: VerdictMode, drivers: Sequence[_Driver]) -> tuple[str, tuple[float, ...]]:
    label = mode[:1].upper() + mode[1:]
    generic = f"{label}: your indicators are inside your baseline."
    for count in (2, 1):
        if len(drivers) < count:
            continue
        chosen = list(drivers[:count])
        text = f"{label}: {'; '.join(item.text for item in chosen)}."
        if len(text) <= VERDICT_LINE_MAX:
            return text, tuple(item.cited for item in chosen)
    return generic, ()


def _one_decimal(value: float) -> float:
    return float(f"{value:.1f}")
