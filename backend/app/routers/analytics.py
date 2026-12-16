from collections import Counter
from datetime import date
from statistics import NormalDist
from urllib.parse import quote

import numpy as np
import pandas as pd
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import select

from .. import auth, cashflow, db, festivals, forecast, ingest, insights, inventory, mailer, services
from ..schemas import DashboardOut, SkuOut

router = APIRouter(prefix="/api", tags=["analytics"])


def _label(row: dict) -> str:
    return row.get("name") or row["sku"]


def compute_dashboard(
    uid: int,
    horizon: int = 90,
    opening_cash: float = 1000000,
    delay: int = 7,
    ordering_cost: float = 500,
    holding_rate: float = 0.2,
    service: float = 0.95,
    sales_mult: float = 1.0,
    supplier_delay: int = 0,
    supplier_terms: int = 0,
    gst_rate: float = 0,
    loan_emi: float = 0,
    festivals_on: str | None = None,
    promo_discount: float = 0,
    promo_start: int = 0,
    promo_days: int = 7,
    gst_inclusive: bool = False,
) -> dict:
    """Everything the dashboard shows. A plain function so other endpoints (email, WhatsApp) can reuse it."""
    fest = None if festivals_on is None else [k for k in festivals_on.split(",") if k]
    sales, fc, prices = services.state(uid, horizon, None if fest is None else festivals.normalize(fest))
    prod = services.products(uid)
    inv = ingest.load("inventory", uid)
    warnings: list[str] = []
    inventory_missing = inv is None
    if inventory_missing:
        inv = inventory.default_inventory(fc)
        warnings.append(
            "No stock file uploaded. We assumed you hold 14 days of stock for every product, so the reorder advice "
            "below is only a placeholder. Upload your current stock to get real advice."
        )
    else:
        absent = sorted(set(fc) - set(inv.sku.astype(str)))
        if absent:
            warnings.append(
                f"{len(absent)} products in your sales have no row in your stock file, so they are not in the order "
                f"plan (for example {_label({'sku': absent[0], **prod.get(absent[0], {})})})."
            )
    censored = int(sum(v.get("censored_days", 0) for v in fc.values()))
    if censored:
        warnings.append(
            f"{censored} days with zero sales were treated as out-of-stock days (from your stock history), "
            "not as lack of demand."
        )
    if sales_mult != 1.0:
        fc = {k: {**v, "fc": v["fc"] * sales_mult, "sigma": v["sigma"] * sales_mult} for k, v in fc.items()}
    promo = None
    price_mult = None
    if promo_discount > 0:
        elast, learned = forecast.price_elasticity(sales)
        units, price_mult, uplift = forecast.promo_effect(horizon, promo_discount, promo_start, promo_days, elast)
        fc = {k: {**v, "fc": v["fc"] * units} for k, v in fc.items()}
        promo = {
            "discount_pct": promo_discount,
            "start_day": promo_start,
            "days": promo_days,
            "elasticity": round(elast, 2),
            "learned_from_history": learned,
            "uplift_pct": round((uplift - 1) * 100),
        }
        if not learned:
            warnings.append(
                "Sale uplift is a standard estimate. Your history has too few days sold at a lower price to learn it."
            )
    inv = inv.assign(lead_time_days=inv.lead_time_days + supplier_delay)
    exp = ingest.load("expenses", uid)
    last = sales.date.max()
    start = last + pd.Timedelta(days=1)
    z = NormalDist().inv_cdf(service)
    plan = inventory.plan(inv, fc, prices, start, ordering_cost, holding_rate, z, products=prod)
    orders = [
        {"sku": p["sku"], "qty": p["order_qty"], "arrive": p["lead_time_days"], "pay": supplier_terms}
        for p in plan
        if p["order_qty"] > 0
    ]
    gst_rates = {k: v["gst_rate"] for k, v in prod.items() if "gst_rate" in v}
    cf = cashflow.project(
        sales,
        exp,
        fc,
        prices,
        start,
        horizon,
        opening_cash,
        delay,
        orders,
        gst_rate,
        loan_emi,
        price_mult=price_mult,
        gst_rates=gst_rates,
        gst_inclusive=gst_inclusive,
    )
    hist = (
        sales.assign(r=sales.quantity * sales.unit_price)
        .groupby("date")
        .r.sum()
        .reindex(pd.date_range(last - pd.Timedelta(days=59), last), fill_value=0)
    )
    return {
        "meta": {
            "last_data": last.date().isoformat(),
            "skus": len(fc),
            "history_days": int((last - sales.date.min()).days) + 1,
        },
        "summary": cf["summary"],
        "alerts": cf["alerts"],
        "runway_days": cf["runway_days"],
        "actions": services.actions(plan, cf),
        "po": {"count": len(orders), "total": cf["po_total"]},
        "expense_per_day": cf["expense_per_day"],
        "sales": {
            "hist_dates": [d.date().isoformat() for d in hist.index],
            "hist_revenue": hist.round(0).tolist(),
            "dates": cf["dates"],
            "revenue": cf["revenue"],
            "revenue_low": cf["revenue_low"],
            "revenue_high": cf["revenue_high"],
        },
        "cashflow": {
            "dates": cf["dates"],
            "balance": cf["balance"],
            "balance_low": cf["balance_low"],
            "balance_high": cf["balance_high"],
        },
        "inventory": plan,
        "inventory_counts": dict(Counter(p["status"] for p in plan)),
        "warnings": warnings,
        "inventory_missing": inventory_missing,
        "censored_days": censored,
        "promo": promo,
        "festivals_upcoming": forecast.festival_report(
            sales, horizon, services.get_festivals(uid) if fest is None else festivals.normalize(fest)
        ),
    }


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    uid: int = Depends(auth.current_user),
    horizon: int = Query(90, ge=30, le=180),
    opening_cash: float = Query(1000000, ge=0, le=1e12),
    delay: int = Query(7, ge=0, le=60),
    ordering_cost: float = Query(500, gt=0, le=1e7),
    holding_rate: float = Query(0.2, gt=0, le=1),
    service: float = Query(0.95, gt=0.5, lt=0.999),
    sales_mult: float = Query(1.0, ge=0.2, le=3.0),
    supplier_delay: int = Query(0, ge=0, le=60),
    supplier_terms: int = Query(0, ge=0, le=60),
    gst_rate: float = Query(0, ge=0, le=28),
    loan_emi: float = Query(0, ge=0, le=1e9),
    festivals_on: str | None = Query(
        None, max_length=500, description="comma list; default = this shop's saved choice"
    ),
    promo_discount: float = Query(0, ge=0, le=70),
    promo_start: int = Query(0, ge=0, le=179),
    promo_days: int = Query(7, ge=1, le=60),
    gst_inclusive: bool = Query(False),
):
    return compute_dashboard(
        uid,
        horizon,
        opening_cash,
        delay,
        ordering_cost,
        holding_rate,
        service,
        sales_mult,
        supplier_delay,
        supplier_terms,
        gst_rate,
        loan_emi,
        festivals_on,
        promo_discount,
        promo_start,
        promo_days,
        gst_inclusive,
    )


