import numpy as np
import pandas as pd

from app import db, forecast, inventory


def test_normalize_url_names_the_psycopg2_driver():
    assert db.normalize_url("postgres://u:p@h/db") == "postgresql+psycopg2://u:p@h/db"
    assert db.normalize_url("postgresql://u:p@h/db?sslmode=require") == "postgresql+psycopg2://u:p@h/db?sslmode=require"
    assert db.normalize_url("postgresql+psycopg2://u:p@h/db") == "postgresql+psycopg2://u:p@h/db"
    assert db.normalize_url("sqlite:///x.db") == "sqlite:///x.db"


def test_safety_sigma_defaults_to_interval_sigma():
    # SAFETY_K defaults to SIGMA_K, so safety stock behaves exactly as before unless tuned
    assert abs(forecast.safety_sigma(10.0) - 10.0 * forecast.SAFETY_K / forecast.SIGMA_K) < 1e-9


def test_plan_safety_stock_scales_with_safety_k(monkeypatch):
    fc = {"A": {"fc": np.full(30, 10.0), "sigma": 4.0, "method": "x"}}
    prices = pd.DataFrame({"price": [100.0], "cost": [60.0]}, index=["A"])
    inv = pd.DataFrame([{"sku": "A", "current_stock": 50, "lead_time_days": 7}])
    start = pd.Timestamp("2026-01-01")
    monkeypatch.setattr(forecast, "SAFETY_K", forecast.SIGMA_K)
    base = inventory.plan(inv, fc, prices, start)[0]["safety_stock"]
    monkeypatch.setattr(forecast, "SAFETY_K", forecast.SIGMA_K * 2)
    doubled = inventory.plan(inv, fc, prices, start)[0]["safety_stock"]
    assert abs(doubled - 2 * base) < 0.2
