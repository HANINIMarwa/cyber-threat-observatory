"""
analysis/predict.py
-------------------
First predictive model: near-term trend forecast of daily incident counts,
per threat vector.

MODEL CHOICE (defend this in the rapport):
A deliberately simple, interpretable pipeline — linear regression on time +
day-of-week features, with a Poisson variant as an option. For a stakeholder
report ("phishing attempts are trending +15% month-over-month"), an explainable
model beats a black box. Fancier models (ARIMA/Prophet/LSTM) only make sense
once you have months of history — flag them as perspectives, not Phase-2 work.

HONEST LIMITATION: with only days/weeks of collected data, forecasts are
indicative, not reliable. Say this explicitly to your encadrants; it shows
statistical maturity, and the model improves automatically as history accumulates.

Run standalone:  python -m analysis.predict
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, PoissonRegressor
from sklearn.metrics import mean_absolute_error

from analysis.stats import daily_counts


def make_features(df: pd.DataFrame) -> pd.DataFrame:
    """ds (date) -> numeric features: t (days since start), day-of-week one-hot."""
    out = df.copy()
    out["ds"] = pd.to_datetime(out["ds"])
    out["t"] = (out["ds"] - out["ds"].min()).dt.days
    out["dow"] = out["ds"].dt.dayofweek
    dow = pd.get_dummies(out["dow"], prefix="dow")
    return pd.concat([out, dow], axis=1)


def fit_and_forecast(vector: str | None = None,
                     horizon_days: int = 14,
                     model_kind: str = "linear") -> dict:
    """Fit on history, forecast the next `horizon_days`. Returns dict with
    model metrics + forecast DataFrame (ds, yhat)."""
    hist = daily_counts(vector)
    if len(hist) < 14:
        return {"status": "insufficient_data",
                "message": f"Only {len(hist)} days of history — need >= 14. "
                           "Keep the DAG running and retry later.",
                "n_days": len(hist)}

    feats = make_features(hist)
    feature_cols = ["t"] + [c for c in feats.columns if c.startswith("dow_")]
    X, y = feats[feature_cols].values, feats["y"].values

    model = PoissonRegressor(max_iter=300) if model_kind == "poisson" else LinearRegression()
    model.fit(X, y)

    # in-sample MAE — honest but optimistic; switch to a train/test split
    # once there is > 1 month of history
    mae = mean_absolute_error(y, model.predict(X))

    last = feats["ds"].max()
    future = pd.DataFrame({"ds": pd.date_range(last + pd.Timedelta(days=1), periods=horizon_days)})
    future["y"] = 0
    ff = make_features(pd.concat([hist, future], ignore_index=True)).tail(horizon_days)
    for c in feature_cols:
        if c not in ff.columns:
            ff[c] = 0
    yhat = np.clip(model.predict(ff[feature_cols].values), 0, None)

    trend_per_week = float(model.coef_[0] * 7) if hasattr(model, "coef_") else None

    return {
        "status": "ok",
        "vector": vector or "ALL",
        "n_days_history": len(hist),
        "mae_in_sample": round(float(mae), 2),
        "trend_per_week": round(trend_per_week, 2) if trend_per_week is not None else None,
        "forecast": pd.DataFrame({"ds": ff["ds"].dt.date.values, "yhat": yhat.round(1)}),
    }


if __name__ == "__main__":
    for vector in (None, "phishing", "ransomware", "malware", "vulnerability"):
        res = fit_and_forecast(vector)
        name = vector or "ALL"
        if res["status"] != "ok":
            print(f"[{name}] {res['message']}")
            continue
        print(f"\n[{name}] history={res['n_days_history']}d  "
              f"MAE={res['mae_in_sample']}  trend={res['trend_per_week']:+.2f}/week")
        print(res["forecast"].to_string(index=False))
