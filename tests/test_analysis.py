# Decisions made:
    # Tests use small, hand-made data, so the expected answer can be worked out by hand.
    # Run from the project folder with: python3 -m pytest

import numpy as np
import pandas as pd
import pytest

from src import analysis as an


# Group comparisons ---------------------------------------------------------------------

def test_compare_rates_gives_rate_and_interval_per_group():
    df = pd.DataFrame({"group": [0] * 10 + [1] * 10, "outcome": [1] * 5 + [0] * 5 + [1] * 8 + [0] * 2})
    summary, p_value = an.compare_rates(df, "group", "outcome")
    assert summary.loc[0, "rate"] == pytest.approx(0.5)
    assert summary.loc[1, "rate"] == pytest.approx(0.8)
    assert (summary["ci_low"] < summary["rate"]).all()
    assert (summary["rate"] < summary["ci_high"]).all()
    assert 0 <= p_value <= 1


def test_compare_rates_ignores_missing_outcomes():
    df = pd.DataFrame({"group": [0, 0, 0, 1, 1, 1], "outcome": [1, 0, None, 1, 1, None]})
    summary, _ = an.compare_rates(df, "group", "outcome")
    assert summary["n"].tolist() == [2, 2]


# Model evaluation ----------------------------------------------------------------------

def test_bootstrap_auc_is_one_for_perfect_predictions():
    y = pd.Series([0, 0, 0, 1, 1, 1] * 10)
    p = np.where(y == 1, 0.9, 0.1)
    auc, low, high = an.bootstrap_auc(y, p, n_boot=200)
    assert auc == pytest.approx(1.0)
    assert low == pytest.approx(1.0)
    assert high == pytest.approx(1.0)


def test_bootstrap_auc_is_reproducible():
    rng = np.random.default_rng(0)
    y = pd.Series(rng.integers(0, 2, 200))
    p = rng.random(200)
    assert an.bootstrap_auc(y, p, n_boot=200) == an.bootstrap_auc(y, p, n_boot=200)


# Support tiers -------------------------------------------------------------------------

def test_support_tiers_cover_every_probability():
    p = pd.Series([0.0, 0.3, 0.5, 0.65, 0.8, 0.95, 1.0])
    tiers = an.assign_support_tier(p).astype(str).tolist()
    assert tiers == [
        "Early outreach", "Early outreach", "Early outreach",
        "Check-in", "Check-in",
        "Standard support", "Standard support",
    ]
