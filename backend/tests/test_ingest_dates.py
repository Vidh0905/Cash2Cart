import pandas as pd

from app.ingest import clean


def test_indian_dd_mm_yyyy_dates_are_parsed_correctly():
    dates = pd.date_range(
        "2025-01-01",
        "2025-04-30",
        freq="D",
    )

    df = pd.DataFrame(
        {
            "Date": dates.strftime("%d/%m/%Y"),
            "SKU": ["SKU001"] * len(dates),
            "Quantity": [5] * len(dates),
            "Unit Price": [100] * len(dates),
            "Unit Cost": [70] * len(dates),
        }
    )

    result = clean("sales", df)

    assert len(result) == 120
    assert result["date"].min() == pd.Timestamp("2025-01-01")
    assert result["date"].max() == pd.Timestamp("2025-04-30")
    assert result.attrs["report"]["date_dropped"] == 0


def test_invalid_dates_are_reported():
    dates = pd.date_range(
        "2025-01-01",
        "2025-04-30",
        freq="D",
    )

    df = pd.DataFrame(
        {
            "date": list(dates.strftime("%d/%m/%Y")) + ["invalid"] * 10,
            "sku": ["SKU001"] * 130,
            "quantity": [5] * 130,
            "unit_price": [100] * 130,
            "unit_cost": [70] * 130,
        }
    )

    result = clean("sales", df)

    report = result.attrs["report"]

    assert report["date_dropped"] == 10
    assert report["date_drop_pct"] > 5
    assert len(report["warnings"]) > 0
