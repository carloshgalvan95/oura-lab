"""Small statistics used by later analytics.

Every function is pure Python and uses the standard library only. Missing
values are ``None`` or NaN. They are dropped and are never treated as zero.
``n`` is the number of values that remain after that drop.

A boolean is not a number. A non-finite value is rejected.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

type Numeric = int | float
type Sample = Sequence[Numeric | None]


class StatsError(ValueError):
    """Raised when a statistic cannot be computed from the given arguments."""


@dataclass(frozen=True, slots=True)
class Pearson:
    """Pearson correlation of the complete pairs.

    ``coefficient`` is ``None`` when ``n`` is below 2 or either series is
    constant. Those cases have no defined correlation.
    """

    n: int
    coefficient: float | None


@dataclass(frozen=True, slots=True)
class Spearman:
    """Spearman rank correlation and a seeded permutation p-value.

    ``coefficient`` follows the same rules as Pearson, applied to average
    ranks. ``p_value`` is ``None`` when the coefficient is undefined or when
    ``n`` is below 3. Otherwise it is a two-sided test: shuffle ``y``
    ``n_perm`` times with ``random.Random(seed)`` and return
    ``(count + 1) / (n_perm + 1)``, where ``count`` is how many shuffled
    coefficients are at least as large in absolute value as the observed one.
    """

    n: int
    coefficient: float | None
    p_value: float | None


@dataclass(frozen=True, slots=True)
class HedgesG:
    """Hedges' g for mean(a) minus mean(b), with a normal confidence interval.

    ``g`` is ``None`` when either group has fewer than 2 finite values or the
    pooled sample variance is 0. ``n`` is ``n_a + n_b`` after dropping missing
    values inside each group.
    """

    n: int
    n_a: int
    n_b: int
    g: float | None
    ci_low: float | None
    ci_high: float | None


@dataclass(frozen=True, slots=True)
class TheilSen:
    """Theil-Sen slope and intercept.

    The slope is the median of pairwise slopes whose x values differ. The
    intercept is the median of ``y - slope * x``. Both are ``None`` when no
    pair has a defined slope. An even count uses the average of the two
    central values.
    """

    n: int
    slope: float | None
    intercept: float | None


@dataclass(frozen=True, slots=True)
class Ewma:
    """Exponentially weighted moving average of the present values.

    The first present value is the first output. Each later output is
    ``alpha * value + (1 - alpha) * previous``. Missing values are removed
    before that recurrence, so the result is shorter than the input when the
    input has gaps.
    """

    n: int
    values: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class BenjaminiHochberg:
    """Benjamini-Hochberg rejections aligned with the input.

    ``rejected`` has one boolean per input p-value. A missing p-value is not
    rejected and is not counted in ``n``. ``n`` is the number of p-values that
    entered the procedure.
    """

    n: int
    rejected: tuple[bool, ...]


def pearson(x: Sample, y: Sample) -> Pearson:
    """Return the Pearson correlation of the complete pairs.

    Args:
        x: First series. ``None`` and NaN are missing.
        y: Second series, same length as ``x``.

    Returns:
        The coefficient and the number of complete pairs.

    Raises:
        StatsError: When the lengths differ, a value is not a number, or a
            value is not finite.
    """
    xs, ys = _pairwise(x, y)
    return Pearson(n=len(xs), coefficient=_pearson(xs, ys))


def spearman(
    x: Sample,
    y: Sample,
    *,
    seed: int,
    n_perm: int = 999,
) -> Spearman:
    """Return the Spearman correlation and a seeded permutation p-value.

    Args:
        x: First series. ``None`` and NaN are missing.
        y: Second series, same length as ``x``.
        seed: Seed for the permutation generator.
        n_perm: Number of permutations of ``y``. Defaults to 999.

    Returns:
        The rank coefficient, the p-value when ``n`` is at least 3 and the
        coefficient is defined, and ``n``.

    Raises:
        StatsError: When the lengths differ, a value is not usable, or
            ``n_perm`` is below 1.
    """
    if isinstance(n_perm, bool) or not isinstance(n_perm, int) or n_perm < 1:
        raise StatsError("n_perm must be an integer of at least 1")
    xs, ys = _pairwise(x, y)
    n = len(xs)
    coefficient = _pearson(_ranks(xs), _ranks(ys)) if n else None
    if coefficient is None or n < 3:
        return Spearman(n=n, coefficient=coefficient, p_value=None)
    generator = random.Random(seed)
    observed = abs(coefficient)
    count = 0
    for _ in range(n_perm):
        shuffled = list(ys)
        generator.shuffle(shuffled)
        permuted = _pearson(_ranks(xs), _ranks(shuffled))
        if permuted is not None and abs(permuted) + 1e-12 >= observed:
            count += 1
    p_value = (count + 1) / (n_perm + 1)
    return Spearman(n=n, coefficient=coefficient, p_value=p_value)


def hedges_g(a: Sample, b: Sample, *, z: float = 1.96) -> HedgesG:
    """Return Hedges' g and a confidence interval.

    ``g = J * d`` where ``d`` is Cohen's d with the pooled sample standard
    deviation and ``J = 1 - 3 / (4 * df - 1)`` for ``df = n_a + n_b - 2``.
    The interval is ``g ± z * J * sqrt(v)`` with
    ``v = (n_a + n_b) / (n_a * n_b) + d^2 / (2 * df)``.

    Args:
        a: First group. Missing values are dropped inside the group.
        b: Second group. Missing values are dropped inside the group.
        z: Positive normal quantile. Defaults to 1.96, about 95%.

    Returns:
        The effect size, the interval, and the group sizes.

    Raises:
        StatsError: When a value is not usable or ``z`` is not positive.
    """
    if (
        isinstance(z, bool)
        or not isinstance(z, int | float)
        or not math.isfinite(float(z))
        or z <= 0
    ):
        raise StatsError("z must be a positive finite number")
    left = _present(a)
    right = _present(b)
    n_a = len(left)
    n_b = len(right)
    n = n_a + n_b
    empty = HedgesG(n=n, n_a=n_a, n_b=n_b, g=None, ci_low=None, ci_high=None)
    if n_a < 2 or n_b < 2:
        return empty
    var_a = _sample_variance(left)
    var_b = _sample_variance(right)
    df = n_a + n_b - 2
    pooled_sum = (n_a - 1) * var_a + (n_b - 1) * var_b
    if pooled_sum <= 0.0:
        return empty
    pooled = math.sqrt(pooled_sum / df)
    d = (_mean(left) - _mean(right)) / pooled
    correction = 1.0 - 3.0 / (4.0 * df - 1.0)
    g = correction * d
    variance = (n_a + n_b) / (n_a * n_b) + (d * d) / (2.0 * df)
    margin = float(z) * abs(correction) * math.sqrt(variance)
    return HedgesG(
        n=n,
        n_a=n_a,
        n_b=n_b,
        g=g,
        ci_low=g - margin,
        ci_high=g + margin,
    )


def benjamini_hochberg(pvalues: Sample, q: float) -> BenjaminiHochberg:
    """Return the Benjamini-Hochberg rejection mask.

    Sort the present p-values and find the largest rank ``k`` such that
    ``p(k) <= (k / m) * q``. Reject that p-value and every smaller one.
    Missing inputs stay ``False`` and do not change ``m``.

    Args:
        pvalues: P-values in ``[0, 1]``. ``None`` and NaN are missing.
        q: False-discovery rate in ``(0, 1]``.

    Returns:
        The mask, in input order, and the count of present p-values.

    Raises:
        StatsError: When ``q`` is out of range or a present p-value is outside
            ``[0, 1]``.
    """
    if isinstance(q, bool) or not isinstance(q, int | float) or not math.isfinite(float(q)):
        raise StatsError("q must be a finite number in (0, 1]")
    if not 0.0 < float(q) <= 1.0:
        raise StatsError("q must be a finite number in (0, 1]")
    rejected = [False] * len(pvalues)
    present: list[tuple[int, float]] = []
    for index, raw in enumerate(pvalues):
        if _missing(raw):
            continue
        value = _finite(raw)
        if value < 0.0 or value > 1.0:
            raise StatsError("p-values must be between 0 and 1")
        present.append((index, value))
    m = len(present)
    if m == 0:
        return BenjaminiHochberg(n=0, rejected=tuple(rejected))
    present.sort(key=lambda item: (item[1], item[0]))
    cutoff = 0
    rate = float(q)
    for rank, (_, value) in enumerate(present, start=1):
        if value <= (rank / m) * rate:
            cutoff = rank
    if cutoff:
        for rank, (index, _) in enumerate(present, start=1):
            if rank <= cutoff:
                rejected[index] = True
    return BenjaminiHochberg(n=m, rejected=tuple(rejected))


def theil_sen(x: Sample, y: Sample) -> TheilSen:
    """Return the Theil-Sen slope and intercept of the complete pairs.

    Args:
        x: Predictor series. ``None`` and NaN are missing.
        y: Response series, same length as ``x``.

    Returns:
        The slope, the intercept, and the number of complete pairs.

    Raises:
        StatsError: When the lengths differ or a value is not usable.
    """
    xs, ys = _pairwise(x, y)
    slopes: list[float] = []
    for i, x_i in enumerate(xs):
        for j in range(i + 1, len(xs)):
            delta = xs[j] - x_i
            if delta == 0.0:
                continue
            slopes.append((ys[j] - ys[i]) / delta)
    if not slopes:
        return TheilSen(n=len(xs), slope=None, intercept=None)
    slope = _median(slopes)
    intercept = _median([y_i - slope * x_i for x_i, y_i in zip(xs, ys, strict=True)])
    return TheilSen(n=len(xs), slope=slope, intercept=intercept)


def ewma(values: Sample, alpha: float) -> Ewma:
    """Return the exponentially weighted moving average.

    Args:
        values: Series. ``None`` and NaN are dropped, not treated as zero.
        alpha: Weight on the new value, in ``(0, 1]``.

    Returns:
        The smoothed present values and how many there were.

    Raises:
        StatsError: When ``alpha`` is outside ``(0, 1]`` or a value is not
            usable.
    """
    if (
        isinstance(alpha, bool)
        or not isinstance(alpha, int | float)
        or not math.isfinite(float(alpha))
        or not 0.0 < float(alpha) <= 1.0
    ):
        raise StatsError("alpha must be a finite number in (0, 1]")
    present = _present(values)
    if not present:
        return Ewma(n=0, values=())
    weight = float(alpha)
    smoothed: list[float] = [present[0]]
    for value in present[1:]:
        smoothed.append(weight * value + (1.0 - weight) * smoothed[-1])
    return Ewma(n=len(smoothed), values=tuple(smoothed))


def _pairwise(x: Sample, y: Sample) -> tuple[list[float], list[float]]:
    if len(x) != len(y):
        raise StatsError("x and y must have the same length")
    xs: list[float] = []
    ys: list[float] = []
    for raw_x, raw_y in zip(x, y, strict=True):
        if _missing(raw_x) or _missing(raw_y):
            continue
        xs.append(_finite(raw_x))
        ys.append(_finite(raw_y))
    return xs, ys


def _present(values: Sample) -> list[float]:
    present: list[float] = []
    for raw in values:
        if _missing(raw):
            continue
        present.append(_finite(raw))
    return present


def _missing(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return False


def _finite(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise StatsError("values must be numbers, None, or NaN")
    number = float(value)
    if not math.isfinite(number):
        raise StatsError("values must be finite")
    return number


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def _sample_variance(values: Sequence[float]) -> float:
    center = _mean(values)
    return sum((value - center) ** 2 for value in values) / (len(values) - 1)


def _pearson(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    n = len(xs)
    if n < 2 or len(ys) != n:
        return None
    mean_x = _mean(xs)
    mean_y = _mean(ys)
    dx = [value - mean_x for value in xs]
    dy = [value - mean_y for value in ys]
    sum_x = sum(value * value for value in dx)
    sum_y = sum(value * value for value in dy)
    if sum_x == 0.0 or sum_y == 0.0:
        return None
    return sum(a * b for a, b in zip(dx, dy, strict=True)) / math.sqrt(sum_x * sum_y)


def _ranks(values: Sequence[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        average = (start + 1 + end + 1) / 2.0
        for position in range(start, end + 1):
            ranks[order[position]] = average
        start = end + 1
    return ranks


def _median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    count = len(ordered)
    mid = count // 2
    if count % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0