@router.get("/sku/{sku}", response_model=SkuOut)
def sku_detail(sku: str, uid: int = Depends(auth.current_user), horizon: int = Query(90, ge=30, le=180)):
    sales, fc, _ = services.state(uid, horizon)
    if sku not in fc:
        raise HTTPException(404, "Unknown product")
    end = sales.date.max()
    full = forecast.daily_series(sales, sku, end, services.stockouts(uid).get(sku))
    y = full.tail(60)
    f = fc[sku]
    dates = pd.date_range(end + pd.Timedelta(days=1), periods=horizon)
    return {
        "sku": sku,
        "name": services.products(uid).get(sku, {}).get("name"),
        "censored_days": int(f.get("censored_days", 0)),
        "method": f["method"],
        "sigma": round(float(f["sigma"]), 2),
        "hist_dates": [d.date().isoformat() for d in y.index],
        "hist": np.round(y.values, 2).tolist(),
        "dates": [d.date().isoformat() for d in dates],
        "fc": np.round(f["fc"][:horizon], 2).tolist(),
        "explain": forecast.explain(full.values, f),
    }


@router.get("/insights")
def insights_view(
    uid: int = Depends(auth.current_user),
    horizon: int = Query(90, ge=30, le=180),
    service: float = Query(0.95, gt=0.5, lt=0.999),
    ordering_cost: float = Query(500, gt=0, le=1e7),
    holding_rate: float = Query(0.2, gt=0, le=1),
):
    sales, fc, prices = services.state(uid, horizon)
    inv = ingest.load("inventory", uid)
    if inv is None:
        inv = inventory.default_inventory(fc)
    exp = ingest.load("expenses", uid)
    start = sales.date.max() + pd.Timedelta(days=1)
    z = NormalDist().inv_cdf(service)
    prod = services.products(uid)
    plan = inventory.plan(inv, fc, prices, start, ordering_cost, holding_rate, z, products=prod)
    names = {k: v["name"] for k, v in prod.items() if isinstance(v.get("name"), str)}
    return insights.build(sales, fc, prices, plan, exp, names)


@router.get("/accuracy")
def accuracy(uid: int = Depends(auth.current_user)):
    """How well the forecast did on the last 4 weeks, in plain words."""
    return services.accuracy(uid)


@router.get("/festivals")
def festival_settings(uid: int = Depends(auth.current_user)):
    return {"catalog": festivals.catalog(), "selected": list(services.get_festivals(uid))}


@router.put("/festivals")
def set_festival_settings(uid: int = Depends(auth.current_user), selected: list[str] = Body(..., embed=True)):
    unknown = [k for k in selected if k not in festivals.ALL_KEYS]
    if unknown:
        raise HTTPException(422, f"Unknown festival: {unknown[0]}")
    chosen = services.set_festivals(uid, selected)
    db.audit(uid, "festivals", ",".join(chosen))
    return {"selected": list(chosen)}


