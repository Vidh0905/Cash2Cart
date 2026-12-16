"""Importers: turn exports from other software into Cash2Cart's own tables.

Supported: Tally (XML: Day Book / Sales Register / Stock Items), Flipkart Seller Hub, Amazon Seller Central
(All Orders + Tax/MTR reports) and Shopify (Orders CSV + Products CSV).

Each importer returns a Bundle. `pipeline.process_import` then runs the normal cleaning and saves it, so every
rule that applies to a hand-made CSV (8 weeks of history, returns netting, SKU cap...) applies here too.
"""

import io
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import ingest

SOURCES = {
    "auto": "Detect automatically",
    "tally": "Tally (XML export)",
    "flipkart": "Flipkart Seller Hub (orders CSV / Excel)",
    "amazon": "Amazon Seller Central (All Orders / Tax report)",
    "shopify": "Shopify (Orders or Products CSV)",
}


@dataclass
class Bundle:
    source: str
    sales: pd.DataFrame | None = None  # date, sku, quantity, unit_price, unit_cost (+ name, category, supplier)
    products: pd.DataFrame | None = None  # sku + name, category, gst_rate, supplier...
    inventory: pd.DataFrame | None = None  # sku, current_stock, lead_time_days
    purchases: pd.DataFrame | None = None  # date, sku, quantity, unit_cost, supplier (kept for supplier features)
    expenses: pd.DataFrame | None = None  # date, category, amount (Tally Payment vouchers)
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- shared helpers


def _decode(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _key(name) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def _pick(df: pd.DataFrame, candidates) -> str | None:
    for c in candidates:
        if c in df.columns:
            return c
    return None


def _num(s: pd.Series) -> pd.Series:
    t = s.astype(str).str.replace(r"(?i)rs\.?|inr|[\u20b9$,\s]", "", regex=True)
    return pd.to_numeric(t, errors="coerce")


_TZ_TAIL = re.compile(r"\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?\s?(?:Z|[+-]\d{2}:?\d{2})$")


def _dates(s: pd.Series) -> pd.Series:
    """Marketplace timestamps: ones with a timezone are converted to IST first, the rest are read DD/MM first."""
    s = s.astype(str).str.strip()
    has_tz = s.str.contains(_TZ_TAIL, regex=True)
    parts = []
    if has_tz.any():
        t = pd.to_datetime(s[has_tz], utc=True, errors="coerce", format="mixed")
        parts.append(t.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None))
    if (~has_tz).any():
        parts.append(ingest._parse_dates(s[~has_tz]))
    return pd.concat(parts).reindex(s.index).dt.normalize()


def _read_table(raw: bytes, filename: str, want: tuple[str, ...] = ("sku",)) -> pd.DataFrame:
    """CSV / TSV / Excel into a frame of text cells with normalised column names."""
    if not raw:
        raise ValueError("Uploaded file is empty")
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None, dtype=str)
        best = None
        for df in sheets.values():
            df = df.copy()
            df.columns = [_key(c) for c in df.columns]
            hits = sum(any(w in c for c in df.columns) for w in want)
            if best is None or (hits, len(df)) > (best[0], len(best[1])):
                best = (hits, df)
        if best is None or best[1].empty:
            raise ValueError("Excel file contains no usable sheets")
        return best[1].fillna("")
    text = _decode(raw)
    head = text.split("\n", 1)[0]
    delim = max(",\t;|", key=head.count)
    df = pd.read_csv(io.StringIO(text), sep=delim, dtype=str, keep_default_na=False, engine="python")
    df.columns = [_key(c) for c in df.columns]
    return df


def _clean_sku(s: pd.Series) -> pd.Series:
    t = s.astype(str).str.strip().str.strip("\"'")
    t = t.str.replace(r"(?i)^sku\s*:\s*", "", regex=True).str.strip()
    return t.mask(t.isin(["", "nan", "None"]))


