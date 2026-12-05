"""Known-answer checks for transparent statistical helpers."""
import math

import pytest

from secopgraph.stats.metrics import (
    benford,
    benjamini_hochberg,
    bunching_estimate,
    bunching_ratio,
    combined_red_flag_score,
    hhi,
    single_bidder_rates,
)


def test_hhi_known_equal_split() -> None:
    assert hhi([50, 50]) == pytest.approx(0.5)


def test_hhi_ignores_nonpositive_values() -> None:
    assert hhi([100, 0, -1]) == pytest.approx(1.0)
    assert math.isnan(hhi([0, -5]))


def test_benford_returns_all_digits_and_valid_p_value() -> None:
    result = benford([1, 2, 3, 4, 5, 6, 7, 8, 9] * 10)
    assert result["n"] == 90
    assert 0 <= result["p_value"] <= 1
    assert result["mad"] > 0


def test_benford_empty_values_are_nan() -> None:
    assert math.isnan(float(benford([])["mad"]))


def test_bh_matches_step_up_reference() -> None:
    assert benjamini_hochberg([0.001, 0.01, 0.02, 0.2], alpha=0.05) == [True, True, True, False]


def test_bh_preserves_input_order() -> None:
    assert benjamini_hochberg([0.2, 0.001, 0.8], alpha=0.05) == [False, True, False]


def test_bunching_ratio_known_window_counts() -> None:
    values = [89, 92, 95, 97, 102]
    # threshold=100 and 10% bandwidth: three below threshold, one in adjacent reference bin.
    assert bunching_ratio(values, threshold=100, bandwidth=0.1) == pytest.approx(3.0)


def test_bunching_estimate_returns_bootstrap_interval() -> None:
    values = [650, 700, 750, 800, 850, 910, 920, 930, 940, 950, 960, 970, 980, 990]
    result = bunching_estimate(values, threshold=1000, bootstrap=40, seed=7)
    low, high = result["bootstrap_ci"]
    assert result["n"] == len(values)
    assert result["observed_window"] == 9
    assert low <= high


def test_single_bidder_rates_exclude_missing_counts() -> None:
    result = single_bidder_rates([
        {"entity_id": "E1", "procedure_type": "Directa", "unique_bidders": 1},
        {"entity_id": "E1", "procedure_type": "Directa", "unique_bidders": 2},
        {"entity_id": "E1", "procedure_type": "Directa", "unique_bidders": None},
    ])
    assert result[("E1", "Directa")] == {"n": 2, "single_bidder": 1, "rate": 0.5}


def test_combined_score_is_standardized_and_transparent() -> None:
    result = combined_red_flag_score({"E1": {"hhi": 0.2}, "E2": {"hhi": 0.8}})
    assert result["E1"]["z_hhi"] < 0
    assert result["E2"]["score"] > 0
