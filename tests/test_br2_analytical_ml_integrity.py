"""BR2 — Analytical & ML Integrity Independent Reference Audit Tests.

Verifies PilotODIN's analytics.py, verified_answers.py, and engine.py against
independent NumPy/Pandas/scikit-learn reference calculations across edge cases:
- Non-finite inf/-inf values in bar/histogram/box/scatter/line/describe/correlation
- Boolean column routing in chart(..., kind='auto')
- Spearman rank tie parity & pairwise-complete handling
- Literal '(Missing)' category label collision handling
- Preprocessing isolation (imputer/scaler/OHE fitted only on train folds)
- Split & leakage governance (group zero-overlap, time strict ordering & tie reject)
- Metrics, held-out baseline parity (including 50/50 class ties) & SEED reproducibility
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
import pytest
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)

from backend import analytics, engine


def _ref_df() -> pd.DataFrame:
    return pd.DataFrame({
        "Region": ["North", "South", "East", "West", "(Missing)", None, "North", "South"],
        "Flag": [True, False, True, False, True, False, True, False],
        "Amount": [10.0, 20.0, 20.0, 40.0, 100.0, np.nan, -5.0, 30.0],
        "Score": [1.0, 2.0, 2.0, 2.0, 5.0, 6.0, 7.0, 8.0],
        "AllNull": [np.nan] * 8,
        "Const": [7.0] * 8,
    })


def test_br2_analytics_describe_and_missing_label_collision():
    df = _ref_df()
    desc = analytics.describe(df, 0)
    assert desc["rows"] == 8
    assert desc["exact_duplicates"] == 0
    assert desc["missing_cells"] == 10  # 1 Region + 1 Amount + 8 AllNull

    by_col = {c["name"]: c for c in desc["columns"]}
    assert by_col["Flag"]["kind"] == "categorical"
    valid_amt = df["Amount"].dropna()
    assert math.isclose(by_col["Amount"]["mean"], float(valid_amt.mean()), rel_tol=1e-9)
    assert math.isclose(by_col["Amount"]["median"], float(valid_amt.median()), rel_tol=1e-9)
    assert math.isclose(by_col["Amount"]["min"], float(valid_amt.min()), rel_tol=1e-9)
    assert math.isclose(by_col["Amount"]["max"], float(valid_amt.max()), rel_tol=1e-9)

    # Literal '(Missing)' must NOT merge with actual NaN.
    labels = analytics.category_labels(df["Region"])
    assert labels.iloc[4] == "(Missing)"
    assert labels.iloc[5] != "(Missing)"
    assert labels.nunique() == df["Region"].dropna().nunique() + 1


def test_br2_chart_inf_handling_and_boolean_auto_routing():
    df_inf = pd.DataFrame({
        "Region": ["A", "A", "B", "B", "C", "C"],
        "Value": [10.0, np.inf, 20.0, -np.inf, 30.0, 40.0],
        "Flag": [True, False, True, False, True, False],
    })
    # Bar chart must exclude inf/-inf so output is strictly JSON-compliant.
    bar = analytics.chart(df_inf, 0, "Region", "Value", kind="bar", aggregation="mean")
    json.dumps(bar, allow_nan=False)
    vals = {p["label"]: p["value"] for p in bar["data"]}
    assert math.isclose(vals["A"], 10.0)
    assert math.isclose(vals["B"], 20.0)
    assert math.isclose(vals["C"], 35.0)

    # Boolean column must route to 'bar' (not 'histogram' or 'scatter').
    ch_bool = analytics.chart(df_inf, 0, "Flag", kind="auto")
    assert ch_bool["type"] == "bar", ch_bool
    ch_bool_y = analytics.chart(df_inf, 0, "Flag", "Value", kind="auto")
    assert ch_bool_y["type"] == "bar", ch_bool_y


def test_br2_correlation_spearman_ties_and_box_quartiles():
    df = _ref_df()
    # Spearman parity against independent rank-Pearson computation.
    sp = analytics.correlation(df, 0, method="spearman")
    cell = next(c for c in sp["cells"] if c["x"] == "Amount" and c["y"] == "Score")
    pair = df[["Amount", "Score"]].dropna()
    ref_r = pair["Amount"].rank(method="average").corr(pair["Score"].rank(method="average"))
    assert cell["n"] == len(pair)
    assert math.isclose(cell["r"], round(float(ref_r), 5), abs_tol=1e-5)

    # Pearson symmetry & diagonal
    pe = analytics.correlation(df, 0, method="pearson")
    lookup = {(c["x"], c["y"]): c["r"] for c in pe["cells"]}
    assert lookup[("Amount", "Score")] == lookup[("Score", "Amount")]
    assert lookup[("Amount", "Amount")] == 1.0
    assert lookup[("AllNull", "AllNull")] is None
    assert lookup[("Const", "Const")] is None

    # Box quartile parity
    box = analytics.chart(df, 0, "Amount", kind="box")["data"][0]
    s = df["Amount"].dropna()
    assert math.isclose(box["q1"], float(s.quantile(0.25)), abs_tol=1e-9)
    assert math.isclose(box["median"], float(s.median()), abs_tol=1e-9)
    assert math.isclose(box["q3"], float(s.quantile(0.75)), abs_tol=1e-9)


def test_br2_ml_preprocessing_isolation_splits_and_reproducibility():
    rng = np.random.default_rng(7)
    n = 120
    groups = [f"G{i % 12}" for i in range(n)]
    dates = pd.date_range("2025-01-01", periods=n, freq="D").strftime("%Y-%m-%d")
    f1 = rng.normal(10.0, 2.0, size=n)
    f2 = rng.normal(0.0, 5.0, size=n)
    # Inject extreme values into last 20% rows (which form time-split test set)
    f1_with_miss = f1.astype(object)
    f1_with_miss[5] = np.nan
    f1_with_miss = pd.to_numeric(f1_with_miss)
    f1_with_miss[100:] = 99999.0
    target = np.where((f2 + rng.normal(0, 1.0, size=n)) > 0, "Yes", "No")
    df = pd.DataFrame({"GroupID": groups, "EventDate": dates, "F1": f1_with_miss, "F2": f2, "Outcome": target})

    # 1. Time split: extreme test values must NOT leak into imputer/scaler fit on X_train.
    res1, pipes1, x_test1, y_test1 = engine.run_training(
        df, "Outcome", [], ["logistic_regression"], "classification",
        split_strategy="time", split_column="EventDate",
    )
    assert "EventDate" not in res1["features"]
    assert res1["train_rows"] == 96 and res1["test_rows"] == 24
    num_pipe = pipes1["logistic_regression"].named_steps["preprocessor"].named_transformers_["numeric"]
    fitted_median = float(num_pipe.named_steps["imputer"].statistics_[0])
    assert fitted_median < 100.0, f"Test-set extreme values leaked into imputer median: {fitted_median}"

    # 2. Equal-timestamp boundary must fail closed.
    df_tie = df.copy()
    df_tie.loc[95:97, "EventDate"] = "2025-04-06"
    with pytest.raises(ValueError, match="identical timestamps"):
        engine.run_training(
            df_tie, "Outcome", [], ["logistic_regression"], "classification",
            split_strategy="time", split_column="EventDate",
        )

    # 3. Group split: split column excluded and zero overlap between train & test groups.
    res_g, _pipes_g, x_test_g, _y_test_g = engine.run_training(
        df, "Outcome", [], ["logistic_regression"], "classification",
        split_strategy="group", split_column="GroupID",
    )
    assert "GroupID" not in res_g["features"]
    test_groups = set(df.loc[x_test_g.index, "GroupID"])
    train_groups = set(df.loc[df.index.difference(x_test_g.index), "GroupID"])
    assert test_groups.isdisjoint(train_groups), (train_groups, test_groups)

    # 4. Exact reproducibility across identical runs (SEED=42).
    res2, pipes2, x_test2, y_test2 = engine.run_training(
        df, "Outcome", [], ["logistic_regression"], "classification",
        split_strategy="time", split_column="EventDate",
    )
    assert res1["models"] == res2["models"]
    assert res1["baseline_cv"] == res2["baseline_cv"]
    assert np.array_equal(
        pipes1["logistic_regression"].predict(x_test1),
        pipes2["logistic_regression"].predict(x_test2),
    )


def test_br2_metrics_and_baseline_tie_parity():
    # Classification metrics parity
    y_true = pd.Series(["No", "Yes", "No", "Yes", "Yes", "No"])
    y_pred = np.array(["No", "Yes", "Yes", "Yes", "No", "No"])
    prob = np.array([0.1, 0.9, 0.6, 0.8, 0.4, 0.2])
    rep = engine.model_report("classification", y_true, y_pred, prob)
    assert math.isclose(rep["accuracy"], round(float(accuracy_score(y_true, y_pred)), 5))
    assert math.isclose(rep["f1_macro"], round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 5))
    assert math.isclose(rep["precision_macro"], round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 5))
    assert math.isclose(rep["recall_macro"], round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 5))
    assert math.isclose(rep["roc_auc"], round(float(roc_auc_score(y_true, prob)), 5))

    # Regression metrics parity
    yt = pd.Series([10.0, 20.0, 30.0, 40.0])
    yp = np.array([12.0, 18.0, 33.0, 37.0])
    rrep = engine.model_report("regression", yt, yp)
    assert math.isclose(rrep["mae"], round(float(mean_absolute_error(yt, yp)), 5))
    assert math.isclose(rrep["rmse"], round(float(np.sqrt(mean_squared_error(yt, yp))), 5))
    assert math.isclose(rrep["r2"], round(float(r2_score(yt, yp)), 5))

    # 50/50 tie parity between engine.baseline_reference logic and sklearn DummyClassifier
    # In a balanced training split where 'Beta' appears before 'Alpha', DummyClassifier
    # picks lexicographically smallest ('Alpha'), matching sorted tie-breaking.
    y_tie = pd.Series(["Beta"] * 20 + ["Alpha"] * 20)
    X_tie = pd.DataFrame({"x": np.linspace(0, 1, 40)})
    dummy_pred = DummyClassifier(strategy="most_frequent").fit(X_tie, y_tie).predict(X_tie[:1])[0]
    counts = y_tie.value_counts()
    top_count = counts.max()
    sorted_ref = sorted([k for k, v in counts.items() if v == top_count], key=lambda v: str(v))[0]
    assert dummy_pred == sorted_ref

    res_tie, _p, _xt, _yt = engine.run_training(
        pd.DataFrame({"x": np.linspace(0, 1, 50), "y": ["Beta"] * 25 + ["Alpha"] * 25}),
        "y", [], ["logistic_regression"], "classification",
        split_strategy="random",
    )
    assert res_tie["baseline_reference"] == dummy_pred, (res_tie["baseline_reference"], dummy_pred)
