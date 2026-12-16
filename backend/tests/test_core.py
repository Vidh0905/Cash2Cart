import numpy as np
import pandas as pd

from app import cashflow, forecast, ingest, inventory, sample


def _sales():
    s, _, _ = sample.generate(n_skus=5, days=200)
    return ingest.clean("sales", s)


def test_ingest_aliases_and_default_cost():
    df = pd.DataFrame(
        {
            "InvoiceDate": pd.date_range("2024-01-01", periods=70).strftime("%Y-%m-%d"),
            "StockCode": "A1",
            "Quantity": 2,
            "Price": 100.0,
        }
    )
    out = ingest.clean("sales", df)
    assert list(out.columns) == ["date", "sku", "quantity", "unit_price", "unit_cost"]
    assert abs(out.unit_cost.iloc[0] - 70.0) < 1e-9


def test_forecast_nonneg_and_length():
    sales = _sales()
    fc = forecast.forecast_all(sales, 30)
    assert len(fc) == 5
    for f in fc.values():
        assert len(f["fc"]) == 30 and (f["fc"] >= 0).all()


def test_backtest_metrics():
    r = forecast.backtest_all(_sales())
    assert r["mean_wape_model"] is not None and r["mean_wape_naive"] is not None


def test_inventory_status_and_qty():
    fc = {"A": {"fc": np.full(30, 10.0), "sigma": 2.0, "method": "x"}}
    prices = pd.DataFrame({"price": [100.0], "cost": [70.0]}, index=["A"])
    start = pd.Timestamp("2025-01-01")
    low = pd.DataFrame([{"sku": "A", "current_stock": 5, "lead_time_days": 7}])
    r = inventory.plan(low, fc, prices, start)[0]
    assert r["status"] == "critical" and r["order_qty"] > 0
    high = pd.DataFrame([{"sku": "A", "current_stock": 10000, "lead_time_days": 7}])
    r = inventory.plan(high, fc, prices, start)[0]
    assert r["status"] == "overstock" and r["order_qty"] == 0


def test_cashflow_balance_consistent():
    sales = _sales()
    fc = forecast.forecast_all(sales, 60)
    pr = forecast.prices(sales)
    start = sales.date.max() + pd.Timedelta(days=1)
    cf = cashflow.project(sales, None, fc, pr, start, 60, 100000.0, 5)
    assert abs(cf["balance"][-1] - (100000.0 + sum(cf["net"]))) < 100
    assert len(cf["balance"]) == 60
