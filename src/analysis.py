# Decisions made:
    # Statistics and modeling functions live here, not in analysis.ipynb.
    # This keeps the notebook readable as a story, and the functions can be tested and reused on future applicants.
    # Every random step uses the same seed, so results are the same on every run.
    # Models are judged on people they never saw during training, so results aren't inflated by overfitting.
    # Support tiers are a starting proposal for faculty to adjust, not fixed rules.

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from statsmodels.stats.proportion import proportion_confint

from src import config

# Seed for every random step (cross-validation folds and bootstrap samples).
RANDOM_STATE = 42

# MCAT measures from the mcat_summary view, tested as predictors of graduation.
MCAT_FEATURES = ["mcat_first", "mcat_last", "mcat_max", "mcat_mean", "mcat_change", "mcat_attempts"]

# Readable names for each column, used in tables and charts.
FEATURE_LABELS = {
    "mcat_first": "First-attempt score",
    "mcat_last": "Most recent score",
    "mcat_max": "Highest score",
    "mcat_mean": "Average score",
    "mcat_change": "Change, first to last",
    "mcat_attempts": "Number of attempts",
    "rural": "Rural background",
    "service_area": "From service area",
}

# Support tiers for incoming students, by predicted chance of graduating.
# Each tier is (lowest probability, highest probability, label).
SUPPORT_TIERS = [
    (0.0, 0.5, "Early outreach"),
    (0.5, 0.8, "Check-in"),
    (0.8, 1.0, "Standard support"),
]


# Loading and setup ---------------------------------------------------------------

def load_analysis_dataset(db_path: Path = config.DB_PATH) -> pd.DataFrame:
    # Read the analysis_dataset view. Flags stay as 0/1 numbers, so their mean is a rate.
    with closing(sqlite3.connect(db_path)) as conn:
        return pd.read_sql_query("SELECT * FROM analysis_dataset", conn)


def cv_splitter(n_splits: int = 5) -> StratifiedKFold:
    # Split the data into folds for cross-validation.
    # Each fold keeps the same mix of graduates and non-graduates as the full data.
    return StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=RANDOM_STATE)


# Group comparisons ---------------------------------------------------------------

def compare_rates(df: pd.DataFrame, group: str, outcome: str) -> tuple[pd.DataFrame, float]:
    # Rate of the outcome for each group, with a 95% confidence interval (Wilson method).
    # Also returns the chi-square p-value, which tests whether the rates differ by more than chance.
    data = df.dropna(subset=[outcome])
    summary = data.groupby(group)[outcome].agg(n="size", successes="sum")
    summary["rate"] = summary["successes"] / summary["n"]
    low, high = proportion_confint(summary["successes"], summary["n"], method="wilson")
    summary["ci_low"], summary["ci_high"] = low, high

    _, p_value, _, _ = stats.chi2_contingency(pd.crosstab(data[group], data[outcome]))
    return summary, p_value


def odds_ratio_table(fitted_logit) -> pd.DataFrame:
    # Odds ratios from a fitted logistic regression, with 95% confidence intervals and p-values.
    # The intercept is dropped, since it isn't a predictor.
    ci = fitted_logit.conf_int()
    table = pd.DataFrame({
        "odds_ratio": np.exp(fitted_logit.params),
        "ci_low": np.exp(ci[0]),
        "ci_high": np.exp(ci[1]),
        "p_value": fitted_logit.pvalues,
    })
    return table.drop(index="Intercept")


# Model evaluation ----------------------------------------------------------------

def cv_probabilities(model, X: pd.DataFrame, y: pd.Series) -> np.ndarray:
    # Predicted chance of graduating for each person, from a model that never saw that person.
    # This keeps the evaluation honest, since a model always looks better on its own training data.
    return cross_val_predict(clone(model), X, y, cv=cv_splitter(), method="predict_proba")[:, 1]


def bootstrap_auc(y: pd.Series, p: np.ndarray, n_boot: int = 2000) -> tuple[float, float, float]:
    # AUC with a 95% confidence interval from bootstrap resampling.
    rng = np.random.default_rng(RANDOM_STATE)
    y, p = np.asarray(y), np.asarray(p)
    samples = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(y), len(y))
        # AUC needs both graduates and non-graduates in the sample. Samples with only one are skipped.
        if y[idx].min() != y[idx].max():
            samples.append(roc_auc_score(y[idx], p[idx]))
    low, high = np.percentile(samples, [2.5, 97.5])
    return roc_auc_score(y, p), low, high


def compare_feature_sets(
    model, df: pd.DataFrame, outcome: str, feature_sets: dict[str, list[str]]
) -> pd.DataFrame:
    # Cross-validated AUC, with a confidence interval, for each named set of features.
    rows = []
    for name, features in feature_sets.items():
        p = cv_probabilities(model, df[features], df[outcome])
        auc, low, high = bootstrap_auc(df[outcome], p)
        rows.append({"features": name, "auc": auc, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows).set_index("features")


def calibration_table(y: pd.Series, p: np.ndarray, n_bins: int = 5) -> pd.DataFrame:
    # Predicted vs actual graduation rate, in equal-sized groups ordered by predicted chance.
    # If the model is well calibrated, the two rates are close in every group.
    data = pd.DataFrame({"y": np.asarray(y), "p": p})
    data["bin"] = pd.qcut(data["p"], n_bins, labels=False, duplicates="drop")
    return data.groupby("bin").agg(
        predicted=("p", "mean"), observed=("y", "mean"), n=("y", "size")
    )


# Fairness and support tiers ------------------------------------------------------

def group_error_rates(
    df: pd.DataFrame, group: str, y: str, p: str, threshold: float = 0.5
) -> pd.DataFrame:
    # Fairness check. Shows whether the model works equally well for each group.
    # wrongly_flagged: share of students who graduated but were predicted not to.
    # They would get outreach they didn't need, and could face stigma.
    # missed: share of students who did not graduate but were predicted to. They would never be offered support.
    rows = []
    for level, d in df.groupby(group):
        flagged = d[p] < threshold
        graduated = d[y] == 1
        rows.append({
            group: level,
            "n": len(d),
            "auc": roc_auc_score(d[y], d[p]),
            "predicted_rate": d[p].mean(),
            "observed_rate": d[y].mean(),
            "wrongly_flagged": (flagged & graduated).sum() / graduated.sum(),
            "missed": (~flagged & ~graduated).sum() / (~graduated).sum(),
        })
    return pd.DataFrame(rows).set_index(group)


def assign_support_tier(p: pd.Series) -> pd.Series:
    # Map each predicted chance of graduating to a support tier from SUPPORT_TIERS.
    edges = [low for low, _, _ in SUPPORT_TIERS] + [SUPPORT_TIERS[-1][1]]
    labels = [label for _, _, label in SUPPORT_TIERS]
    return pd.cut(p, bins=edges, labels=labels, include_lowest=True)
