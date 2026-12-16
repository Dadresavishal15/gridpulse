"""Train, compare and persist seven-day regional electricity forecasts."""

import logging
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from gridpulse.warehouse import connect

LOG = logging.getLogger(__name__)
HORIZON = 168
FEATURES = (
    "lag_1",
    "lag_24",
    "lag_168",
    "mean_24",
    "mean_168",
    "hour_sin",
    "hour_cos",
    "weekday",
    "weekend",
    "month",
)
MODELS = {
    "seasonal_naive": "Repeat the previous 168 UTC hours",
    "gradient_boosting": "Recursive histogram gradient boosting with historical lags",
    "holt_winters": "Additive exponential smoothing with daily seasonality",
}


@dataclass
class Window:
    history: pd.Series
    actual: pd.Series
    segment: str


def metrics(actual, predicted) -> dict:
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    if actual.shape != predicted.shape or not actual.size:
        raise ValueError("Metrics require equal non-empty observed and predicted arrays")
    if not np.isfinite(actual).all() or not np.isfinite(predicted).all():
        raise ValueError("Metrics require finite values")
    error = np.abs(actual - predicted)
    total = np.abs(actual).sum()
    nonzero = actual != 0
    return {
        "samples": len(actual),
        "mae": float(error.mean()),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "wape_pct": float(100 * error.sum() / total) if total else None,
        "mape_pct": float(100 * np.mean(error[nonzero] / np.abs(actual[nonzero])))
        if nonzero.any()
        else None,
    }


def seasonal_naive(history: pd.Series, horizon: int) -> np.ndarray:
    if len(history) < HORIZON:
        raise ValueError("Seasonal naive requires a full week before the forecast origin")
    return np.resize(history.iloc[-HORIZON:].to_numpy(), horizon)


def features(series: pd.Series) -> pd.DataFrame:
    hour = series.index.hour
    weekday = series.index.dayofweek
    return pd.DataFrame(
        {
            "lag_1": series.shift(1),
            "lag_24": series.shift(24),
            "lag_168": series.shift(168),
            "mean_24": series.shift(1).rolling(24).mean(),
            "mean_168": series.shift(1).rolling(168).mean(),
            "hour_sin": np.sin(2 * np.pi * hour / 24),
            "hour_cos": np.cos(2 * np.pi * hour / 24),
            "weekday": weekday,
            "weekend": weekday >= 5,
            "month": series.index.month,
        },
        index=series.index,
    )


def gradient_boosting(history: pd.Series, horizon: int) -> np.ndarray:
    from threadpoolctl import threadpool_limits

    train = features(history).dropna()
    if len(train) < HORIZON:
        raise ValueError(
            "Gradient boosting requires at least one week of complete training features"
        )
    model = HistGradientBoostingRegressor(
        max_iter=125,
        max_leaf_nodes=24,
        early_stopping=False,
        random_state=930,
    )
    recent = history.iloc[-HORIZON:].copy()
    estimates = []
    with threadpool_limits(limits=2, user_api="openmp"):
        model.fit(train, history.loc[train.index])
        for _ in range(horizon):
            target = recent.index[-1] + pd.Timedelta(hours=1)
            recent.loc[target] = np.nan
            predicted = max(0.0, float(model.predict(features(recent).iloc[[-1]])[0]))
            recent.loc[target] = predicted
            recent = recent.iloc[-HORIZON:]
            estimates.append(predicted)
    return np.asarray(estimates)


def holt_winters(history: pd.Series, horizon: int) -> np.ndarray:
    # Additive seasonality also supports hours when load is zero.
    scale = max(1.0, float(history.mean()))
    fit = ExponentialSmoothing(
        history / scale,
        trend="add",
        damped_trend=True,
        seasonal="add",
        seasonal_periods=24,
        initialization_method="estimated",
    ).fit()
    if not fit.mle_retvals.success:
        raise ValueError("Holt-Winters optimizer did not converge")
    return np.maximum(0, scale * fit.forecast(horizon).to_numpy())


PREDICT = {
    "seasonal_naive": seasonal_naive,
    "gradient_boosting": gradient_boosting,
    "holt_winters": holt_winters,
}


def contiguous_tail(history: pd.Series) -> pd.Series:
    missing = np.flatnonzero(history.isna().to_numpy())
    return history.iloc[missing[-1] + 1 :] if missing.size else history


def backtests(series: pd.Series, folds: int):
    if folds < 2:
        raise ValueError("Forecasting requires validation and test windows")
    gaps = [-1, *np.flatnonzero(series.isna().to_numpy()), len(series)]
    windows = []
    for previous_gap, stop in reversed(list(zip(gaps[:-1], gaps[1:], strict=True))):
        first = previous_gap + 1
        while stop - first >= 3 * HORIZON and len(windows) < folds:
            split = stop - HORIZON
            windows.append(
                Window(
                    series.iloc[first:split],
                    series.iloc[split:stop],
                    "validation" if windows else "test",
                )
            )
            stop = split
        if len(windows) == folds:
            break
    yield from reversed(windows)