def _sales_frame(df, sku, name, qty, date, price, status_drop=None, negative=None, supplier=None, category=None):
    """Shared tail for the marketplace importers. All arguments are Series aligned on df.index."""
    out = pd.DataFrame({"date": date, "sku": sku, "quantity": qty, "unit_price": price})
    out["name"] = name.astype(str).str.strip().str.slice(0, 200) if name is not None else None
    if supplier is not None:
        out["supplier"] = supplier.astype(str).str.strip().str.slice(0, 200).replace("", pd.NA)
    if category is not None:
        out["category"] = category.astype(str).str.strip().str.slice(0, 100).replace("", pd.NA)
    keep = pd.Series(True, index=df.index)
    if status_drop is not None:
        keep &= ~status_drop
    if negative is not None:
        out.loc[negative, "quantity"] = -out.loc[negative, "quantity"].abs()
    out = out[keep]
    return out.dropna(subset=["date", "sku", "quantity", "unit_price"]).reset_index(drop=True)


def _unit_price(df, qty, price_cols, total_cols):
    p = _pick(df, price_cols)
    if p:
        price = _num(df[p])
        if price.notna().any():
            return price
    t = _pick(df, total_cols)
    if t:
        return _num(df[t]) / qty.replace(0, np.nan)
    raise ValueError("Could not find a price or amount column in this file.")


# ---------------------------------------------------------------- Flipkart


def parse_flipkart(raw: bytes, filename: str) -> Bundle:
    df = _read_table(raw, filename, want=("sku", "order"))
    sku_c = _pick(df, ["sku", "seller_sku", "sku_id", "sku_code"])
    qty_c = _pick(df, ["quantity", "item_quantity", "qty", "units"])
    date_c = _pick(df, ["order_date", "ordered_on", "order_item_date", "order_approved_date", "invoice_date"])
    if not (sku_c and qty_c and date_c):
        raise ValueError(
            "This does not look like a Flipkart orders export (need SKU, quantity and order date columns). "
            f"Columns found: {', '.join(list(df.columns)[:12])}"
        )
    notes = []
    qty = _num(df[qty_c])
    price = _unit_price(
        df,
        qty,
        ["selling_price_per_item", "price_per_unit", "unit_price"],
        ["invoice_amount", "buyer_invoice_amount", "order_item_value", "total_price", "selling_price"],
    )
    name_c = _pick(df, ["product", "product_title", "item_description", "title", "product_name"])
    status_c = _pick(df, ["order_status", "status"])
    event_c = _pick(df, ["event_type"])
    drop = pd.Series(False, index=df.index)
    neg = None
    if status_c:
        drop |= df[status_c].str.contains(r"cancel|unship", case=False, regex=True)
    if event_c:
        ev = df[event_c].str.lower()
        drop |= ev.str.contains("cancel", regex=False)
        neg = ev.str.contains("return", regex=False)
        if neg.any():
            notes.append(f"{int(neg.sum())} returns were subtracted from sales.")
    if drop.any():
        notes.append(f"{int(drop.sum())} cancelled orders were skipped.")
    notes.append("Flipkart amounts include GST and shipping paid by the buyer, so profit numbers are approximate.")
    sales = _sales_frame(
        df,
        _clean_sku(df[sku_c]),
        df[name_c] if name_c else None,
        qty,
        _dates(df[date_c]),
        price,
        status_drop=drop,
        negative=neg,
    )
    return Bundle("flipkart", sales=sales, notes=notes)


# ---------------------------------------------------------------- Amazon


