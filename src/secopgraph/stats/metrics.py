"""Auditable statistical indicators; signals are descriptive and not proof of wrongdoing."""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence

import numpy as np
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


def bunching_estimate(
    values: Sequence[float],
    threshold: float,
    bandwidth: float = 0.1,
    polynomial_degree: int = 4,
    bootstrap: int = 500,
    seed: int = 0,
) -> dict[str, float | int | tuple[float, float]]:
    """Estimate excess mass below a threshold with a bootstrap confidence interval.

    Counts are binned over ``[-2*bandwidth, bandwidth]`` in threshold-relative units.
    The target window ``[-bandwidth, 0)`` is excluded from the polynomial fit. The
    estimate is observed target-window count minus its fitted counterfactual.
    """
    clean = np.asarray([float(value) for value in values if math.isfinite(float(value))])
    if threshold <= 0 or not 0 < bandwidth < 1 or clean.size == 0:
        raise ValueError(
            "positive threshold, non-empty values and bandwidth in (0, 1) are required"
        )
    if polynomial_degree < 0 or bootstrap < 0:
        raise ValueError("polynomial_degree and bootstrap must be non-negative")
    estimate = _bunching_point(clean, threshold, bandwidth, polynomial_degree)
    observed = _bunching_observed(clean, threshold, bandwidth)
    rng = np.random.default_rng(seed)
    draws = [
        _bunching_point(
            rng.choice(clean, size=clean.size, replace=True),
            threshold,
            bandwidth,
            polynomial_degree,
        )
        for _ in range(bootstrap)
    ]
    interval = (
        (float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5)))
        if draws else (estimate, estimate)
    )
    return {
        "n": int(clean.size),
        "observed_window": int(round(observed)),
        "expected_window": float(observed - estimate),
        "excess_mass": float(estimate),
        "bootstrap_ci": interval,
    }


def _bunching_observed(values: np.ndarray, threshold: float, bandwidth: float) -> float:
    relative = values / threshold - 1
    return float(np.sum((relative >= -bandwidth) & (relative < 0)))


def _bunching_point(
    values: np.ndarray, threshold: float, bandwidth: float, polynomial_degree: int
) -> float:
    relative = values / threshold - 1
    edges = np.linspace(-2 * bandwidth, bandwidth, 31)
    counts, _ = np.histogram(relative, bins=edges)
    centers = (edges[:-1] + edges[1:]) / 2
    target = (centers >= -bandwidth) & (centers < 0)
    fit = ~target
    degree = min(polynomial_degree, int(np.sum(fit)) - 1)
    if degree < 0:
        return 0.0
    coefficients = np.polyfit(centers[fit], counts[fit], degree)
    expected = float(np.sum(np.maximum(np.polyval(coefficients, centers[target]), 0)))
    observed = float(np.sum(counts[target]))
    return observed - expected


def single_bidder_rates(
    rows: Iterable[Mapping[str, object]],
) -> dict[tuple[str, str], dict[str, float | int]]:
    """Aggregate single-bidder rates by entity and procedure type."""
    grouped: dict[tuple[str, str], list[int]] = {}
    for row in rows:
        entity = str(row.get("entity_id") or "")
        procedure = str(row.get("procedure_type") or "unknown")
        raw_bidders = row.get("unique_bidders")
        try:
            bidders = int(str(raw_bidders))
        except (TypeError, ValueError):
            continue
        if not entity or bidders < 1:
            continue
        grouped.setdefault((entity, procedure), []).append(bidders)
    return {
        key: {
            "n": len(bidders),
            "single_bidder": sum(bidder == 1 for bidder in bidders),
            "rate": sum(bidder == 1 for bidder in bidders) / len(bidders),
        }
        for key, bidders in grouped.items()
    }


def combined_red_flag_score(
    indicators: Mapping[str, Mapping[str, float]],
    weights: Mapping[str, float] | None = None,
) -> dict[str, dict[str, float]]:
    """Return a weighted sum of standardized indicators per entity.

    Each indicator is z-scored across entities, then multiplied by its declared weight.
    This is a transparent screening score, not a causal or predictive model.
    """
    names = sorted({name for values in indicators.values() for name in values})
    selected_weights = {name: (weights or {}).get(name, 1.0) for name in names}
    result: dict[str, dict[str, float]] = {entity: {} for entity in indicators}
    for name in names:
        available = [values[name] for values in indicators.values() if name in values]
        mean = sum(available) / len(available)
        variance = sum((value - mean) ** 2 for value in available) / len(available)
        standard_deviation = math.sqrt(variance)
        for entity, values in indicators.items():
            if name in values:
                z_score = (values[name] - mean) / standard_deviation if standard_deviation else 0.0
                result[entity][f"z_{name}"] = z_score
    for values in result.values():
        values["score"] = sum(
            values.get(f"z_{name}", 0.0) * selected_weights[name] for name in names
        )
    return result
