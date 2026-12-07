"""Synthetic tests for optional snapshot helpers."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from tests.test_brief import _brief_env, flat_days

from oura_lab.brief import generate_brief, load_analytics
from oura_lab.brief.derived import (
    BASE_BAND_MIN_PRESENT,
    aligned_ewma,
    base_band,
    cumulative_sum,
    day_mode,
    endpoint_regime,
    series_modes,
    stacked_total,
    theil_sen_anchor,
    weekday_mean_and_n,
    window_dates,
)
from oura_lab.brief.effects import (
    FOREST_CI_HIGH_FRACTION,
    FOREST_CI_LEVEL,
    FOREST_CI_LOW_FRACTION,
)
from oura_lab.brief.frame import BriefError
from oura_lab.brief.verdict import PUSH_AT, RECOVER_AT
from oura_lab.brief.weight import (
    WEIGHT_CI_HIGH_FRACTION,
    WEIGHT_CI_LEVEL,
    WEIGHT_CI_LOW_FRACTION,
)
from oura_lab.validate import EARLY_BELOW

_SEEDED_BRIEF_SHA256 = "99840aaab903f9349e6f2626fba94aebc1693ea9d7fc0918fde2d3bfd76f4517"


def test_interval_levels_match_the_percentile_pairs() -> None:
    """The named levels are the percentile pairs the engine already uses."""
    assert FOREST_CI_LOW_FRACTION == (1.0 - FOREST_CI_LEVEL) / 2.0
    assert FOREST_CI_HIGH_FRACTION == 1.0 - (1.0 - FOREST_CI_LEVEL) / 2.0
    assert WEIGHT_CI_LOW_FRACTION == (1.0 - WEIGHT_CI_LEVEL) / 2.0
    assert WEIGHT_CI_HIGH_FRACTION == 1.0 - (1.0 - WEIGHT_CI_LEVEL) / 2.0
    assert FOREST_CI_LOW_FRACTION == pytest.approx(0.05)
    assert FOREST_CI_HIGH_FRACTION == pytest.approx(0.95)
    assert WEIGHT_CI_LOW_FRACTION == pytest.approx(0.10)
    assert WEIGHT_CI_HIGH_FRACTION == pytest.approx(0.90)


def test_seeded_brief_is_byte_identical(tmp_path: Path) -> None:
    """Adding the library does not change a seeded brief."""
    env = _brief_env(tmp_path, flat_days(5))
    document = generate_brief(
        Path(env["OURA_DATA_DIR"]) / "oura.duckdb",
        ZoneInfo("UTC"),
        load_analytics(env),
        now=datetime(2024, 6, 10, 12, 0, tzinfo=UTC),
    )
    text = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert hashlib.sha256(text.encode()).hexdigest() == _SEEDED_BRIEF_SHA256


def test_base_band_uses_median_and_mad_and_omits_a_short_series() -> None:
    """Fourteen equal values use the floor. Thirteen values omit the band."""
    assert BASE_BAND_MIN_PRESENT == EARLY_BELOW
    short = base_band([0.1] * 13, floor=0.05)
    assert short is None
    low, high = base_band([1.0] * 14, floor=0.05) or (None, None)
    assert low == pytest.approx(0.95)
    assert high == pytest.approx(1.05)
    with pytest.raises(BriefError):
        base_band([1.0] * 14, floor=0.0)


def test_cumulative_keeps_the_previous_total() -> None:
    """A missing night does not reset the sum, and a leading gap stays missing."""
    assert cumulative_sum([None, 1.0, None, 2.0]) == [None, 1.0, 1.0, 3.0]


def test_weekday_mean_is_monday_first() -> None:
    """Index 0 is Monday. A weekday with no values has mean None and n 0."""
    days = ["2024-06-03", "2024-06-04"]
    means, counts = weekday_mean_and_n(days, [2.0, None])
    assert counts == [1, 0, 0, 0, 0, 0, 0]
    assert means[0] == pytest.approx(2.0)
    assert means[1] is None
    with pytest.raises(BriefError):
        weekday_mean_and_n(["not-a-day"], [1.0])


def test_day_mode_matches_the_verdict_edges() -> None:
    """The boundary nights follow >= and <=, and an adverse night is recover."""
    assert day_mode(RECOVER_AT, adverse=False) == "recover"
    assert day_mode(PUSH_AT, adverse=False) == "push"
    assert day_mode(0.0, adverse=False) == "hold"
    assert day_mode(0.0, adverse=True) == "recover"
    assert day_mode(None, adverse=True) is None
    assert series_modes([0.0, None], adverse=[False, False]) == ["hold", None]


def test_anchor_passes_through_the_last_present_day() -> None:
    """Two points fix the line, and the anchor is the last present day."""
    day, kilograms = theil_sen_anchor(["2024-06-01", "2024-06-02"], [1.0, 3.0]) or ("", 0.0)
    assert day == "2024-06-02"
    assert kilograms == pytest.approx(3.0)
    assert theil_sen_anchor(["2024-06-01"], [1.0]) is None
    smoothed = aligned_ewma([1.0, None, 3.0], alpha=1.0)
    assert smoothed[1] is None
    assert smoothed[0] == pytest.approx(1.0)
    assert smoothed[2] == pytest.approx(3.0)
    assert window_dates(["2024-06-01", "2024-06-03"]) == ("2024-06-01", "2024-06-03")
    assert window_dates([]) is None
    assert stacked_total([[1.0, None], [None, 2.0]]) == [1.0, 2.0]
    assert endpoint_regime([1.0, None, 0.0]) == {"dir": "down", "i": 2}
