"""The shop's own item list: add, edit and delete items, and move stock up or down.

Reads and writes the same `products` (name, supplier, ordering rules) and `inventory`
(stock in hand, delivery days) tables that file uploads fill, so everything stays in sync
with the forecasts and the order plan.
"""

import re
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import case, func, select

from .. import auth, db, services

router = APIRouter(prefix="/api", tags=["items"])

MAX_ITEMS = 1000
SKU_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.\-]{0,99}$")
PRODUCT_FIELDS = ("name", "category", "gst_rate", "moq", "pack_size", "supplier", "supplier_phone")
INVENTORY_FIELDS = ("current_stock", "lead_time_days")


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class _ItemFields(BaseModel):
    name: str | None = Field(None, max_length=200)
    category: str | None = Field(None, max_length=100)
    current_stock: float | None = Field(None, ge=0, le=1e9)
    lead_time_days: int | None = Field(None, ge=1, le=365)
    gst_rate: float | None = Field(None, ge=0, le=40)
    moq: float | None = Field(None, ge=0, le=1e9)
    pack_size: float | None = Field(None, ge=1, le=1e9)
    supplier: str | None = Field(None, max_length=200)
    supplier_phone: str | None = Field(None, max_length=30)

    @field_validator("name", "category", "supplier", "supplier_phone", mode="before")
    @classmethod
    def _strip(cls, value):
        return _clean_text(value) if isinstance(value, str) else value

    @field_validator("supplier_phone")
    @classmethod
    def _phone(cls, value):
        if value is None:
            return None
        value = re.sub(r"[^0-9+]", "", value)
        return value or None


class ItemIn(_ItemFields):
    """A new item. Name is required; the code (SKU) is made for you when left blank."""

    sku: str | None = Field(None, max_length=100)

    @field_validator("sku", mode="before")
    @classmethod
    def _sku(cls, value):
        return _clean_text(value) if isinstance(value, str) else value

    @model_validator(mode="after")
    def _need_name(self):
        if not self.name:
            raise ValueError("Item name is required")
        if self.sku is not None and not SKU_OK.match(self.sku):
            raise ValueError("Item code can use letters, numbers, space, dash, dot and underscore only")
        return self


class ItemPatch(_ItemFields):
    """Only the fields that are sent are changed. Send null to clear an optional field."""


class StockIn(BaseModel):
    sku: str = Field(max_length=100)
    change: float | None = Field(None, ge=-1e9, le=1e9)
    set_to: float | None = Field(None, ge=0, le=1e9)

    @model_validator(mode="after")
    def _one_of(self):
        if (self.change is None) == (self.set_to is None):
            raise ValueError("Send either change or set_to")
        return self


def _known_skus(c, uid: int) -> set[str]:
    out: set[str] = set()
    for name in ("products", "inventory", "sales"):
        t = db.TABLES[name]
        out.update(r[0] for r in c.execute(select(t.c.sku).where(t.c.user_id == uid).distinct()) if r[0])
    return out


def _num(x):
    return None if x is None else float(x)


@router.get("/items")
def list_items(uid: int = Depends(auth.current_user)):
    """Every item the shop has: from the item list, the stock file and the sales history."""
    T = db.TABLES
    with db.engine.connect() as c:
        prod = {r.sku: r for r in c.execute(select(T["products"]).where(T["products"].c.user_id == uid))}
        inv = {r.sku: r for r in c.execute(select(T["inventory"]).where(T["inventory"].c.user_id == uid))}
        s = T["sales"]
        last = c.execute(select(func.max(s.c.date)).where(s.c.user_id == uid)).scalar()
        sales: dict = {}
        if last is not None:
            if isinstance(last, str):
                last = datetime.fromisoformat(last)
            c90, c30 = last - timedelta(days=90), last - timedelta(days=30)
            q = (
                select(
                    s.c.sku,
                    func.avg(case((s.c.date > c90, s.c.unit_price))),
                    func.avg(case((s.c.date > c90, s.c.unit_cost))),
                    func.sum(case((s.c.date > c30, s.c.quantity), else_=0)),
                )
                .where(s.c.user_id == uid)
                .group_by(s.c.sku)
            )
            sales = {r[0]: r[1:] for r in c.execute(q)}

    items = []
    for sku in set(prod) | set(inv) | set(sales):
        p, i, sl = prod.get(sku), inv.get(sku), sales.get(sku)
        price, cost = (_num(sl[0]), _num(sl[1])) if sl else (None, None)
        items.append(
            {
                "sku": sku,
                "name": p.name if p is not None else None,
                "category": p.category if p is not None else None,
                "current_stock": _num(i.current_stock) if i is not None else None,
                "lead_time_days": int(i.lead_time_days) if i is not None and i.lead_time_days is not None else None,
                "gst_rate": _num(p.gst_rate) if p is not None else None,
                "moq": _num(p.moq) if p is not None else None,
                "pack_size": _num(p.pack_size) if p is not None else None,
                "supplier": p.supplier if p is not None else None,
                "supplier_phone": p.supplier_phone if p is not None else None,
                "price": round(price, 2) if price is not None else None,
                "cost": round(cost, 2) if cost is not None else None,
                "sold_30d": round(float(sl[2] or 0), 1) if sl else 0.0,
                "has_sales": sl is not None,
            }
        )
    items.sort(key=lambda x: ((x["name"] or x["sku"]).lower(), x["sku"]))
    return {"items": items}


