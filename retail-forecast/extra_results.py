"""Forecast weekly net sales by category, 13 weeks ahead.

Model: ridge regression on log sales with a linear trend and Fourier terms for yearly seasonality
(captures the holiday peak), fit per category. It is checked against a seasonal-naive baseline
(same week last year) on a 13-week holdout before the final fit.
"""
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

HORIZON = 13
K = 8   # Fourier pairs for 52-week seasonality


def features(t: np.ndarray) -> np.ndarray:
    cols = [t / 52.0]
    for k in range(1, K + 1):
        cols += [np.sin(2 * np.pi * k * t / 52.18), np.cos(2 * np.pi * k * t / 52.18)]
    return np.column_stack(cols)


def fit_predict(y: np.ndarray, t_train: np.ndarray, t_pred: np.ndarray) -> np.ndarray:
    m = Ridge(alpha=0.5).fit(features(t_train), np.log(y))
    return np.exp(m.predict(features(t_pred)))


def mape(actual, pred):
    return float(np.mean(np.abs(actual - pred) / actual) * 100)


def extra(conn):
    df = pd.read_sql("SELECT category, week_start, SUM(net_sales) AS sales FROM v_sales GROUP BY 1, 2", conn)
    backtest, forecast = [], []
    for cat, g in df.groupby("category"):
        g = g.sort_values("week_start")
        y = g["sales"].to_numpy()
        t = np.arange(len(y), dtype=float)
        # holdout: last 13 weeks
        tr, te = slice(0, len(y) - HORIZON), slice(len(y) - HORIZON, len(y))
        pred = fit_predict(y[tr], t[tr], t[te])
        naive = y[len(y) - HORIZON - 52: len(y) - 52]
        backtest.append({"category": cat, "model_mape": round(mape(y[te], pred), 1),
                         "seasonal_naive_mape": round(mape(y[te], naive), 1)})
        # final fit, forecast next 13 weeks
        t_f = np.arange(len(y), len(y) + HORIZON, dtype=float)
        fc = fit_predict(y, t, t_f)
        last = pd.Timestamp(g["week_start"].iloc[-1])
        for i, v in enumerate(fc):
            forecast.append({"category": cat, "week_start": (last + pd.Timedelta(weeks=i + 1)).strftime("%Y-%m-%d"),
                             "forecast": round(float(v), 0)})
    fdf = pd.DataFrame(forecast)
    total = fdf.groupby("week_start", as_index=False)["forecast"].sum()
    return {
        "forecast_backtest": backtest,
        "forecast_by_category": forecast,
        "forecast_total": total.round(0).to_dict("records"),
    }
