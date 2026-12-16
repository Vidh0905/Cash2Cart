import io

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import festivals, forecast, ingest, inventory, sample
from app.main import app

c = TestClient(app)
PW = "StrongPass123!"


def _auth(email):
    r = c.post("/api/signup", json={"email": email, "password": PW})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def _csv(df):
    return io.BytesIO(df.to_csv(index=False).encode())


def _sales(days=200, skus=("A", "B", "C", "D"), seed=1, qty=5.0):
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-01-01", periods=days)
    rows = [
        {"date": d, "sku": s, "quantity": float(rng.poisson(qty)) + 1, "unit_price": 100.0, "unit_cost": 60.0}
        for d in dates
        for s in skus
    ]
    return pd.DataFrame(rows)


# ---------- stockout-aware demand ----------
def test_stockout_zeros_are_imputed_not_learned():
    s = _sales(120, ("A",))
    gap = pd.date_range(s.date.max() - pd.Timedelta(days=20), periods=14)
    s = s[~s.date.isin(gap)]
    end = s.date.max()
    plain = forecast.daily_series(s, "A", end)
    fixed = forecast.daily_series(s, "A", end, stockout_days=list(gap))
    assert plain[gap].sum() == 0
    assert fixed[gap].mean() > 3  # imputed near the normal ~6 a day
    assert fixed.sum() > plain.sum()


def test_stockout_zero_with_actual_sales_is_kept():
    s = _sales(60, ("A",))
    d = s.date.iloc[10]  # stock record says 0 but it did sell: trust the sale
    y = forecast.daily_series(s, "A", s.date.max(), stockout_days=[d])
    assert y[d] == s[s.date == d].quantity.sum()


def test_forecast_higher_when_stockouts_marked():
    s = _sales(150, ("A", "B"))
    gap = pd.date_range(s.date.max() - pd.Timedelta(days=27), periods=28)
    s = s[~((s.sku == "A") & s.date.isin(gap))]
    base = forecast.forecast_all(s, 30)["A"]["fc"].mean()
    adj = forecast.forecast_all(s, 30, stockouts={"A": list(gap)})
    assert adj["A"]["fc"].mean() > base
    assert adj["A"]["censored_days"] == 28


# ---------- cold start ----------
def test_cold_start_borrows_from_similar_products():
    s = _sales(120, ("A", "B", "C", "D"))
    new = pd.DataFrame(
        {
            "date": pd.date_range(s.date.max() - pd.Timedelta(days=4), periods=5),
            "sku": "NEW",
            "quantity": 1.0,
            "unit_price": 100.0,
            "unit_cost": 60.0,
        }
    )
    fc = forecast.forecast_all(pd.concat([s, new], ignore_index=True), 30)
    assert fc["NEW"]["method"] == "cold_start"
    # own data says ~1/day, peers ~6/day; 5 days of history -> mostly peer
    assert 3 < fc["NEW"]["fc"].mean() < 6.5
    assert fc["NEW"]["sigma"] > 0


# ---------- festivals ----------
def test_every_festival_resolves_for_2026():
    seen = {k for k, _, _ in festivals.windows("2026-01-01", "2026-12-31")}
    assert seen == set(festivals.ALL_KEYS)


def test_navratri_ends_before_dussehra():
    nav = [d for d, k in festivals.point_days("2026-01-01", "2026-12-31") if k == "navratri"][0]
    dus = [d for d, k in festivals.point_days("2026-01-01", "2026-12-31") if k == "dussehra"][0]
    assert (dus - nav).days == 9


def test_raksha_lift_applies_when_in_horizon():
    dates = pd.date_range("2024-01-01", "2026-08-10")
    q = np.full(len(dates), 4.0)
    for d, _ in festivals.point_days(dates[0], dates[-1], ["raksha_bandhan"]):
        q[(dates >= d - pd.Timedelta(days=3)) & (dates <= d + pd.Timedelta(days=3))] = 8.0
    s = pd.DataFrame({"date": dates, "sku": "A", "quantity": q, "unit_price": 10.0, "unit_cost": 6.0})
    assert forecast.festival_factors(s, 40, ["raksha_bandhan"]).max() > 1.6
    assert (forecast.festival_factors(s, 40, ["diwali"]) == 1.0).all()


def test_normalize_drops_unknown_keys():
    assert festivals.normalize(["diwali", "nope"]) == ("diwali",)
    assert set(festivals.normalize(None)) == set(festivals.ALL_KEYS)


# ---------- promotions ----------
def test_promo_effect_shapes():
    units, price, uplift = forecast.promo_effect(30, 20, 5, 7, 1.5)
    assert units[:5].max() == 1 and units[5:12].min() == pytest.approx(uplift) and units[12:].max() == 1
    assert price[5] == pytest.approx(0.8) and uplift > 1.2
    assert forecast.promo_effect(30, 0, 5, 7, 1.5)[2] == 1.0


