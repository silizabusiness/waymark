"""Statistical helpers: Wilson 95% CIs, sample-size badges, Brier & shrinkage."""

from __future__ import annotations

import math
from statistics import median

from waymark.models import RateEstimate

Z_95 = 1.959963984540054


def sample_badge(trials: int) -> str:
    """Classify reliability by sample size."""
    if trials >= 25:
        return "HIGH"
    if trials >= 10:
        return "MEDIUM"
    return "LOW"


def wilson_interval(successes: int, trials: int, z: float = Z_95) -> RateEstimate:
    """Compute proportion and Wilson score 95% confidence interval."""
    if trials <= 0:
        return RateEstimate(
            successes=0, trials=0, rate=0.0, ci_low=0.0, ci_high=0.0, badge="LOW"
        )
    s = max(0, min(successes, trials))
    p = s / trials
    z2 = z * z
    denom = 1.0 + z2 / trials
    center = (p + z2 / (2.0 * trials)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * trials)) / trials)) / denom
    return RateEstimate(
        successes=s,
        trials=trials,
        rate=p,
        ci_low=max(0.0, center - half),
        ci_high=min(1.0, center + half),
        badge=sample_badge(trials),
    )


def empirical_bayes_rate(
    successes: int,
    trials: int,
    prior_rate: float,
    prior_strength: float = 8.0,
) -> float:
    """Shrink small-sample team rate toward league baseline prior."""
    if trials < 0:
        return prior_rate
    return (successes + prior_strength * prior_rate) / (trials + prior_strength)


def brier_score(probs: list[float], outcomes: list[int]) -> float:
    """Compute mean squared probability error (lower is better)."""
    if not probs or len(probs) != len(outcomes):
        return 0.0
    total = sum((p - y) ** 2 for p, y in zip(probs, outcomes, strict=True))
    return total / len(probs)


def safe_median(values: list[float]) -> float | None:
    """Return median or None for empty input."""
    if not values:
        return None
    return float(median(values))


def safe_mean(values: list[float]) -> float | None:
    """Return arithmetic mean or None for empty input."""
    if not values:
        return None
    return sum(values) / len(values)
