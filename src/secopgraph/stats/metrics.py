"""Auditable statistical indicators; signals are descriptive and not proof of wrongdoing."""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence

from scipy.stats import chisquare  # type: ignore[import-untyped]

BENFORD_PROBABILITIES = [math.log10(1 + 1 / digit) for digit in range(1, 10)]


def benford(values: Sequence[float]) -> dict[str, float | int]:
    """Compute first-digit chi-square and MAD; values must be positive finite amounts."""
    digits = [int(str(abs(v)).lstrip("0.").replace(".", "")[:1]) for v in values
              if math.isfinite(v) and v != 0]
    digits = [d for d in digits if 1 <= d <= 9]
    if not digits:
        return {"n": 0, "chi_square": float("nan"), "p_value": float("nan"), "mad": float("nan")}
    observed = Counter(digits)
    n = len(digits)
    rates = [observed[d] / n for d in range(1, 10)]
    result = chisquare([observed[d] for d in range(1, 10)],
                       f_exp=[p * n for p in BENFORD_PROBABILITIES])
    mad = sum(abs(a - e) for a, e in zip(rates, BENFORD_PROBABILITIES, strict=True)) / 9
    return {
        "n": n,
        "chi_square": float(result.statistic),
        "p_value": float(result.pvalue),
        "mad": mad,
    }


def hhi(spend: Sequence[float]) -> float:
    """Return Herfindahl-Hirschman index on 0..1 for positive contractor spend values."""
    positive = [float(x) for x in spend if math.isfinite(float(x)) and x > 0]
    total = sum(positive)
    return sum((x / total) ** 2 for x in positive) if total else float("nan")


def benjamini_hochberg(p_values: Sequence[float], alpha: float = 0.05) -> list[bool]:
    """Return rejection flags in original order using Benjamini-Hochberg FDR control."""
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")
    ordered = sorted(enumerate(p_values), key=lambda item: item[1])
    cutoff = -1
    m = len(ordered)
    for rank, (_, p_value) in enumerate(ordered, start=1):
        if not 0 <= p_value <= 1:
            raise ValueError("p-values must be between 0 and 1")
        if p_value <= alpha * rank / m:
            cutoff = rank
    rejected = {index for index, _ in ordered[:cutoff]} if cutoff > 0 else set()
    return [i in rejected for i in range(m)]


def bunching_ratio(values: Sequence[float], threshold: float, bandwidth: float = 0.1) -> float:
    """Descriptive share in the interval immediately below a threshold (not a causal estimate)."""
    if threshold <= 0 or not 0 < bandwidth < 1:
        raise ValueError("threshold must be positive and bandwidth in (0, 1)")
    window = [v for v in values if threshold * (1 - bandwidth) <= v < threshold]
    reference = [
        v
        for v in values
        if threshold * (1 - 2 * bandwidth) <= v < threshold * (1 - bandwidth)
    ]
    return len(window) / len(reference) if reference else float("nan")
