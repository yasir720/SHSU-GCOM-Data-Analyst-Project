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


def test_custom_support_tiers_move_the_cutoffs():
    p = pd.Series([0.2, 0.45, 0.7, 0.95])
    tiers = an.assign_support_tier(p, an.support_tiers(0.4, 0.9)).astype(str).tolist()
    assert tiers == ["Early outreach", "Check-in", "Check-in", "Standard support"]


def test_support_tiers_reject_cutoffs_out_of_order():
    with pytest.raises(ValueError):
        an.support_tiers(0.8, 0.5)


# Outreach trade-off and fairness ----------------------------------------------------

def test_outreach_tradeoff_counts_flagged_students():
    # Two students failed out (p = 0.2, 0.6) and two graduated (p = 0.4, 0.9). Cut-off 0.5 flags 0.2 and 0.4.
    y = pd.Series([0, 0, 1, 1])
    p = np.array([0.2, 0.6, 0.4, 0.9])
    row = an.outreach_tradeoff(y, p, [0.5]).iloc[0]
    assert row["share_flagged"] == pytest.approx(0.5)
    assert row["caught"] == pytest.approx(0.5)
    assert row["graduates_flagged"] == pytest.approx(0.5)


def test_group_error_rates_handles_a_group_with_only_graduates():
    df = pd.DataFrame({"group": [0, 0, 0, 1, 1], "y": [1, 0, 1, 1, 1], "p": [0.9, 0.3, 0.4, 0.8, 0.6]})
    table = an.group_error_rates(df, "group", "y", "p")
    assert table.loc[0, "auc"] == pytest.approx(1.0)
    assert np.isnan(table.loc[1, "auc"])
    assert np.isnan(table.loc[1, "missed"])
    assert table.loc[1, "wrongly_flagged"] == pytest.approx(0.0)


# Final models ------------------------------------------------------------------------

def test_score_applicants_predicts_for_students_and_current_applicants():
    rng = np.random.default_rng(0)
    n_prev, n_cur = 200, 20
    mcat = rng.integers(495, 520, n_prev + n_cur)
    admitted = (mcat[:n_prev] + rng.normal(0, 4, n_prev) > 507).astype(float)
    graduated = np.where(admitted == 1, (mcat[:n_prev] + rng.normal(0, 4, n_prev) > 507).astype(float), np.nan)
    df = pd.DataFrame({
        "user_id": range(n_prev + n_cur),
        "cohort": ["previous"] * n_prev + ["current"] * n_cur,
        "mcat_max": mcat,
        "mcat_attempts": rng.integers(1, 5, n_prev + n_cur),
        "rural": rng.integers(0, 2, n_prev + n_cur),
        "service_area": rng.integers(0, 2, n_prev + n_cur),
        "admitted": np.concatenate([admitted, [np.nan] * n_cur]),
        "graduated": np.concatenate([graduated, [np.nan] * n_cur]),
    })
    scored = an.score_applicants(df)
    current = scored["cohort"] == "current"
    assert scored.loc[scored["graduated"].notna() | current, "p_graduate"].between(0, 1).all()
    assert scored.loc[current, "p_admit"].between(0, 1).all()
    assert scored.loc[~current, "p_admit"].isna().all()
    assert "p_graduate" not in df.columns
