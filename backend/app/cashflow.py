import numpy as np
import pandas as pd

Z80 = 1.2816


def _exp_daily(e):
    if e is None or e.empty:
        return 0.0
    span = min(90, (e.date.max() - e.date.min()).days + 1)
    cut = e.date.max() - pd.Timedelta(days=span)
    return float(e[e.date > cut].amount.sum() / span)


def project(
    sales,
    expenses,
    fc,
    prices,
    start,
    horizon,
    opening_cash,
    delay,
    orders=None,
    gst_rate=0.0,
    loan_emi=0.0,
    price_mult=None,
    gst_rates=None,
    gst_inclusive=False,
):
    """orders: [{sku, qty, arrive (days), pay (days)}]. PO is paid on `pay` day.
    Units from PO replace later buy-as-you-sell COGS after `arrive`, so no double count."""
    idx = pd.date_range(start, periods=horizon)
    by_sku = {o["sku"]: o for o in (orders or []) if o.get("qty", 0) > 0}
    rev = np.zeros(horizon)
    cogs_acc = np.zeros(horizon)  # accrual COGS, for profit
    cogs = np.zeros(horizon)  # cash COGS after PO offset
    po_out = np.zeros(horizon)
    var = np.zeros(horizon)
    gst_base = np.zeros(horizon)  # GST due on each day's margin, summed over products
    pm = np.ones(horizon) if price_mult is None else np.asarray(price_mult, dtype=float)
    for sku, f in fc.items():
        if sku not in prices.index:
            continue
        p = float(prices.at[sku, "price"])
        c = float(prices.at[sku, "cost"])
        q = f["fc"][:horizon]
        rev += q * p * pm
        cogs_acc += q * c
        r = float((gst_rates or {}).get(sku, gst_rate)) / 100
        gst_base += (q * p * pm - q * c) * (r / (1 + r) if gst_inclusive else r)
        used = q.astype(float).copy()
        o = by_sku.get(sku)
        if o:
            rem = float(o["qty"])
            for t in range(min(int(o["arrive"]), horizon), horizon):
                take = min(float(q[t]), rem)
                used[t] -= take
                rem -= take
                if rem <= 0:
                    break
            po_out[min(int(o["pay"]), horizon - 1)] += float(o["qty"]) * c
        cogs += used * c
        var += (f["sigma"] * p) ** 2  # (sale-day price cut ignored in the band)
    # Monthly (every 30 days) outflows: GST on profit margin (sales GST minus GST paid on purchases) and loan EMI.
    gst_out = np.zeros(horizon)
    emi_out = np.zeros(horizon)
    for end_day in range(29, horizon, 30):
        block = slice(end_day - 29, end_day + 1)
        gst_out[end_day] = max(float(gst_base[block].sum()), 0.0)
        emi_out[end_day] = loan_emi
    band = Z80 * np.sqrt(var)
    rev_lo = np.clip(rev - band, 0, None)
    rev_hi = rev + band
    exp_daily = _exp_daily(expenses)
    hist = float(sales.assign(r=sales.quantity * sales.unit_price).groupby("date").r.sum().tail(28).mean())

    def cash(revs):
        ratio = np.divide(revs, rev, out=np.ones_like(rev), where=rev > 0)
        cin = np.concatenate([np.full(delay, hist), revs])[:horizon]
        net = cin - cogs * ratio - po_out - exp_daily - gst_out - emi_out
        return net, opening_cash + np.cumsum(net)

    net, bal = cash(rev)
    _, bal_lo = cash(rev_lo)
    _, bal_hi = cash(rev_hi)

    summary = {}
    for n in (30, 60, 90):
        if n <= horizon:
            summary[str(n)] = {
                "revenue": round(float(rev[:n].sum()), 0),
                "profit": round(float((rev[:n] - cogs_acc[:n]).sum() - exp_daily * n), 0),
                "end_balance": round(float(bal[n - 1]), 0),
            }
    alerts = []
    neg = np.where(bal < 0)[0]
    runway = int(neg[0]) if len(neg) else None
    if runway is not None:
        alerts.append(f"cash hits zero in {runway} days ({idx[runway].date()})")
    else:
        neg_lo = np.where(bal_lo < 0)[0]
        if len(neg_lo):
            alerts.append(f"worst case: cash hits zero in {int(neg_lo[0])} days ({idx[int(neg_lo[0])].date()})")

    r0 = lambda a: np.round(a, 0).tolist()
    return {
        "dates": [d.date().isoformat() for d in idx],
        "revenue": r0(rev),
        "revenue_low": r0(rev_lo),
        "revenue_high": r0(rev_hi),
        "cogs": r0(cogs),
        "po_out": r0(po_out),
        "po_total": round(float(po_out.sum()), 0),
        "net": r0(net),
        "balance": r0(bal),
        "balance_low": r0(bal_lo),
        "balance_high": r0(bal_hi),
        "summary": summary,
        "runway_days": runway,
        "alerts": alerts,
        "expense_per_day": round(exp_daily, 0),
        "gst_total": round(float(gst_out.sum()), 0),
        "emi_total": round(float(emi_out.sum()), 0),
    }
