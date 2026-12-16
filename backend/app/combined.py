"""One-file upload: a single CSV / Excel / PDF holding sales, expenses and stock together.

Two layouts are understood:
1. One table with a `record_type` column (sales / expense / stock). Other columns are shared:
   date, sku, name, quantity, unit_price, unit_cost, category, amount, current_stock, lead_time_days, ...
2. An Excel workbook with several sheets named like sales / expenses / stock (or inventory).
If there is no `record_type` column, each row is classified from the values it has.
"""

import io
import re

import pandas as pd

from . import ingest

KIND_WORDS = {
    "sales": ("sale", "invoice", "revenue", "order"),
    "expenses": ("expense", "spend", "payment", "cost", "outgo"),
    "inventory": ("stock", "inventory", "closing", "on hand", "onhand"),
}
TYPE_COLS = ("record_type", "recordtype", "data_type", "entry_type", "row_type", "kind", "type")
SHARED_PRODUCT_KINDS = ("sales", "inventory")


def _kind_of(text) -> str | None:
    t = re.sub(r"[^a-z ]+", " ", str(text).strip().lower())
    if not t.strip():
        return None
    for kind, words in KIND_WORDS.items():
        if any(w in t for w in words):
            return kind
    return None


def _read_frames(raw: bytes, filename: str) -> list[tuple[str | None, pd.DataFrame]]:
    """[(sheet_name_or_None, frame)]. Excel keeps every sheet; CSV / PDF give one frame."""
    if not raw:
        raise ValueError("Uploaded file is empty")
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None)
        out = [(str(n), ingest._norm_cols(df)) for n, df in sheets.items() if not df.empty]
        if not out:
            raise ValueError("Excel file contains no usable sheets")
        return out
    return [(None, ingest._norm_cols(ingest.read_any(raw, name or "x.csv")))]


def _split_by_type_column(df: pd.DataFrame) -> dict[str, pd.DataFrame] | None:
    for col in TYPE_COLS:
        if col not in df.columns:
            continue
        kinds = df[col].map(_kind_of)
        if kinds.notna().mean() < 0.5:  # e.g. an expense "type" column (rent, salary), not a record type
            continue
        out = {}
        for kind in ("sales", "expenses", "inventory"):
            part = df[kinds == kind].drop(columns=[col])
            if not part.empty:
                out[kind] = part
        return out
    return None


def _num(df: pd.DataFrame, names) -> pd.Series:
    for n in names:
        if n in df.columns:
            return pd.to_numeric(df[n].astype(str).str.replace(r"[^\d.\-]", "", regex=True), errors="coerce")
    return pd.Series(float("nan"), index=df.index)


def _split_by_values(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    qty = _num(df, ingest.ALIASES["sales"]["quantity"])
    price = _num(df, ingest.ALIASES["sales"]["unit_price"])
    amount = _num(df, ["amount", "expense", "value"])
    stock = _num(df, ingest.ALIASES["inventory"]["current_stock"])
    is_sale = qty.notna() & price.notna()
    is_exp = amount.notna() & ~is_sale
    is_inv = stock.notna() & ~is_sale & ~is_exp
    out = {}
    for kind, mask in (("sales", is_sale), ("expenses", is_exp), ("inventory", is_inv)):
        if mask.any():
            out[kind] = df[mask]
    return out


def split(raw: bytes, filename: str) -> dict[str, pd.DataFrame]:
    """Return {'sales'|'expenses'|'inventory': raw frame}. Raises ValueError with a user-safe message."""
    frames = _read_frames(raw, filename)
    parts: dict[str, list[pd.DataFrame]] = {}
    loose = []
    for sheet, df in frames:
        kind = _kind_of(sheet) if sheet else None
        if kind:
            parts.setdefault(kind, []).append(df)
            continue
        by_type = _split_by_type_column(df)
        if by_type is None:
            loose.append(df)
            continue
        for k, v in by_type.items():
            parts.setdefault(k, []).append(v)
    if loose:
        for k, v in _split_by_values(pd.concat(loose, ignore_index=True)).items():
            parts.setdefault(k, []).append(v)
    out = {}
    for kind, lst in parts.items():
        df = pd.concat(lst, ignore_index=True).dropna(axis=1, how="all")
        if not df.empty:
            out[kind] = df
    if not out:
        raise ValueError(
            "Could not find sales, expense or stock rows. Add a 'record_type' column with sales, expense or stock "
            "(download the sample file to see the layout)."
        )
    return out


TEMPLATE = (
    "record_type,date,sku,name,quantity,unit_price,unit_cost,category,amount,current_stock,lead_time_days\n"
    "sales,2025-01-01,SKU001,Basmati Rice 5kg,3,250,170,Grocery,,,\n"
    "sales,2025-01-02,SKU001,Basmati Rice 5kg,5,250,170,Grocery,,,\n"
    "expense,2025-01-01,,,,,,rent,60000,,\n"
    "expense,2025-01-05,,,,,,salary,45000,,\n"
    "stock,,SKU001,Basmati Rice 5kg,,,,,,120,7\n"
)
