"""Clearly synthetic fixtures for mocks and specimens. Seeded, invented, not derived from any person.

Every value here is generated from a fixed seed. Nothing is read from a device, an API or a file.
"""
import math
import numpy as np

SEED = 20261201

def _rng(k):
    return np.random.default_rng(SEED + k)
DAYS_ES = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]

def days(n, end_weekday=1):
    """Short Spanish weekday labels ending on end_weekday (0 = lunes). Default ends on martes."""
    return [DAYS_ES[(end_weekday - (n - 1 - i)) % 7] for i in range(n)]

def recovery_index(n=28):
    RNG = _rng(1)
    t = np.arange(n)
    base = 0.1 + 0.35 * np.sin(t / 5.0) * np.exp(-t / 60)
    trend = np.linspace(-0.2, 0.55, n)
    noise = RNG.normal(0, 0.28, n)
    raw = base + trend + noise
    ewma, a, out = raw[0], 0.3, []
    for v in raw:
        ewma = a * v + (1 - a) * ewma
        out.append(ewma)
    return raw.round(2).tolist(), [round(x, 2) for x in out]

def hrv_spark(n=14):
    RNG = _rng(2)
    return (44 + np.cumsum(RNG.normal(0.35, 1.6, n))).round(0).tolist()

def rhr_nightly(n=28):
    RNG = _rng(3)
    t = np.arange(n)
    est = 55.5 - 3.0 * (t / (n - 1)) + RNG.normal(0, 0.55, n)
    half = 0.9 + RNG.uniform(0, 0.8, n)
    return est.round(1).tolist(), (est - half).round(1).tolist(), (est + half).round(1).tolist()

def sleep_stages(n=7):
    RNG = _rng(4)
    nights = []
    for _ in range(n):
        total = RNG.uniform(6.6, 8.0)
        deep = RNG.uniform(0.15, 0.22) * total
        rem = RNG.uniform(0.18, 0.25) * total
        awake = RNG.uniform(0.04, 0.08) * total
        light = total - deep - rem - awake
        nights.append((round(deep, 2), round(light, 2), round(rem, 2), round(awake, 2)))
    return nights

def sleep_gap(n=14):
    RNG = _rng(5)
    g = RNG.normal(0.25, 0.55, n)
    return g.round(2).tolist()

def hr_48h(step_min=10):
    """48 h heart rate, two nights. Returns minutes-from-start, bpm, night windows."""
    RNG = _rng(6)
    pts = int(48 * 60 / step_min)
    t = np.arange(pts) * step_min
    hour = (t / 60.0 + 8) % 24   # series starts at 08:00 two days ago
    night = ((hour >= 23) | (hour < 7)).astype(float)
    day_level = 72 + 8 * np.sin((hour - 9) / 24 * 2 * math.pi)
    level = day_level * (1 - night) + (54 + 3 * np.cos((hour - 3) / 8 * math.pi)) * night
    walks = (RNG.random(pts) < 0.04) * RNG.uniform(10, 30, pts)
    walks = np.convolve(walks, np.ones(3) / 3, mode="same")
    bpm = level + walks + RNG.normal(0, 1.6, pts)
    windows = []
    for i in range(pts):
        if night[i] and (i == 0 or not night[i - 1]):
            start = i
        if night[i] and (i == pts - 1 or not night[i + 1]):
            windows.append((t[start], t[i]))
    return t.tolist(), bpm.round(1).tolist(), windows

def habit_contrast():
    # invented exposure names, per the chart spec rule
    return [
        ("Hábito A", 0.42, -0.05, 0.9, 9, 8),
        ("Hábito B", -0.10, -0.85, 0.65, 5, 4),
        ("Hábito C", 0.65, 0.05, 1.25, 4, 5),
    ]

def latency_early(n=9):
    RNG = _rng(7)
    return (24 - np.linspace(0, 6, n) + RNG.normal(0, 3.0, n)).round(0).tolist()

MONTHS_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

def dates(n, end=(2026, 12, 1)):
    """Short Spanish date labels ending on a fixed synthetic date."""
    import datetime as _dt
    e = _dt.date(*end)
    return [f"{(e - _dt.timedelta(days=n - 1 - i)).day} {MONTHS_ES[(e - _dt.timedelta(days=n - 1 - i)).month - 1]}" for i in range(n)]
