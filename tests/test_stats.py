"""Known-answer tests for the standard-library statistics helpers.

The series are synthetic and small enough to recompute by hand. A wrong
formula, a missing-value treated as zero, or a broken edge case fails one of
these tests.
"""

from __future__ import annotations

import math

import pytest

from oura_lab.stats import (
    benjamini_hochberg,
    ewma,
    hedges_g,
    pearson,
    spearman,
    theil_sen,
)

NAN = float("nan")


def test_pearson_perfect_line_is_one() -> None:
    """A perfect line has correlation 1 and reports every pair."""
    result = pearson([1, 2, 3, 4, 5], [2, 4, 6, 8, 10])
    assert result.n == 5
    assert result.coefficient == pytest.approx(1.0)


def test_pearson_known_hand_value() -> None:
    """The coefficient matches the direct sum-of-products formula.

    x = 1, 2, 3, 4 has mean 2.5 and squared deviations 5.
    y = 1, 2, 3, 5 has mean 2.75 and squared deviations 8.75.
    The cross product is 6.5, so r = 6.5 / sqrt(5 * 8.75).
    """
    result = pearson([1, 2, 3, 4], [1, 2, 3, 5])
    assert result.n == 4
    assert result.coefficient == pytest.approx(6.5 / math.sqrt(43.75))


def test_pearson_drops_missing_pairs_and_does_not_use_zero() -> None:
    """A missing partner is dropped. Treating it as zero would not give r = 1."""
    result = pearson([1, None, 3], [1, 100, 3])
    assert result.n == 2
    assert result.coefficient == pytest.approx(1.0)
    with_nan = pearson([1, NAN, 3], [1, 0, 3])
    assert with_nan.n == 2
    assert with_nan.coefficient == pytest.approx(1.0)


def test_pearson_constant_series_has_no_coefficient() -> None:
    """A constant series has no defined correlation, and n is still reported."""
    result = pearson([2, 2, 2, 2], [1, 2, 3, 4])
    assert result.n == 4
    assert result.coefficient is None


def test_pearson_below_three_and_all_missing() -> None:
    """n below 3 is returned as-is, and an empty pair list has coefficient None."""
    one = pearson([1], [4])
    assert one.n == 1
    assert one.coefficient is None
    two = pearson([1, 2], [3, 5])
    assert two.n == 2
    assert two.coefficient == pytest.approx(1.0)
    empty = pearson([None, NAN], [NAN, None])
    assert empty.n == 0
    assert empty.coefficient is None


def test_pearson_rejects_bad_input() -> None:
    """Unequal lengths, booleans, and infinities fail instead of becoming numbers."""
    with pytest.raises(ValueError, match="same length"):
        pearson([1, 2], [1])
    with pytest.raises(ValueError, match="numbers"):
        pearson([True, 2, 3], [1, 2, 3])  # type: ignore[list-item]
    with pytest.raises(ValueError, match="finite"):
        pearson([1, 2, math.inf], [1, 2, 3])


def test_spearman_perfect_line_and_ties() -> None:
    """A monotone line is 1. One tie gives the hand-computed rank correlation.

    Ranks of 1, 2, 2, 4 are 1, 2.5, 2.5, 4. Against 1, 2, 3, 4 the
    correlation is 4.5 / sqrt(22.5).
    """
    perfect = spearman([1, 2, 3, 4], [1, 2, 3, 4], seed=0, n_perm=20)
    assert perfect.n == 4
    assert perfect.coefficient == pytest.approx(1.0)
    tied = spearman([1, 2, 2, 4], [1, 2, 3, 4], seed=0, n_perm=20)
    assert tied.n == 4
    assert tied.coefficient == pytest.approx(4.5 / math.sqrt(22.5))


def test_spearman_null_series_is_not_detected() -> None:
    """A rank correlation of 0 has permutation p-value 1 for every seed."""
    result = spearman([1, 2, 3], [1, 5, 1], seed=7, n_perm=30)
    assert result.n == 3
    assert result.coefficient == pytest.approx(0.0)
    assert result.p_value == pytest.approx(1.0)


def test_spearman_planted_line_is_detected() -> None:
    """A perfect rank line has a small two-sided permutation p-value."""
    result = spearman([1, 2, 3, 4, 5], [2, 4, 6, 8, 10], seed=1, n_perm=499)
    assert result.coefficient == pytest.approx(1.0)
    assert result.p_value is not None
    assert result.p_value < 0.05


