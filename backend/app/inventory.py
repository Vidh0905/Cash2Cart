import math

import numpy as np
import pandas as pd

from . import forecast

ORDER = {"critical": 0, "reorder": 1, "overstock": 2, "ok": 3}
KEEP_DAYS = 60  # dead-stock advice keeps this many days of cover and frees the rest


def default_inventory(fc):
    """Placeholder stock when the owner has not uploaded an inventory file. Callers must warn about it."""
    rows = [
        {"sku": s, "current_stock": int(round(float(np.mean(f["fc"][:14])) * 14)), "lead_time_days": 7}
        for s, f in fc.items()
    ]
    return pd.DataFrame(rows)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def round_order(qty, moq=None, pack=None) -> int:
    """Apply minimum order quantity, then round up to whole packs."""
    q = float(qty)
    if q <= 0:
        return 0
    if moq and q < moq:
        q = moq
    if pack and pack > 1:
        q = math.ceil(q / pack) * pack
    return int(math.ceil(q))


def abc_xyz(fc, prices) -> dict:
    """ABC by share of forecast revenue (A = top 80%, B = next 15%, C = rest). XYZ by forecast spread."""
    rev = {}
    for s, f in fc.items():
        if s in prices.index:
            rev[s] = float(np.mean(f["fc"])) * float(prices.at[s, "price"])
    total = sum(rev.values()) or 1.0
    out, cum = {}, 0.0
    for s, r in sorted(rev.items(), key=lambda kv: -kv[1]):
        cum += r
        abc = "A" if (cum - r) / total < 0.8 else "B" if (cum - r) / total < 0.95 else "C"
        mu = float(np.mean(fc[s]["fc"]))
        cv = fc[s]["sigma"] / mu if mu > 0 else 9.0
        out[s] = (abc, "X" if cv < 0.5 else "Y" if cv < 1.0 else "Z")
    return out


def dead_stock_action(stock, mu, cost, cover):
    """What to do with stock that will take months to sell, and how much cash it would free."""
    excess = max(stock - mu * KEEP_DAYS, 0.0)
    freed = round(excess * cost, 0)
    if cover >= 365:
        text = "Barely sells. Return it to the supplier or run a clearance sale."
    elif cover >= 180:
        text = "Very slow. Offer a discount or bundle it with a fast seller."
    else:
        text = "Slow. Pause reordering and promote it lightly."
    return text, freed


def plan(
    inv, fc, prices, start, ordering_cost=500.0, holding_rate=0.2, z=1.645, horizon=30, products=None, shortage=None
):
    """products: {sku: {name, moq, pack_size, lead_time_sd}}. shortage: unused hook for future supplier limits."""
    products = products or {}
    cls = abc_xyz(fc, prices)
    out = []
    for r in inv.itertuples(index=False):
        f = fc.get(r.sku)
        if f is None or r.sku not in prices.index:
            continue
        pr = products.get(r.sku, {})
        mu = float(np.mean(f["fc"][:horizon]))
        sigma = forecast.safety_sigma(f["sigma"])
        L = int(r.lead_time_days)
        sd_L = _num(pr.get("lead_time_sd")) or 0.0
        stock = float(r.current_stock)
        cost = float(prices.at[r.sku, "cost"])
        # Safety stock covers demand spread over the lead time AND the lead time itself being late.
        ss = z * math.sqrt(L * sigma**2 + (mu * sd_L) ** 2)
        rop = mu * L + ss
        h = max(holding_rate * cost, 1e-9)
        eoq = math.sqrt(2 * mu * 365 * ordering_cost / h) if mu > 0 else 0.0
        cover = stock / mu if mu > 0 else 9999.0
        if cover < L:
            status = "critical"
        elif stock <= rop:
            status = "reorder"
        elif cover > 90:
            status = "overstock"
        else:
            status = "ok"
        raw = max(math.ceil(rop + eoq - stock), 0) if status in ("critical", "reorder") else 0
        moq, pack = _num(pr.get("moq")), _num(pr.get("pack_size"))
        qty = round_order(raw, moq, pack)
        stockout = (start + pd.Timedelta(days=int(cover))).date().isoformat() if cover < 365 else None
        abc, xyz = cls.get(r.sku, (None, None))
        row = {
            "sku": r.sku,
            "name": pr.get("name") if isinstance(pr.get("name"), str) else None,
            "category": pr.get("category") if isinstance(pr.get("category"), str) else None,
            "status": status,
            "stock": round(stock, 1),
            "daily_demand": round(mu, 2),
            "lead_time_days": L,
            "safety_stock": round(ss, 1),
            "reorder_point": round(rop, 1),
            "eoq": round(eoq, 1),
            "days_cover": round(min(cover, 9999.0), 1),
            "stockout_date": stockout,
            "order_qty": int(qty),
            "order_cost": round(qty * cost, 0),
            "abc": abc,
            "xyz": xyz,
            "order_adjusted": bool(qty != raw),
            "dead_stock_action": None,
            "cash_freed": 0.0,
        }
        if status == "overstock":
            row["dead_stock_action"], row["cash_freed"] = dead_stock_action(stock, mu, cost, cover)
        out.append(row)
    out.sort(key=lambda x: (ORDER[x["status"]], x["days_cover"]))
    return out
