import numpy as np
import pandas as pd


def generate(seed=42, n_skus=30, days=730):
    rng = np.random.default_rng(seed)
    end = pd.Timestamp.today().normalize() - pd.Timedelta(days=1)
    dates = pd.date_range(end=end, periods=days)
    dow = np.array([0.9, 0.9, 0.95, 1.0, 1.1, 1.35, 1.3])[dates.day_of_week.values]
    yearly = 1 + 0.25 * np.sin(2 * np.pi * (dates.day_of_year - 60) / 365)
    fest = np.where(((dates.month == 10) & (dates.day >= 15)) | ((dates.month == 11) & (dates.day <= 15)), 1.5, 1.0)
    t = np.arange(days)
    sales, inv = [], []
    for i in range(n_skus):
        sku = f"SKU{i + 1:03d}"
        base = rng.uniform(0.5, 8)
        price = float(round(rng.uniform(40, 900)))
        cost = float(round(price * rng.uniform(0.55, 0.8)))
        trend = rng.uniform(-0.0003, 0.001)
        lam = np.clip(base * (1 + trend * t) * dow * yearly * fest, 0.05, None)
        q = rng.poisson(lam)
        m = q > 0
        sales.append(
            pd.DataFrame(
                {
                    "date": dates[m].strftime("%Y-%m-%d"),
                    "sku": sku,
                    "quantity": q[m],
                    "unit_price": price,
                    "unit_cost": cost,
                }
            )
        )
        inv.append(
            {
                "sku": sku,
                "current_stock": int(base * rng.uniform(1, 25)),
                "lead_time_days": int(rng.integers(3, 15)),
            }
        )
    exp = []
    for mth in pd.date_range(dates[0], end, freq="MS"):
        d = mth.strftime("%Y-%m-%d")
        exp += [
            (d, "rent", 60000.0),
            (d, "salaries", 180000.0),
            (d, "utilities", float(rng.normal(15000, 2000))),
            (d, "marketing", float(rng.normal(40000, 8000))),
        ]
    return (
        pd.concat(sales, ignore_index=True),
        pd.DataFrame(inv),
        pd.DataFrame(exp, columns=["date", "category", "amount"]),
    )


NAMES = [
    ("Basmati Rice 5kg", 5, 4),
    ("Toor Dal 1kg", 5, 12),
    ("Sunflower Oil 1L", 5, 12),
    ("Atta 10kg", 5, 2),
    ("Sugar 1kg", 5, 10),
    ("Tea Powder 500g", 5, 12),
    ("Biscuits Family Pack", 18, 24),
    ("Namkeen 400g", 12, 24),
    ("Detergent Powder 1kg", 18, 12),
    ("Bath Soap (4 pack)", 18, 12),
    ("Shampoo 340ml", 18, 6),
    ("Toothpaste 200g", 18, 12),
    ("Notebook A4 (6 pack)", 12, 10),
    ("Ball Pens (10 pack)", 12, 20),
    ("LED Bulb 9W", 12, 10),
    ("Phone Charger", 18, 5),
    ("Earphones", 18, 5),
    ("Steel Water Bottle", 18, 6),
    ("Cotton T-Shirt", 5, 6),
    ("Kids Jeans", 12, 6),
    ("Dupatta", 5, 10),
    ("Bedsheet Double", 12, 4),
    ("Towel Set", 12, 6),
    ("Mustard Oil 1L", 5, 12),
    ("Paracetamol Strip", 12, 50),
    ("Hand Sanitizer 500ml", 18, 12),
    ("Cold Drink 2L", 28, 6),
    ("Mineral Water 1L (12 pack)", 18, 4),
    ("Chocolate Box", 18, 12),
    ("Cooking Spices Combo", 5, 12),
]


_CATEGORY_WORDS = [
    ("Pharmacy", ("paracetamol",)),
    ("Snacks & Beverages", ("biscuit", "namkeen", "chocolate", "cold drink", "water")),
    ("Personal & Home Care", ("detergent", "soap", "shampoo", "toothpaste", "sanitizer")),
    ("Stationery", ("notebook", "pen")),
    ("Electronics & Home", ("bulb", "charger", "earphone", "bottle")),
    ("Apparel & Textiles", ("shirt", "jeans", "dupatta", "bedsheet", "towel")),
]


def category_of(name: str) -> str:
    low = name.lower()
    for cat, words in _CATEGORY_WORDS:
        if any(w in low for w in words):
            return cat
    return "Grocery"


def products(n_skus=30) -> pd.DataFrame:
    """Demo product names, GST rates and pack sizes for the SKUs made by generate()."""
    rows = []
    for i in range(n_skus):
        name, gst, pack = NAMES[i % len(NAMES)]
        rows.append(
            {
                "sku": f"SKU{i + 1:03d}",
                "name": name if i < len(NAMES) else f"{name} #{i + 1}",
                "gst_rate": float(gst),
                "moq": float(pack),
                "pack_size": float(pack),
                "lead_time_sd": 2.0,
                "supplier": "Sharma Traders" if i % 2 == 0 else "Gupta Wholesale",
                "supplier_phone": pd.NA,
                "category": category_of(name),
            }
        )
    return pd.DataFrame(rows)