def parse_amazon(raw: bytes, filename: str) -> Bundle:
    df = _read_table(raw, filename, want=("sku", "order"))
    sku_c = _pick(df, ["sku", "merchant_sku", "seller_sku"])
    qty_c = _pick(df, ["quantity", "quantity_purchased", "units_ordered"])
    date_c = _pick(df, ["purchase_date", "invoice_date", "order_date", "last_updated_date"])
    if not (sku_c and qty_c and date_c):
        raise ValueError(
            "This does not look like an Amazon orders or tax report (need SKU, quantity and a date column). "
            "Use 'All Orders' or the 'Tax / MTR' report, not the Business Reports summary. "
            f"Columns found: {', '.join(list(df.columns)[:12])}"
        )
    notes = []
    qty = _num(df[qty_c])
    price = _unit_price(
        df,
        qty,
        [],
        ["tax_exclusive_gross", "item_price", "invoice_amount", "ordered_product_sales"],
    )
    name_c = _pick(df, ["product_name", "item_description", "title"])
    drop = pd.Series(False, index=df.index)
    for c in ("order_status", "item_status"):
        if c in df.columns:
            drop |= df[c].str.contains("cancel", case=False, regex=False)
    neg = None
    if "transaction_type" in df.columns:
        tt = df["transaction_type"].str.lower()
        drop |= tt.str.contains("cancel", regex=False)
        neg = tt.str.contains("refund", regex=False)
        if neg.any():
            notes.append(f"{int(neg.sum())} refunds were subtracted from sales.")
    if drop.any():
        notes.append(f"{int(drop.sum())} cancelled orders were skipped.")
    sales = _sales_frame(
        df,
        _clean_sku(df[sku_c]),
        df[name_c] if name_c else None,
        qty,
        _dates(df[date_c]),
        price,
        status_drop=drop,
        negative=neg,
    )
    return Bundle("amazon", sales=sales, notes=notes)


# ---------------------------------------------------------------- Shopify


def _fill_by_order(df: pd.DataFrame, col: str) -> pd.Series:
    """Shopify only writes order-level fields on the first line of an order. Copy them to the other lines."""
    s = df[col].replace("", pd.NA)
    return s.groupby(df["name"]).transform(lambda x: x.ffill().bfill())


def parse_shopify_products(df: pd.DataFrame) -> Bundle:
    df = df.copy()
    if "handle" in df.columns:
        handle = df["handle"].replace("", pd.NA).ffill()  # variant rows repeat (or leave blank) the handle
        for c in ("title", "vendor", "type", "product_category"):
            if c in df.columns:
                df[c] = df[c].replace("", pd.NA).groupby(handle).transform(lambda x: x.ffill().bfill())
    sku = _clean_sku(df["variant_sku"])
    df = df.assign(_sku=sku).dropna(subset=["_sku"]).drop_duplicates("_sku", keep="last")
    prods = pd.DataFrame({"sku": df["_sku"]})
    title = df["title"].fillna("") if "title" in df.columns else pd.Series("", index=df.index)
    opts = [df[c].fillna("") for c in ("option1_value", "option2_value", "option3_value") if c in df.columns]
    if opts:
        suffix = opts[0].astype(str)
        for o in opts[1:]:
            suffix = suffix.str.cat(o.astype(str), sep=" ")
        suffix = suffix.str.strip().replace("Default Title", "")
        title = (title.astype(str) + " " + suffix).str.strip()
    prods["name"] = title.str.slice(0, 200).replace("", pd.NA)
    cat = None
    for c in ("type", "product_category"):
        if c in df.columns:
            v = df[c].astype(str).str.strip().replace({"": pd.NA, "nan": pd.NA})
            cat = v if cat is None else cat.fillna(v)
    prods["category"] = cat.str.slice(0, 100) if cat is not None else pd.NA
    if "vendor" in df.columns:
        prods["supplier"] = df["vendor"].astype(str).str.strip().str.slice(0, 200).replace({"": pd.NA, "nan": pd.NA})
    inv = None
    if "variant_inventory_qty" in df.columns:
        stock = _num(df["variant_inventory_qty"])
        inv = pd.DataFrame({"sku": df["_sku"], "current_stock": stock.clip(lower=0)}).dropna()
        inv["lead_time_days"] = 7
    notes = ["Products file: names, categories, suppliers and stock were imported. Upload an Orders file for sales."]
    return Bundle("shopify", products=prods.reset_index(drop=True), inventory=inv, notes=notes)


