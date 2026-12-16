import io

import numpy as np
import pandas as pd
from sqlalchemy import select

from . import db
from .settings import get_settings

MAX_SKUS = get_settings().max_skus

SKU_ALIASES = [
    "sku",
    "item",
    "item_id",
    "product",
    "product_id",
    "stockcode",
    "stock_code",
]

DATE_ALIASES = [
    "date",
    "order_date",
    "invoicedate",
    "invoice_date",
    "transaction_date",
]

PRODUCT_COLS = ["name", "gst_rate", "moq", "pack_size", "lead_time_sd", "supplier", "supplier_phone", "category"]
PRODUCT_ALIASES = {
    "name": ["product_name", "name", "item_name", "description", "product_description", "item_description"],
    "gst_rate": ["gst_rate", "gst", "gst_percent", "gst_%", "tax_rate"],
    "moq": ["moq", "min_order_qty", "min_order", "minimum_order_quantity"],
    "pack_size": ["pack_size", "pack", "case_size", "units_per_pack"],
    "lead_time_sd": ["lead_time_sd", "lead_time_std", "lead_time_variation"],
    "supplier": ["supplier", "supplier_name", "vendor"],
    "supplier_phone": ["supplier_phone", "supplier_mobile", "vendor_phone", "supplier_whatsapp"],
    "category": ["category", "product_category", "item_category", "item_group", "stock_group", "group"],
}

ALIASES = {
    "sales": {
        "date": DATE_ALIASES,
        "sku": SKU_ALIASES,
        "quantity": ["quantity", "qty", "units", "sales", "units_sold"],
        "unit_price": ["unit_price", "price", "rate", "selling_price"],
        "unit_cost": ["unit_cost", "cost", "cost_price", "purchase_price"],
    },
    "inventory": {
        "sku": SKU_ALIASES,
        "current_stock": [
            "current_stock",
            "stock",
            "on_hand",
            "qty_on_hand",
            "closing_stock",
        ],
        "lead_time_days": [
            "lead_time_days",
            "lead_time",
            "lead_days",
        ],
    },
    "expenses": {
        "date": DATE_ALIASES,
        "category": ["category", "type", "head"],
        "amount": ["amount", "expense", "value"],
    },
    "stock_history": {
        "date": DATE_ALIASES,
        "sku": SKU_ALIASES,
        "stock": ["closing_stock", "stock", "on_hand", "qty_on_hand", "stock_level", "balance", "current_stock"],
    },
    "products": {"sku": SKU_ALIASES},
}
for _k in ("sales", "inventory", "products"):
    ALIASES[_k].update(PRODUCT_ALIASES)

REQUIRED = {
    "sales": ["date", "sku", "quantity", "unit_price"],
    "inventory": ["sku", "current_stock"],
    "expenses": ["date", "amount"],
    "stock_history": ["date", "sku", "stock"],
    "products": ["sku"],
}