def selection(evaluations: list[tuple[str, str, dict]]) -> str:
    scores = {}
    for model in PREDICT:
        windows = [
            metric
            for name, segment, metric in evaluations
            if name == model and segment == "validation"
        ]
        if windows:
            wape = [row["wape_pct"] for row in windows]
            scores[model] = (
                float(np.mean(wape)) if all(value is not None for value in wape) else float("inf"),
                float(np.mean([row["mae"] for row in windows])),
            )
    if not scores:
        raise ValueError("No chronological validation windows were available for model selection")
    return min(scores, key=lambda model: (*scores[model], model))


def save_predictions(db, region: str, model: str, issue: datetime, targets, values, segment: str):
    with db.cursor() as cursor:
        cursor.executemany(
            "insert into dim_datetime(observed_at) values (%s) on conflict do nothing",
            [(time.to_pydatetime(),) for time in targets],
        )
        cursor.executemany(
            """insert into fact_forecast values (%s,%s,%s,%s,%s,%s)
               on conflict (region,model,issue_at,target_at) do update
               set prediction_mwh=excluded.prediction_mwh, segment=excluded.segment""",
            [
                (region, model, issue, target.to_pydatetime(), segment, float(value))
                for target, value in zip(targets, values, strict=True)
            ],
        )


def train(settings) -> dict:
    summary = {}
    if settings.pipeline["forecast_horizon_hours"] != HORIZON:
        raise ValueError("This project uses a 168-hour holdout")
    with connect() as db:
        db.execute("select pg_advisory_xact_lock(730930)")
        with db.cursor() as cursor:
            cursor.executemany(
                "insert into dim_forecast_model values (%s,%s) on conflict do nothing",
                list(MODELS.items()),
            )
        for region in settings.regions:
            rows = db.execute(
                """select observed_at, demand_mwh, eia_forecast_mwh from gold.mart_hourly_demand
                   where region=%s order by observed_at""",
                (region,),
            ).fetchall()
            if not rows:
                summary[region] = {"status": "no_observations"}
                continue
            frame = pd.DataFrame(rows, columns=["observed_at", "actual", "eia"])
            frame["observed_at"] = pd.to_datetime(frame["observed_at"], utc=True)
            frame = frame.set_index("observed_at").asfreq("h")
            series = frame["actual"].astype(float)
            windows = list(backtests(series, settings.pipeline["forecast_backtests"]))
            if {window.segment for window in windows} != {"validation", "test"}:
                summary[region] = {"status": "insufficient_contiguous_hours"}
                continue
            evaluations = []
            output = []
            for window in windows:
                issue = window.history.index[-1].to_pydatetime()
                for model, predict in PREDICT.items():
                    values = predict(window.history, HORIZON)
                    score = metrics(window.actual, values)
                    evaluations.append((model, window.segment, score))
                    output.append(
                        {
                            "model": model,
                            "segment": window.segment,
                            "issue_at": issue.isoformat(),
                            **score,
                        }
                    )
                    save_predictions(
                        db, region, model, issue, window.actual.index, values, window.segment
                    )
                    db.execute(
                        """insert into fact_forecast_evaluation values (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                           on conflict (region,model,issue_at) do update set
                           segment=excluded.segment,samples=excluded.samples,mae=excluded.mae,
                           rmse=excluded.rmse,wape_pct=excluded.wape_pct,mape_pct=excluded.mape_pct""",
                        (
                            region,
                            model,
                            issue,
                            window.segment,
                            score["samples"],
                            score["mae"],
                            score["rmse"],
                            score["wape_pct"],
                            score["mape_pct"],
                        ),
                    )
                benchmark = frame.loc[window.actual.index, "eia"].astype(float)
                if benchmark.notna().all():
                    score = metrics(window.actual, benchmark)
                    first_target, last_target = window.actual.index[[0, -1]].to_pydatetime()
                    db.execute(
                        """insert into fact_eia_benchmark values (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                           on conflict (region,first_target_at,last_target_at) do update
                           set segment=excluded.segment,samples=excluded.samples,mae=excluded.mae,
                           rmse=excluded.rmse,wape_pct=excluded.wape_pct,mape_pct=excluded.mape_pct""",
                        (region, first_target, last_target, window.segment, *score.values()),
                    )
                    output.append(
                        {
                            "model": "eia_published",
                            "segment": window.segment,
                            "start_target_at": window.actual.index[0].isoformat(),
                            **score,
                        }
                    )
            best_model = selection(evaluations)
            history = contiguous_tail(series)
            if len(history) < 2 * HORIZON:
                summary[region] = {
                    "status": "evaluated",
                    "selected_model": best_model,
                    "windows": output,
                    "future_status": "insufficient_contiguous_recent_hours",
                }
                continue
            origin = history.index[-1].to_pydatetime()
            targets = pd.date_range(
                pd.Timestamp(origin) + pd.Timedelta(hours=1), periods=HORIZON, freq="h"
            )
            save_predictions(
                db,
                region,
                best_model,
                origin,
                targets,
                PREDICT[best_model](history, HORIZON),
                "future",
            )
            db.execute(
                """insert into forecast_selection values (%s,%s,%s)
                   on conflict (region) do update set model=excluded.model,
                   selected_at=excluded.selected_at""",
                (region, best_model, origin),
            )
            summary[region] = {"status": "trained", "selected_model": best_model, "windows": output}
            LOG.info(
                "event=forecast_trained region=%s selected=%s windows=%d",
                region,
                best_model,
                len(windows),
            )
    return summary