def parse_shopify(raw: bytes, filename: str) -> Bundle:
    df = _read_table(raw, filename, want=("lineitem", "variant"))
    if "variant_sku" in df.columns and "lineitem_sku" not in df.columns:
        return parse_shopify_products(df)
    need = ["name", "lineitem_quantity", "lineitem_price"]
    if any(c not in df.columns for c in need) or "created_at" not in df.columns:
        raise ValueError(
            "This does not look like a Shopify orders export (need Name, Created at, Lineitem quantity and price). "
            f"Columns found: {', '.join(list(df.columns)[:12])}"
        )
    df = df.copy()
    df["created_at"] = _fill_by_order(df, "created_at")
    notes = []
    drop = pd.Series(False, index=df.index)
    if "cancelled_at" in df.columns:
        drop |= _fill_by_order(df, "cancelled_at").notna()
    if "financial_status" in df.columns:
        drop |= _fill_by_order(df, "financial_status").fillna("").str.lower().eq("voided")
    if drop.any():
        notes.append(f"{int(drop.sum())} cancelled or voided lines were skipped.")
    qty = _num(df["lineitem_quantity"])
    price = _num(df["lineitem_price"])
    if "lineitem_discount" in df.columns:
        price = price - _num(df["lineitem_discount"]).fillna(0) / qty.replace(0, np.nan)
    item_name = df["lineitem_name"] if "lineitem_name" in df.columns else df["name"]
    sku = _clean_sku(df["lineitem_sku"]) if "lineitem_sku" in df.columns else pd.Series(pd.NA, index=df.index)
    missing = sku.isna()
    if missing.any():
        sku = sku.fillna(item_name.astype(str).str.strip().str.slice(0, 100).replace("", pd.NA))
        notes.append(f"{int(missing.sum())} lines had no SKU, so the product name was used instead.")
    vendor = df["vendor"] if "vendor" in df.columns else None
    sales = _sales_frame(df, sku, item_name, qty, _dates(df["created_at"]), price, status_drop=drop, supplier=vendor)
    return Bundle("shopify", sales=sales, notes=notes)


# ---------------------------------------------------------------- Tally

_XML_DECL = re.compile(r"^\s*<\?xml[^>]*\?>", re.I)
_BAD_REFS = re.compile(r"&#(?:x0*[0-9a-f]|x1[0-9a-f]|0*[0-9]|0*1[0-9]|0*2[0-9]|0*3[01]);", re.I)
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_NUM = re.compile(r"-?\d[\d,]*\.?\d*")


def _xnum(text) -> float | None:
    """'250.00/Nos', ' 3 Nos', '-1,200.50' -> first number."""
    if text is None:
        return None
    m = _NUM.search(str(text))
    return float(m.group().replace(",", "")) if m else None


def _xt(el, tag, default=None):
    c = el.find(tag)
    return (c.text or "").strip() if c is not None and c.text else default


def _tally_gst(item) -> float | None:
    """Total GST % from the latest GST details block: IGST, or CGST + SGST."""
    blocks = item.findall("GSTDETAILS.LIST")
    if not blocks:
        return None
    rates: dict[str, float] = {}
    for rd in blocks[-1].iter("RATEDETAILS.LIST"):
        head = _xt(rd, "GSTRATEDUTYHEAD", "").lower()
        val = _xnum(_xt(rd, "GSTRATE"))
        if head and val is not None:
            rates[head] = val
    if not rates:
        return None
    if "integrated tax" in rates:
        return rates["integrated tax"]
    total = sum(v for k, v in rates.items() if "central" in k or "state" in k or "ut" in k)
    return total or None


_NOT_EXPENSE = re.compile(r"\b(bank|cash|cgst|sgst|igst|gst|tds|tcs|duties|input|output)\b", re.I)