def test_spearman_permutation_uses_the_plus_one_correction() -> None:
    """One permutation that is not the observed line gives p = 1/2.

    p = (0 + 1) / (1 + 1). Seed 0 on this series does not redraw the line or
    its reverse, so the count is 0. The same seed repeats the same p-value.
    """
    series_x = [1, 2, 3, 4]
    series_y = [1, 2, 3, 4]
    first = spearman(series_x, series_y, seed=0, n_perm=1)
    second = spearman(series_x, series_y, seed=0, n_perm=1)
    assert first.p_value == pytest.approx(0.5)
    assert second.p_value == first.p_value


def test_spearman_below_three_has_no_p_value() -> None:
    """n below 3 still reports a coefficient when it exists, without a p-value."""
    two = spearman([1, 2], [1, 2], seed=0, n_perm=10)
    assert two.n == 2
    assert two.coefficient == pytest.approx(1.0)
    assert two.p_value is None
    empty = spearman([None, None], [1, NAN], seed=0)
    assert empty.n == 0
    assert empty.coefficient is None
    assert empty.p_value is None
    constant = spearman([1, 1, 1], [1, 2, 3], seed=0, n_perm=10)
    assert constant.n == 3
    assert constant.coefficient is None
    assert constant.p_value is None


def test_spearman_rejects_a_bad_permutation_count() -> None:
    """n_perm below 1 is an argument error."""
    with pytest.raises(ValueError, match="n_perm"):
        spearman([1, 2, 3], [1, 2, 3], seed=0, n_perm=0)


def test_hedges_g_known_value_and_planted_effect() -> None:
    """A shifted series matches the J-corrected formula and the interval excludes 0.

    Means are 11.5 and 1.5. Each group has squared error 5 and df = 6, so
    d = 10 / sqrt(5/3) and J = 20/23.
    """
    result = hedges_g([10, 11, 12, 13], [0, 1, 2, 3])
    d = 10 / math.sqrt(5 / 3)
    correction = 20 / 23
    expected = correction * d
    variance = 8 / 16 + (d * d) / 12
    margin = 1.96 * correction * math.sqrt(variance)
    assert result.n == 8
    assert result.n_a == 4
    assert result.n_b == 4
    assert result.g == pytest.approx(expected)
    assert result.ci_low == pytest.approx(expected - margin)
    assert result.ci_high == pytest.approx(expected + margin)
    assert result.ci_low is not None
    assert result.ci_low > 0


def test_hedges_g_null_interval_includes_zero() -> None:
    """Identical groups have g = 0 and an interval on both sides of 0."""
    result = hedges_g([1, 2, 3, 4], [1, 2, 3, 4])
    correction = 20 / 23
    margin = 1.96 * correction * math.sqrt(0.5)
    assert result.g == pytest.approx(0.0)
    assert result.ci_low == pytest.approx(-margin)
    assert result.ci_high == pytest.approx(margin)
    assert result.ci_low is not None
    assert result.ci_high is not None
    assert result.ci_low < 0 < result.ci_high


def test_hedges_g_edges() -> None:
    """Constant groups, n below 3, and all-missing input do not invent an effect."""
    constant = hedges_g([1, 1, 1], [2, 2, 2])
    assert constant.n == 6
    assert constant.g is None
    assert constant.ci_low is None
    small = hedges_g([1], [1, 2])
    assert small.n == 3
    assert small.n_a == 1
    assert small.n_b == 2
    assert small.g is None
    missing = hedges_g([None, NAN], [None])
    assert missing.n == 0
    assert missing.g is None
    with pytest.raises(ValueError, match="z"):
        hedges_g([1, 2], [1, 2], z=0)
    dropped = hedges_g([10, None, 12, 13], [0, 1, NAN, 2, 3])
    assert dropped.n_a == 3
    assert dropped.n_b == 4
    assert dropped.g is not None
    assert dropped.g > 0


def test_benjamini_hochberg_known_rejection_set() -> None:
    """The step-up rejects 0.02 even though 0.02 misses its own threshold.

    For m = 3 and q = 0.05 the thresholds are about 0.0167, 0.0333, and 0.05.
    0.02 is above the first threshold. 0.03 and 0.04 pass, so the largest
    passing rank is 3 and all three are rejected. A lone 0.50 does not pass.
    """
    planted = benjamini_hochberg([0.02, 0.03, 0.04], q=0.05)
    assert planted.n == 3
    assert planted.rejected == (True, True, True)
    separate = benjamini_hochberg([0.01, 0.02, 0.03, 0.50], q=0.05)
    assert separate.n == 4
    assert separate.rejected == (True, True, True, False)