def test_price_elasticity_learned_from_history():
    rng = np.random.default_rng(3)
    rows = []
    for sku in ("A", "B", "C"):
        for d in pd.date_range("2025-01-01", periods=200):
            sale = rng.random() < 0.2
            price = 80.0 if sale else 100.0
            q = rng.poisson(10 * (0.8**-1.5) if sale else 10) + 1
            rows.append((d, sku, q, price, 60.0))
    s = pd.DataFrame(rows, columns=["date", "sku", "quantity", "unit_price", "unit_cost"])
    e, learned = forecast.price_elasticity(s)
    assert learned and 0.8 < e < 2.4
    assert forecast.price_elasticity(_sales(100))[1] is False


# ---------- inventory rules ----------
def test_order_rounding_moq_and_packs():
    assert inventory.round_order(5, moq=24, pack=12) == 24
    assert inventory.round_order(25, moq=None, pack=12) == 36
    assert inventory.round_order(0, moq=24, pack=12) == 0


def _plan_for(products=None, stock=5):
    s = _sales(120, ("A", "B"))
    fc = forecast.forecast_all(s, 60)
    inv = pd.DataFrame({"sku": ["A", "B"], "current_stock": [stock, 5000], "lead_time_days": [7, 7]})
    return inventory.plan(inv, fc, forecast.prices(s), s.date.max() + pd.Timedelta(days=1), products=products)


def test_plan_applies_pack_size_and_flags_adjustment():
    rows = {r["sku"]: r for r in _plan_for({"A": {"moq": 100, "pack_size": 12, "name": "Rice"}})}
    assert rows["A"]["order_qty"] % 12 == 0 and rows["A"]["order_qty"] >= 100
    assert rows["A"]["order_adjusted"] and rows["A"]["name"] == "Rice"


def test_lead_time_variability_raises_safety_stock():
    a = {r["sku"]: r for r in _plan_for()}["A"]["safety_stock"]
    b = {r["sku"]: r for r in _plan_for({"A": {"lead_time_sd": 4}})}["A"]["safety_stock"]
    assert b > a


def test_abc_xyz_and_dead_stock():
    rows = {r["sku"]: r for r in _plan_for()}
    assert rows["A"]["abc"] in "ABC" and rows["A"]["xyz"] in "XYZ"
    assert rows["B"]["status"] == "overstock" and rows["B"]["cash_freed"] > 0 and rows["B"]["dead_stock_action"]


# ---------- ingest ----------
def test_products_extracted_from_sales_upload():
    df = _sales(70, ("A", "B"))
    df["Product Name"] = df.sku.map({"A": "Rice", "B": "Dal"})
    out = ingest.clean("sales", df)
    assert set(out.attrs["products"].name) == {"Rice", "Dal"}


def test_products_file_validation():
    with pytest.raises(ValueError):
        ingest.clean("products", pd.DataFrame({"sku": ["A"]}))
    out = ingest.clean(
        "products", pd.DataFrame({"sku": ["A"], "gst": [99], "pack": [0], "supplier_phone": ["+91 98765-43210"]})
    )
    assert pd.isna(out.gst_rate[0]) and pd.isna(out.pack_size[0]) and out.supplier_phone[0] == "+919876543210"


def test_stock_history_clean():
    df = pd.DataFrame({"date": ["2025-01-01", "2025-01-01", "2025-01-02"], "sku": ["A", "A", "A"], "stock": [3, 0, -1]})
    out = ingest.clean("stock_history", df)
    assert len(out) == 1 and out.stock.iloc[0] == 0


# ---------- API ----------
def test_missing_inventory_warns_and_demo_has_names():
    h = _auth("newfeat-1@x.com")
    s = sample.generate(n_skus=6)[0]
    r = c.post("/api/upload/sales", files={"file": ("s.csv", _csv(s))}, headers=h)
    assert r.status_code == 200, r.text
    d = c.get("/api/dashboard", headers=h).json()
    assert d["inventory_missing"] and any("No stock file" in w for w in d["warnings"])
    c.post("/api/demo", headers=h)
    d = c.get("/api/dashboard", headers=h).json()
    assert not d["inventory_missing"]
    assert d["inventory"][0]["name"] and d["inventory"][0]["abc"]


def test_stock_history_upload_marks_censored_days():
    h = _auth("newfeat-2@x.com")
    s = _sales(120, ("A", "B"))
    gap = pd.date_range(s.date.max() - pd.Timedelta(days=20), periods=10)
    s = s[~((s.sku == "A") & s.date.isin(gap))]
    c.post(
        "/api/upload/sales", files={"file": ("s.csv", _csv(s.assign(date=s.date.dt.strftime("%Y-%m-%d"))))}, headers=h
    )
    before = c.get("/api/dashboard", headers=h).json()
    assert before["censored_days"] == 0
    sh = pd.DataFrame({"date": gap.strftime("%Y-%m-%d"), "sku": "A", "closing_stock": 0})
    r = c.post("/api/upload/stock_history", files={"file": ("h.csv", _csv(sh))}, headers=h)
    assert r.status_code == 200, r.text
    after = c.get("/api/dashboard", headers=h).json()
    assert after["censored_days"] == 10 and any("out-of-stock" in w for w in after["warnings"])
    assert c.get("/api/status", headers=h).json()["stock_history"] is True