def _tally_expense_rows(v) -> list[dict]:
    """Payment voucher: debited ledgers (ISDEEMEDPOSITIVE=Yes) that are not bank / cash / tax are expenses."""
    rows = []
    d = _xt(v, "DATE", "")
    for e in [*v.findall("ALLLEDGERENTRIES.LIST"), *v.findall("LEDGERENTRIES.LIST")]:
        if _xt(e, "ISDEEMEDPOSITIVE", "No").lower() != "yes":
            continue
        name = _xt(e, "LEDGERNAME", "")
        amt = _xnum(_xt(e, "AMOUNT"))
        if not name or not amt or _NOT_EXPENSE.search(name):
            continue
        rows.append({"date": d, "category": name, "amount": abs(amt)})
    return rows


def parse_tally(raw: bytes, filename: str = "") -> Bundle:
    from defusedxml import DefusedXmlException
    from defusedxml import ElementTree as ET

    text = _CTRL.sub("", _BAD_REFS.sub("", _decode(raw)))
    text = _XML_DECL.sub("", text, count=1)
    try:
        root = ET.fromstring(text)
    except DefusedXmlException:
        raise ValueError("This XML file uses features that are not allowed for safety.")
    except ET.ParseError as e:
        raise ValueError(f"This is not a valid Tally XML file ({e}).")

    sales_rows, purchase_rows, expense_rows = [], [], []
    skipped = {"cancelled": 0, "optional": 0}
    for v in root.iter("VOUCHER"):
        vtype = (v.get("VCHTYPE") or _xt(v, "VOUCHERTYPENAME", "")).strip().lower()
        if v.get("ACTION", "").lower() == "delete":
            continue
        if _xt(v, "ISCANCELLED", "No").lower() == "yes":
            skipped["cancelled"] += 1
            continue
        if _xt(v, "ISOPTIONAL", "No").lower() == "yes":
            skipped["optional"] += 1
            continue
        if vtype == "payment":
            expense_rows.extend(_tally_expense_rows(v))
            continue
        if "credit note" in vtype:
            kind, sign = "sales", -1
        elif "debit note" in vtype:
            continue
        elif "purchase" in vtype:
            kind, sign = "purchase", 1
        elif "sales" in vtype or vtype in ("tax invoice", "invoice", "retail invoice"):
            kind, sign = "sales", 1
        else:
            continue
        d = _xt(v, "DATE", "")
        party = _xt(v, "PARTYLEDGERNAME") or _xt(v, "PARTYNAME")
        for e in [*v.findall("ALLINVENTORYENTRIES.LIST"), *v.findall("INVENTORYENTRIES.LIST")]:
            item = _xt(e, "STOCKITEMNAME")
            qty = _xnum(_xt(e, "BILLEDQTY") or _xt(e, "ACTUALQTY"))
            if not item or not qty:
                continue
            amount = _xnum(_xt(e, "AMOUNT"))
            rate = _xnum(_xt(e, "RATE"))
            unit = abs(amount) / abs(qty) if amount else rate
            if not unit:
                continue
            row = {"date": d, "sku": item, "quantity": sign * abs(qty), "unit_price": unit, "name": item}
            if kind == "sales":
                sales_rows.append(row)
            else:
                purchase_rows.append({**row, "unit_cost": unit, "supplier": party})

    prod_rows, inv_rows = [], []
    for it in root.iter("STOCKITEM"):
        name = it.get("NAME") or _xt(it, "NAME")
        if not name:
            continue
        parent = _xt(it, "CATEGORY") or _xt(it, "PARENT")
        if parent and parent.lower() in ("primary", "&#4; not applicable"):
            parent = None
        prod_rows.append({"sku": name.strip(), "name": name.strip(), "category": parent, "gst_rate": _tally_gst(it)})
        bal = _xnum(_xt(it, "CLOSINGBALANCE"))
        if bal is not None:
            inv_rows.append({"sku": name.strip(), "current_stock": max(bal, 0.0), "lead_time_days": 7})

    notes = []
    if skipped["cancelled"] or skipped["optional"]:
        notes.append(f"Skipped {skipped['cancelled']} cancelled and {skipped['optional']} optional vouchers.")
    if not sales_rows and not prod_rows and not expense_rows:
        raise ValueError(
            "No sales vouchers or stock items found. In Tally export 'Day Book' or 'Sales Register' with "
            "inventory details (Gateway of Tally > Display > Day Book > Export > XML), or 'Stock Items' masters."
        )

    sales = pd.DataFrame(sales_rows) if sales_rows else None
    purchases = pd.DataFrame(purchase_rows) if purchase_rows else None
    products = pd.DataFrame(prod_rows) if prod_rows else None
    if sales is not None:
        sales["date"] = pd.to_datetime(sales["date"], format="%Y%m%d", errors="coerce")
        if purchases is not None:
            purchases["date"] = pd.to_datetime(purchases["date"], format="%Y%m%d", errors="coerce")
            cost = _latest_cost(purchases)
            sales["unit_cost"] = sales["sku"].map(cost)
            notes.append(f"Purchase cost taken from {len(cost)} products' recent purchase vouchers.")
            sup = _latest_supplier(purchases)
            sales["supplier"] = sales["sku"].map(sup)
        sales = sales.dropna(subset=["date"])
    expenses = pd.DataFrame(expense_rows) if expense_rows else None
    if expenses is not None:
        expenses["date"] = pd.to_datetime(expenses["date"], format="%Y%m%d", errors="coerce")
        expenses = expenses.dropna(subset=["date"])
        notes.append(
            f"{len(expenses)} expense entries taken from Payment vouchers (bank, cash and tax ledgers skipped)."
        )
    return Bundle(
        "tally",
        expenses=expenses,
        sales=sales,
        products=products,
        inventory=pd.DataFrame(inv_rows) if inv_rows else None,
        purchases=purchases,
        notes=notes,
    )


