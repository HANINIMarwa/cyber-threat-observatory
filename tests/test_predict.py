import pandas as pd

from analysis import predict


def _series(n_days, slope=2.0):
    ds = pd.date_range("2026-06-01", periods=n_days)
    return pd.DataFrame({"ds": ds.date, "y": [10 + slope * i for i in range(n_days)]})


def test_refuses_short_history(monkeypatch):
    monkeypatch.setattr(predict, "daily_counts", lambda vector=None: _series(13))
    res = predict.fit_and_forecast("ransomware")
    assert res["status"] == "insufficient_data"
    assert res["n_days"] == 13


def test_forecasts_with_enough_history(monkeypatch):
    monkeypatch.setattr(predict, "daily_counts", lambda vector=None: _series(21))
    res = predict.fit_and_forecast(None, horizon_days=14)
    assert res["status"] == "ok"
    assert len(res["forecast"]) == 14
    assert abs(res["trend_per_week"] - 14.0) < 0.5      # pente 2/jour = 14/semaine
    assert (res["forecast"]["yhat"] >= 0).all()
