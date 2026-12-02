"""Minimum detectable effects, so a null reads as "no effect larger than X" (Seth, 2026-12-02).

For a two-sided test at level alpha with power 1 - beta, the smallest true effect detected
with that probability is (z_{1-alpha/2} + z_{1-beta}) x se: 2.80 x se at 5% and 80%.
"""

from __future__ import annotations

from statistics import NormalDist


def mde(se: float, level: float = 0.05, power: float = 0.80) -> float:
    return float((NormalDist().inv_cdf(1 - level / 2) + NormalDist().inv_cdf(power)) * se)