def _latest_cost(purchases: pd.DataFrame) -> pd.Series:
    """Quantity-weighted average purchase rate over each product's most recent 90 days of purchases."""
    p = purchases.dropna(subset=["date"]).copy()
    p = p[p["quantity"] > 0]
    last = p.groupby("sku")["date"].transform("max")
    p = p[p["date"] >= last - pd.Timedelta(days=90)]
    p["w"] = p["unit_cost"] * p["quantity"]
    g = p.groupby("sku")
    return g["w"].sum() / g["quantity"].sum()


def _latest_supplier(purchases: pd.DataFrame) -> pd.Series:
    p = purchases.dropna(subset=["date", "supplier"]).sort_values("date")
    return p.groupby("sku")["supplier"].last()


# ---------------------------------------------------------------- entry point


def detect(raw: bytes, filename: str) -> str:
    head = _decode(raw[:4000]).lstrip().lower()
    if head.startswith("<") and (
        "<envelope" in head or "<tallymessage" in head or "<?xml" in head or "<voucher" in head
    ):
        return "tally"
    try:
        df = _read_table(raw, filename, want=("sku",))
    except Exception:
        raise ValueError("Could not tell what this file is. Pick the source (Tally, Flipkart, Amazon, Shopify).")
    cols = set(df.columns)
    if "lineitem_sku" in cols or "lineitem_name" in cols or "variant_sku" in cols:
        return "shopify"
    if "amazon_order_id" in cols or "transaction_type" in cols and "invoice_amount" in cols:
        return "amazon"
    if cols & {"order_item_id", "fsn", "seller_sku"} or ("sku" in cols and "order_date" in cols):
        return "flipkart"
    raise ValueError("Could not tell what this file is. Pick the source (Tally, Flipkart, Amazon, Shopify).")


def parse(source: str, raw: bytes, filename: str) -> Bundle:
    if source == "auto":
        source = detect(raw, filename)
    fn = {"tally": parse_tally, "flipkart": parse_flipkart, "amazon": parse_amazon, "shopify": parse_shopify}.get(
        source
    )
    if fn is None:
        raise ValueError("Unknown import source")
    return fn(raw, filename)