@router.post("/alerts/email")
def email_alerts(
    uid: int = Depends(auth.current_user),
    horizon: int = Query(90, ge=30, le=180),
    opening_cash: float = Query(1000000, ge=0, le=1e12),
):
    """Email the 'what to do today' list to the logged-in user."""
    d = compute_dashboard(uid, horizon=horizon, opening_cash=opening_cash)
    with db.engine.connect() as c:
        row = c.execute(select(db.User.email).where(db.User.id == uid)).first()
    if not row:
        raise HTTPException(401, "user not found")
    body = "What to do today\n\n" + "\n".join(f"- {a['text']}" for a in d["actions"])
    mailer.send(row.email, "Cash2Cart: what to do today", body)
    return {"ok": True}


# ---------- WhatsApp: ready-to-send text and click-to-chat links (no WhatsApp Business account needed) ----------
TEXT = {
    "en": {
        "title": "Cash2Cart summary for {d}",
        "order": "{n} product(s) to order today: {items}.",
        "none": "Nothing to order today.",
        "cash": "Cash lasts {days} days.",
        "cash_ok": "Cash is fine for the next {days} days.",
        "hello": "Hello {who}, please send the following:",
        "line": "{i}. {name}: {q} units",
        "thanks": "Thank you.",
        "supplier": "Sir/Madam",
    },
    "hi": {
        "title": "Cash2Cart सारांश, {d}",
        "order": "आज {n} प्रोडक्ट मंगवाने हैं: {items}।",
        "none": "आज कुछ मंगवाना नहीं है।",
        "cash": "कैश {days} दिन चलेगा।",
        "cash_ok": "अगले {days} दिन कैश की चिंता नहीं है।",
        "hello": "नमस्ते {who} जी, कृपया यह माल भेजें:",
        "line": "{i}. {name}: {q} नग",
        "thanks": "धन्यवाद।",
        "supplier": "सर/मैडम",
    },
}


def _wa_link(text: str, phone: str | None = None) -> str:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if len(digits) == 10:
        digits = "91" + digits  # assume an Indian mobile number
    base = f"https://wa.me/{digits}" if len(digits) >= 11 else "https://wa.me/"
    return f"{base}?text={quote(text)}"


@router.get("/whatsapp/summary")
def whatsapp_summary(
    uid: int = Depends(auth.current_user),
    lang: str = Query("en", pattern="^(en|hi)$"),
    horizon: int = Query(90, ge=30, le=180),
    opening_cash: float = Query(1000000, ge=0, le=1e12),
):
    t = TEXT[lang]
    d = compute_dashboard(uid, horizon=horizon, opening_cash=opening_cash)
    prod = services.products(uid)
    todo = [p for p in d["inventory"] if p["status"] in ("critical", "reorder") and p["order_qty"] > 0]
    lines = [t["title"].format(d=date.today().isoformat())]
    if todo:
        items = ", ".join(f"{_label({'sku': p['sku'], **prod.get(p['sku'], {})})} ({p['order_qty']})" for p in todo[:8])
        lines.append(t["order"].format(n=len(todo), items=items))
    else:
        lines.append(t["none"])
    if d["runway_days"] is not None:
        lines.append(t["cash"].format(days=d["runway_days"]))
    else:
        lines.append(t["cash_ok"].format(days=horizon))
    text = "\n".join(lines)
    return {"text": text, "link": _wa_link(text), "to_order": len(todo)}


@router.get("/whatsapp/orders")
def whatsapp_orders(
    uid: int = Depends(auth.current_user),
    lang: str = Query("en", pattern="^(en|hi)$"),
    horizon: int = Query(90, ge=30, le=180),
):
    """One ready-to-send order message per supplier, for everything that needs ordering."""
    t = TEXT[lang]
    d = compute_dashboard(uid, horizon=horizon)
    prod = services.products(uid)
    groups: dict[str, list] = {}
    for p in d["inventory"]:
        if p["order_qty"] > 0 and p["status"] in ("critical", "reorder"):
            groups.setdefault(prod.get(p["sku"], {}).get("supplier", ""), []).append(p)
    out = []
    for supplier, rows in groups.items():
        phone = next(
            (prod[r["sku"]]["supplier_phone"] for r in rows if "supplier_phone" in prod.get(r["sku"], {})), None
        )
        lines = [t["hello"].format(who=supplier or t["supplier"])]
        for i, r in enumerate(rows, 1):
            lines.append(
                t["line"].format(i=i, name=_label({"sku": r["sku"], **prod.get(r["sku"], {})}), q=r["order_qty"])
            )
        lines.append(t["thanks"])
        text = "\n".join(lines)
        out.append(
            {
                "supplier": supplier or None,
                "items": len(rows),
                "total_cost": round(sum(r["order_cost"] for r in rows), 0),
                "text": text,
                "link": _wa_link(text, phone),
            }
        )
    return {"orders": out}
