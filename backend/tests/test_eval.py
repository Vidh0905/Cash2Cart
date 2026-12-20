import numpy as np
import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

from app import cashflow, evaluation, forecast, ingest, sample


def _sales(n=4, days=220):
    s, _, _ = sample.generate(n_skus=n, days=days)
    return ingest.clean("sales", s)


def test_metrics_known_values():
    a, f = np.array([10.0, 10.0]), np.array([8.0, 14.0])
    assert abs(evaluation.wape(a, f) - 0.30) < 1e-9
    assert abs(evaluation.bias(a, f) - 0.10) < 1e-9
    train = np.arange(30, dtype=float)  # seasonal-naive scale = 7
    assert abs(evaluation.mase(np.array([1.0, 1.0]), np.array([8.0, 8.0]), train) - 1.0) < 1e-9


def test_origins_non_overlapping_and_inside_series():
    o = evaluation.origins(200, 14, 4)
    assert o == [144, 158, 172, 186] and o[-1] + 14 == 200


def test_classify_demand():
    assert forecast.classify_demand(np.tile([5, 6, 5, 7, 6, 5, 6], 20)) == "smooth"
    sparse = np.zeros(140)
    sparse[::10] = 3
    assert forecast.classify_demand(sparse) in ("intermittent", "lumpy")
    assert forecast.classify_demand(np.zeros(50)) == "none"


def test_fit_forecast_uses_holt_winters_and_nonneg():
    sparse = np.zeros(140)
    sparse[::9] = 4
    fc, sigma, method = forecast.fit_forecast(sparse, 14)
    assert method == "holt_winters"
    assert np.isfinite(fc).all() and (fc >= 0).all() and sigma >= 0


def test_lumpy_weekly_pattern_learned():
    # Mon-Fri 10 units, Sat-Sun 0: Holt-Winters learns the week
    vals = np.tile([10, 10, 10, 10, 10, 0, 0], 20).astype(float)
    assert forecast.classify_demand(vals) in ("intermittent", "lumpy")
    fc, sigma, method = forecast.fit_forecast(vals, 14)
    assert method == "holt_winters" and (fc >= 0).all()


def test_short_history_falls_back_to_moving_average():
    fc, sigma, method = forecast.fit_forecast(np.array([3.0] * 20), 7)
    assert method == "moving_avg" and len(fc) == 7


def test_festival_report_hides_weak_lifts():
    days = pd.date_range("2024-01-01", periods=800)
    flat = pd.DataFrame({"date": days, "sku": "A", "quantity": 10.0})
    assert forecast.festival_report(flat, 400) == []


def test_cross_validate_shape_and_sanity():
    r = evaluation.cross_validate(_sales(), horizon=14, folds=3, models=["snaive", "ma28", "holt_winters", "auto"])
    assert r["n_skus"] == 4
    assert set(r["models"]) == {"snaive", "ma28", "holt_winters", "auto"}
    for m in r["models"].values():
        assert m["wape"] >= 0
    assert 0 <= r["coverage80"]["overall"] <= 1


def test_policy_fill_rate_bounded():
    r = evaluation.policy_eval(_sales(n=2, days=200), sim_days=56)
    assert r["n_skus"] >= 1
    for k in ("model", "baseline"):
        assert 0 <= r[k]["fill_rate"] <= 1 and r[k]["avg_units_on_hand"] >= 0


def test_ingest_reports_sku_cap(monkeypatch):
    monkeypatch.setattr(ingest, "MAX_SKUS", 2)
    out = ingest.clean("sales", sample.generate(n_skus=5, days=100)[0])
    assert out.attrs["report"]["skus"] == 2 and out.attrs["report"]["skus_dropped"] == 3


@settings(max_examples=25, deadline=None)
@given(st.lists(st.floats(min_value=0, max_value=500, allow_nan=False), min_size=30, max_size=120), st.integers(1, 30))
def test_property_forecast_never_negative_or_nan(vals, h):
    fc, sigma, _ = forecast.fit_forecast(np.array(vals), h)
    assert len(fc) == h and np.isfinite(fc).all() and (fc >= 0).all() and sigma >= 0


@settings(max_examples=10, deadline=None)
@given(st.floats(0, 1e6), st.integers(0, 10), st.integers(0, 20))
def test_property_balance_is_opening_plus_net(opening, delay, qty):
    sales = _sales(n=2, days=120)
    fc = forecast.forecast_all(sales, 30)
    pr = forecast.prices(sales)
    start = sales.date.max() + pd.Timedelta(days=1)
    sku = next(iter(fc))
    orders = [{"sku": sku, "qty": qty, "arrive": 3, "pay": 0}] if qty else None
    cf = cashflow.project(sales, None, fc, pr, start, 30, opening, delay, orders)
    assert abs(cf["balance"][-1] - (opening + sum(cf["net"]))) < 100