def _next_code(known: set[str]) -> str:
    top = 0
    for k in known:
        m = re.fullmatch(r"ITM-(\d+)", k)
        if m:
            top = max(top, int(m.group(1)))
    return f"ITM-{top + 1:04d}"


@router.post("/items")
def create_item(body: ItemIn, uid: int = Depends(auth.current_user)):
    T = db.TABLES
    with db.engine.begin() as c:
        known = _known_skus(c, uid)
        if len(known) >= MAX_ITEMS:
            raise HTTPException(409, f"You can keep up to {MAX_ITEMS} items.")
        sku = body.sku or _next_code(known)
        if sku.lower() in {k.lower() for k in known}:
            raise HTTPException(409, f"An item with code {sku} already exists.")
        c.execute(T["products"].insert().values(user_id=uid, sku=sku, **{f: getattr(body, f) for f in PRODUCT_FIELDS}))
        c.execute(
            T["inventory"]
            .insert()
            .values(
                user_id=uid,
                sku=sku,
                current_stock=body.current_stock if body.current_stock is not None else 0.0,
                lead_time_days=body.lead_time_days or 7,
            )
        )
    services.bump(uid)
    db.audit(uid, "item_add", sku)
    return {"ok": True, "sku": sku}


@router.patch("/items/{sku:path}")
def update_item(sku: str, body: ItemPatch, uid: int = Depends(auth.current_user)):
    data = body.model_dump(exclude_unset=True)
    if "name" in data and not data["name"]:
        raise HTTPException(422, "Item name cannot be empty")
    if "current_stock" in data and data["current_stock"] is None:
        raise HTTPException(422, "Stock cannot be empty")
    T = db.TABLES
    with db.engine.begin() as c:
        if sku not in _known_skus(c, uid):
            raise HTTPException(404, "Item not found")
        for table, fields, defaults in (
            ("products", PRODUCT_FIELDS, {}),
            ("inventory", INVENTORY_FIELDS, {"current_stock": 0.0, "lead_time_days": 7}),
        ):
            vals = {k: data[k] for k in fields if k in data}
            if table == "inventory" and "lead_time_days" in vals and vals["lead_time_days"] is None:
                vals["lead_time_days"] = 7
            if not vals:
                continue
            t = T[table]
            done = c.execute(t.update().where(t.c.user_id == uid, t.c.sku == sku).values(**vals))
            if done.rowcount == 0:  # the item came from a sales file only: create its row now
                c.execute(t.insert().values(user_id=uid, sku=sku, **{**defaults, **vals}))
    services.bump(uid)
    db.audit(uid, "item_edit", sku)
    return {"ok": True, "sku": sku}


@router.delete("/items/{sku:path}")
def delete_item(
    sku: str,
    history: bool = Query(False, description="also delete this item's sales history"),
    uid: int = Depends(auth.current_user),
):
    T = db.TABLES
    with db.engine.begin() as c:
        if sku not in _known_skus(c, uid):
            raise HTTPException(404, "Item not found")
        for name in ("products", "inventory", "stock_history") + (("sales",) if history else ()):
            t = T[name]
            c.execute(t.delete().where(t.c.user_id == uid, t.c.sku == sku))
        kept = (not history) and c.execute(
            select(T["sales"].c.id).where(T["sales"].c.user_id == uid, T["sales"].c.sku == sku).limit(1)
        ).first() is not None
    services.bump(uid)
    db.audit(uid, "item_delete", f"{sku} history={history}")
    return {"ok": True, "kept_history": bool(kept)}


@router.post("/items/stock")
def change_stock(body: StockIn, uid: int = Depends(auth.current_user)):
    """Add to or take from stock (`change`), or set the exact number in hand (`set_to`)."""
    t = db.TABLES["inventory"]
    with db.engine.begin() as c:
        if body.sku not in _known_skus(c, uid):
            raise HTTPException(404, "Item not found")
        row = c.execute(select(t.c.current_stock).where(t.c.user_id == uid, t.c.sku == body.sku)).first()
        have = float(row[0] or 0) if row else 0.0
        new = body.set_to if body.set_to is not None else have + float(body.change)
        if new < 0:
            raise HTTPException(422, f"Not enough stock: you have {have:g}.")
        new = round(float(new), 3)
        if row:
            c.execute(t.update().where(t.c.user_id == uid, t.c.sku == body.sku).values(current_stock=new))
        else:
            c.execute(t.insert().values(user_id=uid, sku=body.sku, current_stock=new, lead_time_days=7))
    services.bump(uid)
    db.audit(uid, "stock", f"{body.sku} {have:g}->{new:g}")
    return {"ok": True, "sku": body.sku, "current_stock": new}