def test_festival_settings_roundtrip_and_validation():
    h = _auth("newfeat-3@x.com")
    cat = c.get("/api/festivals", headers=h).json()
    assert len(cat["catalog"]) == len(festivals.ALL_KEYS) and set(cat["selected"]) == set(festivals.ALL_KEYS)
    assert c.put("/api/festivals", json={"selected": ["diwali", "holi"]}, headers=h).json()["selected"] == [
        "diwali",
        "holi",
    ]
    assert c.get("/api/festivals", headers=h).json()["selected"] == ["diwali", "holi"]
    assert c.put("/api/festivals", json={"selected": ["bogus"]}, headers=h).status_code == 422


def test_promo_and_gst_params():
    h = _auth("newfeat-4@x.com")
    c.post("/api/demo", headers=h)
    base = c.get("/api/dashboard?horizon=60", headers=h).json()
    promo = c.get("/api/dashboard?horizon=60&promo_discount=20&promo_start=3&promo_days=7", headers=h).json()
    assert promo["promo"]["uplift_pct"] > 0 and base["promo"] is None
    excl = c.get("/api/dashboard?horizon=60&gst_rate=18", headers=h).json()["summary"]["30"]["end_balance"]
    incl = c.get("/api/dashboard?horizon=60&gst_rate=18&gst_inclusive=true", headers=h).json()["summary"]["30"][
        "end_balance"
    ]
    assert incl >= excl  # tax inside the price (r/(1+r)) is less than tax added on top (r)


def test_accuracy_in_plain_words():
    h = _auth("newfeat-5@x.com")
    c.post("/api/demo", headers=h)
    a = c.get("/api/accuracy", headers=h).json()
    assert a["tested"] > 0 and "top products" in a["text"] and 0 <= a["within"] <= a["tested"]


def test_whatsapp_messages():
    h = _auth("newfeat-6@x.com")
    c.post("/api/demo", headers=h)
    en = c.get("/api/whatsapp/summary", headers=h).json()
    assert en["link"].startswith("https://wa.me/?text=") and "Cash2Cart" in en["text"]
    hi = c.get("/api/whatsapp/summary?lang=hi", headers=h).json()
    assert "सारांश" in hi["text"]
    assert c.get("/api/whatsapp/summary?lang=fr", headers=h).status_code == 422
    prods = pd.DataFrame(
        {"sku": [f"SKU{i:03d}" for i in range(1, 31)], "supplier": "Sharma Traders", "supplier_phone": "9876543210"}
    )
    assert c.post("/api/upload/products", files={"file": ("p.csv", _csv(prods))}, headers=h).status_code == 200
    # demo stock is tiny for some SKUs; make sure something needs ordering
    inv = pd.DataFrame({"sku": [f"SKU{i:03d}" for i in range(1, 31)], "current_stock": 0, "lead_time_days": 7})
    c.post("/api/upload/inventory", files={"file": ("i.csv", _csv(inv))}, headers=h)
    o = c.get("/api/whatsapp/orders", headers=h).json()["orders"]
    assert o and o[0]["supplier"] == "Sharma Traders" and "wa.me/919876543210" in o[0]["link"]


def test_export_and_audit_trail():
    h = _auth("newfeat-7@x.com")
    c.post("/api/demo", headers=h)
    ex = c.get("/api/account/export", headers=h)
    assert ex.status_code == 200 and "attachment" in ex.headers["content-disposition"]
    body = ex.json()
    assert body["email"] == "newfeat-7@x.com" and len(body["sales"]) > 100 and body["products"]
    events = c.get("/api/account/audit", headers=h).json()["events"]
    assert {e["action"] for e in events} >= {"demo", "export"}
    other = _auth("newfeat-8@x.com")
    assert c.get("/api/account/audit", headers=other).json()["events"] == []
    assert TestClient(app).get("/api/account/export").status_code == 401


def test_per_product_gst_rate_overrides_global():
    h = _auth("newfeat-9@x.com")
    c.post("/api/demo", headers=h)
    zero = pd.DataFrame({"sku": [f"SKU{i:03d}" for i in range(1, 31)], "gst_rate": 0})
    full = c.get("/api/dashboard?horizon=60&gst_rate=28", headers=h).json()["summary"]["30"]["end_balance"]
    c.post("/api/upload/products", files={"file": ("p.csv", _csv(zero))}, headers=h)
    free = c.get("/api/dashboard?horizon=60&gst_rate=28", headers=h).json()["summary"]["30"]["end_balance"]
    assert free >= full
