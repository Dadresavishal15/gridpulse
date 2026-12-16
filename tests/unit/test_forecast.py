import numpy as np
import pandas as pd
import pytest

from gridpulse.forecast import backtests, features, metrics, seasonal_naive, selection


def demand(hours=900):
    index = pd.date_range("2024-01-01", periods=hours, freq="h", tz="UTC")
    return pd.Series(np.arange(hours, dtype=float), index=index)


def test_features_exclude_current_and_future_observations():
    series = demand()
    original = features(series).iloc[250]
    series.iloc[250:] = 50000
    pd.testing.assert_series_equal(features(series).iloc[250], original)
    assert original["lag_168"] == 82
    assert original["mean_24"] == sum(range(226, 250)) / 24


def test_split_uses_validation_then_latest_test():
    windows = list(backtests(demand(1008), 4))
    assert [window.segment for window in windows] == ["validation"] * 3 + ["test"]
    assert all(window.history.index[-1] < window.actual.index[0] for window in windows)
    assert all(len(window.actual) == 168 for window in windows)


def test_backtests_skip_target_gaps():
    series = demand(1008)
    series.iloc[-2] = np.nan
    windows = list(backtests(series, 4))
    assert windows[-1].segment == "test"
    assert windows[-1].actual.index[-1] == series.index[-3]
    assert all(window.actual.notna().all() for window in windows)


def test_baseline_repeats_last_week():
    series = demand()
    assert seasonal_naive(series, 169).tolist() == [*series.iloc[-168:].tolist(), series.iloc[-168]]


def test_wape_and_mape_differ_on_zeros():
    result = metrics([10, 20, 0], [12, 16, 3])
    assert result["wape_pct"] == 30
    assert result["mape_pct"] == 20
    assert result["mae"] == 3
    assert result["rmse"] == pytest.approx(np.sqrt(29 / 3))


def test_zero_denominators_stay_absent():
    result = metrics([0, 0], [1, 1])
    assert result["wape_pct"] is None
    assert result["mape_pct"] is None


def test_metrics_refuse_inconsistent_arrays():
    with pytest.raises(ValueError):
        metrics([1], [1, 2])


def test_selection_ignores_test_metric():
    assert (
        selection(
            [
                ("seasonal_naive", "validation", {"wape_pct": 8, "mae": 20}),
                ("gradient_boosting", "validation", {"wape_pct": 6, "mae": 15}),
                ("gradient_boosting", "test", {"wape_pct": 90, "mae": 80}),
            ]
        )
        == "gradient_boosting"
    )