def test_benjamini_hochberg_null_set_rejects_nothing() -> None:
    """Large p-values stay unrejected."""
    result = benjamini_hochberg([0.5, 0.6, 0.7], q=0.05)
    assert result.n == 3
    assert result.rejected == (False, False, False)


def test_benjamini_hochberg_drops_missing_and_does_not_treat_them_as_zero() -> None:
    """A missing p-value is not a discovery and does not take rank 1.

    With the missing value removed, m = 1 and 0.04 <= 0.05, so only the real
    p-value is rejected. Treating the gap as 0 would reject the gap too.
    """
    result = benjamini_hochberg([0.04, None, NAN], q=0.05)
    assert result.n == 1
    assert result.rejected == (True, False, False)
    empty = benjamini_hochberg([None, NAN], q=0.05)
    assert empty.n == 0
    assert empty.rejected == (False, False)


def test_benjamini_hochberg_rejects_bad_arguments() -> None:
    """q outside (0, 1] and a p-value outside [0, 1] fail."""
    with pytest.raises(ValueError, match="q"):
        benjamini_hochberg([0.01], q=0)
    with pytest.raises(ValueError, match="q"):
        benjamini_hochberg([0.01], q=1.5)
    with pytest.raises(ValueError, match="q"):
        benjamini_hochberg([0.01], q=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="between 0 and 1"):
        benjamini_hochberg([1.2], q=0.05)
    with pytest.raises(ValueError, match="between 0 and 1"):
        benjamini_hochberg([-0.01], q=0.05)


def test_theil_sen_perfect_line_and_hand_median() -> None:
    """A line y = 2x + 1 is exact. Three slopes 1, 1.5, and 2 median to 1.5."""
    line = theil_sen([1, 2, 3, 4], [3, 5, 7, 9])
    assert line.n == 4
    assert line.slope == pytest.approx(2.0)
    assert line.intercept == pytest.approx(1.0)
    median = theil_sen([1, 2, 3], [1, 2, 4])
    assert median.n == 3
    assert median.slope == pytest.approx(1.5)
    assert median.intercept == pytest.approx(-0.5)


def test_theil_sen_edges() -> None:
    """Equal x values are skipped. n below 2, a constant x, and gaps stay undefined.

    The remaining slopes are 2 and 6, so the slope median is 4 and the
    intercept median is -3.
    """
    tied = theil_sen([1, 2, 2], [1, 3, 7])
    assert tied.n == 3
    assert tied.slope == pytest.approx(4.0)
    assert tied.intercept == pytest.approx(-3.0)
    short = theil_sen([1], [2])
    assert short.n == 1
    assert short.slope is None
    assert short.intercept is None
    flat = theil_sen([4, 4, 4], [1, 2, 3])
    assert flat.n == 3
    assert flat.slope is None
    missing = theil_sen([1, None, 2], [3, 100, 5])
    assert missing.n == 2
    assert missing.slope == pytest.approx(2.0)
    assert missing.intercept == pytest.approx(1.0)
    empty = theil_sen([None, NAN], [1, None])
    assert empty.n == 0
    assert empty.slope is None


def test_ewma_known_recurrence_and_dropped_gap() -> None:
    """alpha 0.5 on 1, 2, 3 is 1, 1.5, 2.25. A gap is not a zero.

    Dropping the gap leaves 1 then 3, so the second value is 2. Filling the
    gap with zero would produce 0.5 and then 1.75.
    """
    full = ewma([1, 2, 3], 0.5)
    assert full.n == 3
    assert full.values == pytest.approx((1.0, 1.5, 2.25))
    gapped = ewma([1, None, 3], 0.5)
    assert gapped.n == 2
    assert gapped.values == pytest.approx((1.0, 2.0))
    assert gapped.values != pytest.approx((1.0, 0.5, 1.75))


def test_ewma_edges() -> None:
    """All-missing input is empty. n below 3 still smooths. alpha 1 copies."""
    empty = ewma([None, NAN], 0.4)
    assert empty.n == 0
    assert empty.values == ()
    short = ewma([4, NAN], 0.5)
    assert short.n == 1
    assert short.values == pytest.approx((4.0,))
    copy = ewma([2, 5, 7], 1)
    assert copy.values == pytest.approx((2.0, 5.0, 7.0))
    with pytest.raises(ValueError, match="alpha"):
        ewma([1, 2, 3], 0)
    with pytest.raises(ValueError, match="alpha"):
        ewma([1, 2, 3], 1.5)
