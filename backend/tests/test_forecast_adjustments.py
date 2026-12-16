import numpy as np
import pandas as pd

from app import cashflow, forecast, ingest, sample


def _sales(days=800, seed=1):
    rng = np.random.default_rng(seed)
    end = pd.Timestamp("2026-12-08")
    d = pd.date_range(end=end, periods=days)
    q = rng.poisson(5, days).astype(float)
    return pd.DataFrame({"date": d, "sku": "A", "quantity": q, "unit_price": 100.0, "unit_cost": 60.0})


def test_returns_reduce_same_day_sales():
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-01-01", "2026-01-01", "2026-01-02"]),
            "sku": ["A", "A", "A"],
            "quantity": [10.0, -4.0, 5.0],
        }
    )
    out = ingest._net_returns(df)
    assert abs(out[out.date == "2026-01-01"].quantity.sum() - 6.0) < 1e-9
    assert out[out.date == "2026-01-02"].quantity.sum() == 5.0


def test_festival_factor_noop_on_short_history():
    s = _sales(days=200)
    assert (forecast.festival_factors(s, 30) == 1.0).all()


def test_festival_factor_learns_christmas_lift():
    s = _sales()
    xmas = s.date.dt.month.eq(12) & s.date.dt.day.between(22, 28)
    s.loc[xmas, "quantity"] *= 3
    f = forecast.festival_factors(s, 30)  # 9 Dec -> 7 Jan covers Christmas 2026
    assert f.max() > 1.3 and f.min() == 1.0


def _cf(**kw):
    s, _, _ = sample.generate()
    s = ingest.clean("sales", s)
    fc = forecast.forecast_all(s, 90)
    start = s.date.max() + pd.Timedelta(days=1)
    return cashflow.project(s, None, fc, forecast.prices(s), start, 90, 1_000_000, 7, **kw)


def test_gst_and_emi_lower_cash():
    base = _cf()
    r = _cf(gst_rate=18, loan_emi=20000)
    assert r["emi_total"] == 60000
    assert r["gst_total"] > 0
    assert r["balance"][-1] < base["balance"][-1]
