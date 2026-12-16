"""The one place that turns an uploaded file into saved data. Used by the web routes AND by background jobs."""

from collections.abc import Callable

from . import combined, db, importers, ingest, services

Progress = Callable[[float, str], None]


def _noop(_f: float, _m: str = "") -> None:
    pass


def process_upload(uid: int, kind: str, raw: bytes, filename: str, progress: Progress = _noop) -> dict:
    """Plain CSV / Excel / PDF upload for one of the standard kinds. Raises ValueError with a user-safe message."""
    if kind not in ingest.ALIASES:
        raise ValueError("Unknown upload type")
    progress(0.1, "Reading file")
    try:
        df = ingest.clean(kind, ingest.read_any(raw, filename or "x.csv"))
    except ValueError:
        raise
    except Exception:
        raise ValueError("Could not read this file. Please upload a CSV, Excel or PDF (with a table).")
    progress(0.7, "Saving")
    if kind == "products":
        ingest.save_products(df, uid)
    else:
        ingest.save(kind, df, uid)
        extra = df.attrs.get("products")
        if extra is not None:
            ingest.save_products(extra, uid)
    services.bump(uid)
    db.audit(uid, f"upload:{kind}", f"{len(df)} rows from {(filename or '')[:80]}")
    return {"kind": kind, "rows": len(df), "report": df.attrs.get("report", {})}


def process_import(uid: int, source: str, raw: bytes, filename: str, progress: Progress = _noop) -> dict:
    """Tally XML / Flipkart / Amazon / Shopify exports. Raises ValueError with a user-safe message."""
    progress(0.05, "Reading file")
    try:
        bundle = importers.parse(source, raw, filename or "export")
    except ValueError:
        raise
    except Exception:
        raise ValueError("Could not read this file. Check that it is an unmodified export from that app.")

    report: dict = {"source": bundle.source, "notes": list(bundle.notes), "saved": {}}
    sales_df = None

    if bundle.sales is not None and not bundle.sales.empty:
        progress(0.35, "Checking sales rows")
        sales_df = ingest.clean("sales", bundle.sales)
        ingest.save("sales", sales_df, uid)
        extra = sales_df.attrs.get("products")
        if extra is not None:
            ingest.save_products(extra, uid)
        report["saved"]["sales"] = len(sales_df)
        report["sales_report"] = sales_df.attrs.get("report", {})

    if bundle.products is not None and not bundle.products.empty:
        progress(0.6, "Saving product details")
        prods = ingest.clean("products", bundle.products)
        if sales_df is not None:
            prods = prods[prods["sku"].isin(sales_df["sku"].astype(str))]
        if not prods.empty:
            ingest.save_products(prods, uid)
            report["saved"]["products"] = len(prods)

    if bundle.inventory is not None and not bundle.inventory.empty:
        progress(0.8, "Saving stock")
        inv = ingest.clean("inventory", bundle.inventory)
        ingest.save("inventory", inv, uid)
        report["saved"]["inventory"] = len(inv)

    if bundle.expenses is not None and not bundle.expenses.empty:
        progress(0.9, "Saving expenses")
        exp = ingest.clean("expenses", bundle.expenses)
        ingest.save("expenses", exp, uid)
        report["saved"]["expenses"] = len(exp)

    if not report["saved"]:
        raise ValueError("Nothing usable was found in this file. " + (bundle.notes[0] if bundle.notes else ""))

    services.bump(uid)
    db.audit(uid, f"import:{bundle.source}", ", ".join(f"{k}={v}" for k, v in report["saved"].items()))
    return report


def process_combined(uid: int, raw: bytes, filename: str, progress: Progress = _noop) -> dict:
    """One file with sales + expenses + stock together. Only the parts found in the file are replaced."""
    progress(0.05, "Reading file")
    try:
        parts = combined.split(raw, filename or "x.csv")
    except ValueError:
        raise
    except Exception:
        raise ValueError("Could not read this file. Please upload a CSV, Excel or PDF (with a table).")

    report: dict = {"source": "combined file", "notes": [], "saved": {}}
    if "sales" in parts:
        progress(0.3, "Checking sales rows")
        sales = ingest.clean("sales", parts["sales"])
        ingest.save("sales", sales, uid)
        extra = sales.attrs.get("products")
        if extra is not None:
            ingest.save_products(extra, uid)
        report["saved"]["sales"] = len(sales)
        report["sales_report"] = sales.attrs.get("report", {})
    for kind, label, frac in (("expenses", "expenses", 0.6), ("inventory", "stock", 0.8)):
        if kind not in parts:
            continue
        progress(frac, f"Saving {label}")
        try:
            df = ingest.clean(kind, parts[kind])
        except ValueError as e:
            raise ValueError(f"{label.capitalize()} rows: {e}")
        ingest.save(kind, df, uid)
        report["saved"][kind] = len(df)
    for kind, label in (("sales", "sales"), ("expenses", "expenses"), ("inventory", "stock")):
        if kind not in parts:
            report["notes"].append(f"No {label} rows in this file. Your earlier {label} data was kept.")

    services.bump(uid)
    db.audit(uid, "upload:combined", ", ".join(f"{k}={v}" for k, v in report["saved"].items()))
    return report