def _norm_cols(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize column names."""
    df = df.copy()
    df.columns = [str(column).strip().lower().replace(" ", "_") for column in df.columns]
    return df


def _rename(df: pd.DataFrame, kind: str) -> pd.DataFrame:
    """Map common column aliases to standard column names."""
    if kind not in ALIASES:
        raise ValueError(f"Unsupported data type: {kind}")

    mapping = {}

    for standard_name, aliases in ALIASES[kind].items():
        for alias in aliases:
            if alias in df.columns and alias not in mapping and standard_name not in mapping.values():
                mapping[alias] = standard_name
                break

    return df.rename(columns=mapping)


def _parse_dates(values: pd.Series) -> pd.Series:
    """
    Parse dates with Indian DD/MM/YYYY preference.

    Supports:
    - DD/MM/YYYY
    - DD-MM-YYYY
    - YYYY-MM-DD
    - Excel datetime values

    Invalid values become NaT.
    """
    if pd.api.types.is_datetime64_any_dtype(values):
        return pd.to_datetime(
            values,
            errors="coerce",
        ).dt.normalize()

    parsed = pd.to_datetime(
        values,
        format="mixed",
        dayfirst=True,
        errors="coerce",
    )

    return parsed.dt.normalize()


_NUMERIC_HEADERS = {
    alias
    for kind in ALIASES.values()
    for std, aliases in kind.items()
    if std in ("quantity", "unit_price", "unit_cost", "current_stock", "lead_time_days", "amount", "stock")
    for alias in aliases
}


def _read_pdf(raw: bytes) -> pd.DataFrame:
    """
    Best effort: pull the first table that looks like data out of a text PDF
    (invoice list, stock report). Scanned images / photos are NOT supported.
    """
    import pdfplumber

    header = None
    body: list[list[str]] = []
    try:
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            if len(pdf.pages) > 60:
                raise ValueError("This PDF has more than 60 pages. Please upload a CSV or Excel file instead.")
            for page in pdf.pages:
                for table in page.extract_tables():
                    rows = [
                        [(cell or "").replace("\n", " ").strip() for cell in row]
                        for row in table
                        if row and any((cell or "").strip() for cell in row)
                    ]
                    if not rows:
                        continue
                    if header is None:
                        header, rows = rows[0], rows[1:]
                    elif [c.lower() for c in rows[0]] == [c.lower() for c in header]:
                        rows = rows[1:]
                    body += [r for r in rows if len(r) == len(header)]
    except ValueError:
        raise
    except Exception:
        raise ValueError("Could not read this PDF. Please upload a CSV or Excel file instead.")

    if header is None or not body:
        raise ValueError(
            "No table found in this PDF. It may be a scanned image or photo. Please upload a CSV or Excel file instead."
        )

    seen: dict[str, int] = {}
    cols = []
    for i, h in enumerate(header):
        name = h or f"col{i}"
        seen[name] = seen.get(name, 0) + 1
        cols.append(name if seen[name] == 1 else f"{name}_{seen[name]}")

    df = _norm_cols(pd.DataFrame(body, columns=cols))
    for col in df.columns:
        if col in _NUMERIC_HEADERS:
            text = df[col].astype(str).str.replace(r"(?i)rs\.?|inr|[\u20b9$,\s]", "", regex=True)
            df[col] = pd.to_numeric(text, errors="coerce")
    return df


def read_any(raw: bytes, filename: str) -> pd.DataFrame:
    """
    Read CSV or Excel files.

    Excel sheets are combined only when they have compatible
    column structures. This prevents unrelated sheets from
    silently becoming one dataset.
    """
    if not raw:
        raise ValueError("Uploaded file is empty")

    filename = filename.lower()

    if filename.endswith((".xlsx", ".xls")):
        sheets = pd.read_excel(
            io.BytesIO(raw),
            sheet_name=None,
        )

        valid_sheets = []

        for sheet_name, sheet_df in sheets.items():
            if sheet_df.empty:
                continue

            sheet_df = _norm_cols(sheet_df)

            if valid_sheets:
                expected_columns = set(valid_sheets[0].columns)
                current_columns = set(sheet_df.columns)

                if current_columns != expected_columns:
                    raise ValueError(
                        f"Excel sheet '{sheet_name}' has different "
                        "columns from other sheets. Upload compatible "
                        "sheets separately."
                    )

            valid_sheets.append(sheet_df)

        if not valid_sheets:
            raise ValueError("Excel file contains no usable sheets")

        return pd.concat(
            valid_sheets,
            ignore_index=True,
        )

    if filename.endswith(".csv"):
        try:
            return pd.read_csv(io.BytesIO(raw))
        except UnicodeDecodeError:
            return pd.read_csv(
                io.BytesIO(raw),
                encoding="latin-1",
            )

    if filename.endswith(".pdf"):
        return _read_pdf(raw)

    raise ValueError("Unsupported file format. Upload a CSV, Excel or PDF file.")


def _product_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Per-product details (name, GST rate, ordering rules, supplier) found in a renamed upload. May be empty."""
    cols = [c for c in PRODUCT_COLS if c in df.columns]
    if "sku" not in df.columns or not cols:
        return pd.DataFrame(columns=["sku", *PRODUCT_COLS])
    out = df[["sku", *cols]].copy()
    out["sku"] = out["sku"].astype("string").str.strip()
    out = out[out["sku"].notna() & ~out["sku"].isin(["", "nan", "None", "<NA>"])]
    for c in ("gst_rate", "moq", "pack_size", "lead_time_sd"):
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    if "gst_rate" in out.columns:
        out.loc[(out["gst_rate"] < 0) | (out["gst_rate"] > 40), "gst_rate"] = np.nan
    for c in ("moq", "pack_size", "lead_time_sd"):
        if c in out.columns:
            out.loc[out[c] < 0, c] = np.nan
    if "pack_size" in out.columns:
        out.loc[out["pack_size"] < 1, "pack_size"] = np.nan
    for c, n in (("name", 200), ("supplier", 200), ("supplier_phone", 30), ("category", 100)):
        if c in out.columns:
            t = out[c].astype("string").str.strip().str.slice(0, n)
            if c == "supplier_phone":
                t = t.str.replace(r"[^0-9+]", "", regex=True)
            out[c] = t.mask(t.isin(["", "nan", "None", "<NA>"]))
    out = out.dropna(subset=cols, how="all").drop_duplicates("sku", keep="last")
    for c in PRODUCT_COLS:
        if c not in out.columns:
            out[c] = pd.NA
    out["sku"] = out["sku"].astype(str)
    return out[["sku", *PRODUCT_COLS]].reset_index(drop=True)


def _net_returns(df: pd.DataFrame) -> pd.DataFrame:
    """Subtract returned units (negative quantity) from same-day sales of the same product."""
    neg = df[df["quantity"] < 0]
    if neg.empty:
        return df
    pos = df[df["quantity"] > 0].copy()
    back = neg.groupby(["date", "sku"])["quantity"].sum().abs()
    total = pos.groupby(["date", "sku"])["quantity"].transform("sum").to_numpy()
    ret = np.nan_to_num(back.reindex(pd.MultiIndex.from_frame(pos[["date", "sku"]])).to_numpy())
    pos["quantity"] = pos["quantity"] * np.clip(1 - ret / total, 0, 1)
    return pos


def _clean(kind: str, df: pd.DataFrame) -> pd.DataFrame:
    """Validate and clean uploaded data."""
    df = _rename(_norm_cols(df.copy()), kind)

    missing = [column for column in REQUIRED[kind] if column not in df.columns]

    if missing:
        plain = {"sku": "product", "unit_price": "price", "current_stock": "stock", "lead_time_days": "delivery days"}
        raise ValueError(
            f"Your {kind} file is missing: {', '.join(plain.get(m, m) for m in missing)}. "
            f"Columns we found: {', '.join(map(str, list(df.columns)[:15]))}"
        )

    if "sku" in df.columns:
        df["sku"] = df["sku"].astype("string").str.strip()

        df.loc[
            df["sku"].isin(["", "nan", "None", "<NA>"]),
            "sku",
        ] = pd.NA

    if "date" in df.columns:
        df["date"] = _parse_dates(df["date"])

    if kind == "sales":
        for column in ("quantity", "unit_price"):
            df[column] = pd.to_numeric(
                df[column],
                errors="coerce",
            )

        if "unit_cost" in df.columns:
            df["unit_cost"] = pd.to_numeric(
                df["unit_cost"],
                errors="coerce",
            )
        else:
            df["unit_cost"] = np.nan

        df["unit_cost"] = df["unit_cost"].fillna(df["unit_price"] * 0.7)

        df = df.dropna(
            subset=[
                "date",
                "sku",
                "quantity",
                "unit_price",
            ]
        )

        df = _net_returns(df)

        df = df[(df["quantity"] > 0) & (df["unit_price"] > 0) & (df["unit_cost"] >= 0)]

        if df.empty:
            raise ValueError("No valid sales rows found. Check date, product, quantity and price columns.")

        sku_demand = df.groupby("sku")["quantity"].sum().nlargest(MAX_SKUS)

        selected_skus = sku_demand.index

        df = df[df["sku"].isin(selected_skus)]

        if df.empty:
            raise ValueError("Sales file has no usable products")

        if (df["date"].max() - df["date"].min()).days < 56:
            raise ValueError("Need at least 8 weeks of sales history to make predictions")

        return (
            df[
                [
                    "date",
                    "sku",
                    "quantity",
                    "unit_price",
                    "unit_cost",
                ]
            ]
            .sort_values("date")
            .reset_index(drop=True)
        )

    if kind == "inventory":
        df["current_stock"] = pd.to_numeric(
            df["current_stock"],
            errors="coerce",
        )

        if "lead_time_days" in df.columns:
            lead_time = pd.to_numeric(
                df["lead_time_days"],
                errors="coerce",
            )
        else:
            lead_time = pd.Series(
                7,
                index=df.index,
            )

        df["lead_time_days"] = lead_time.fillna(7).clip(lower=1).astype(int)

        df = df.dropna(subset=["sku", "current_stock"])

        df = df[df["current_stock"] >= 0]

        df = df.drop_duplicates(
            "sku",
            keep="last",
        )

        if df.empty:
            raise ValueError("inventory: no valid rows")

        return df[
            [
                "sku",
                "current_stock",
                "lead_time_days",
            ]
        ].reset_index(drop=True)

    if kind == "stock_history":
        df["stock"] = pd.to_numeric(df["stock"], errors="coerce")
        df = df.dropna(subset=["date", "sku", "stock"])
        df = df[df["stock"] >= 0].drop_duplicates(["date", "sku"], keep="last")
        if df.empty:
            raise ValueError("stock history: no valid rows")
        return df[["date", "sku", "stock"]].sort_values("date").reset_index(drop=True)

    if kind == "products":
        out = _product_frame(df)
        if out.empty:
            raise ValueError(
                "Your products file needs a product column and at least one of: name, GST rate, "
                "minimum order qty, pack size, supplier."
            )
        return out

    df["amount"] = pd.to_numeric(
        df["amount"],
        errors="coerce",
    )

    if "category" in df.columns:
        df["category"] = df["category"].fillna("other").astype(str).str.strip()
    else:
        df["category"] = "other"

    df = df.dropna(subset=["date", "amount"])

    df = df[df["amount"] > 0]

    if df.empty:
        raise ValueError("expenses: no valid rows")

    return df[
        [
            "date",
            "category",
            "amount",
        ]
    ].reset_index(drop=True)


def clean(kind: str, df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean uploaded data and attach an ingestion report.

    Report includes:
    - Input and output row counts
    - Invalid date count
    - Invalid date percentage
    - Warnings
    - Defaulted unit costs
    - SKU truncation
    """
    if kind not in ALIASES:
        raise ValueError(f"Unsupported data type: {kind}")

    if df is None or df.empty:
        raise ValueError("Uploaded dataset is empty")

    rows_in = len(df)

    normalized = _rename(
        _norm_cols(df.copy()),
        kind,
    )

    date_dropped = 0
    date_drop_pct = 0.0

    if "date" in normalized.columns:
        parsed_dates = _parse_dates(normalized["date"])

        date_dropped = int(parsed_dates.isna().sum())

        date_drop_pct = date_dropped / rows_in * 100 if rows_in else 0.0

    warnings = []

    if date_drop_pct > 5:
        warnings.append(f"{date_drop_pct:.1f}% of rows have invalid dates. Check whether dates use DD/MM/YYYY format.")

    defaulted = 0
    skus_in = 0

    if kind == "sales":
        if "sku" in normalized.columns:
            skus_in = int(normalized["sku"].nunique())

        if "unit_cost" in normalized.columns:
            defaulted = int(
                pd.to_numeric(
                    normalized["unit_cost"],
                    errors="coerce",
                )
                .isna()
                .sum()
            )
        else:
            defaulted = rows_in

    out = _clean(kind, df)

    skus_out = int(out["sku"].nunique()) if "sku" in out.columns else 0

    skus_dropped = max(0, skus_in - skus_out) if kind == "sales" else 0

    if skus_dropped > 0:
        warnings.append(
            f"{skus_dropped} slow-selling products were left out. This version handles the top {MAX_SKUS} products."
        )

    if defaulted > 0:
        warnings.append(
            f"Purchase cost was missing for {defaulted} rows, so we assumed cost = 70% of selling price. "
            "Profit numbers are estimates."
        )

    if kind in ("sales", "inventory"):
        extra = _product_frame(normalized)
        extra = extra[extra["sku"].isin(out["sku"].astype(str))]
        if not extra.empty:
            out.attrs["products"] = extra
    out.attrs["report"] = {
        "rows_in": rows_in,
        "rows_out": len(out),
        "dropped": rows_in - len(out),
        "date_dropped": date_dropped,
        "date_drop_pct": round(date_drop_pct, 2),
        "warnings": warnings,
        "cost_defaulted": defaulted,
        "skus": skus_out,
        "skus_dropped": skus_dropped,
        "sku_cap": MAX_SKUS,
        "products_found": int(len(out.attrs["products"])) if "products" in out.attrs else 0,
    }

    return out


def save(kind: str, df: pd.DataFrame, uid: int):
    """Replace user's existing dataset transactionally."""
    if kind not in db.TABLES:
        raise ValueError(f"Unsupported data type: {kind}")

    if df is None or df.empty:
        raise ValueError("Cannot save an empty dataset")

    table = db.TABLES[kind]

    with db.engine.begin() as connection:
        connection.execute(table.delete().where(table.c.user_id == uid))

        data = df.copy()
        data["user_id"] = uid

        data.to_sql(
            kind,
            connection,
            if_exists="append",
            index=False,
            chunksize=2000,
        )


def save_products(df: pd.DataFrame, uid: int) -> None:
    """Merge product details into what is already stored. New non-empty values win; nothing else is lost."""
    if df is None or df.empty:
        return
    old = load("products", uid)
    if old is not None and not old.empty:
        df = df.set_index("sku").combine_first(old.set_index("sku")).reset_index()
    for c in PRODUCT_COLS:
        if c not in df.columns:
            df[c] = pd.NA
    save("products", df[["sku", *PRODUCT_COLS]], uid)


def has(kind: str, uid: int) -> bool:
    """Check whether user has uploaded dataset."""
    if kind not in db.TABLES:
        raise ValueError(f"Unsupported data type: {kind}")

    table = db.TABLES[kind]

    with db.engine.connect() as connection:
        result = connection.execute(select(table.c.id).where(table.c.user_id == uid).limit(1)).first()

    return result is not None


def load(kind: str, uid: int):
    """Load user's dataset from database."""
    if kind not in db.TABLES:
        raise ValueError(f"Unsupported data type: {kind}")

    table = db.TABLES[kind]

    columns = [column for column in table.c if column.name not in ("id", "user_id")]

    with db.engine.connect() as connection:
        df = pd.read_sql(
            select(*columns).where(table.c.user_id == uid),
            connection,
        )

    if df.empty:
        return None

    if "sku" in df.columns:
        df["sku"] = df["sku"].astype(str)

    if "date" in df.columns:
        df["date"] = pd.to_datetime(
            df["date"],
            errors="coerce",
        )

    return df
