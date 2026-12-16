"""Plain-language business insights. No model scores: only things an owner can act on."""

import numpy as np
import pandas as pd

from . import forecast


def _r(x, n=0):
    return round(float(x), n)


def build(sales, fc, prices, plan, expenses, names=None) -> dict:
    # Product names: from the products file, topped up with names already on the stock plan.
    names = {**{p["sku"]: p["name"] for p in plan if p.get("name")}, **(names or {})}

    def nm(sku):
        return names.get(sku)

    def label(sku):
        return f"{names[sku]} ({sku})" if sku in names else sku

    last = sales.date.max()
    first = sales.date.min()
    history_days = int((last - first).days) + 1
    s = sales.assign(rev=sales.quantity * sales.unit_price, gp=sales.quantity * (sales.unit_price - sales.unit_cost))

    # best sellers + margin (last 90 days)
    r90 = s[s.date > last - pd.Timedelta(days=90)]
    by = r90.groupby("sku").agg(rev=("rev", "sum"), gp=("gp", "sum"), units=("quantity", "sum"))
    total_rev = float(by.rev.sum()) or 1.0
    top = by.sort_values("rev", ascending=False).head(5)
    best_sellers = [
        {
            "sku": k,
            "name": nm(k),
            "revenue": _r(v.rev),
            "share_pct": _r(v.rev / total_rev * 100, 1),
            "margin_pct": _r(v.gp / v.rev * 100, 1) if v.rev > 0 else 0.0,
        }
        for k, v in top.iterrows()
    ]
    low = by[by.rev >= total_rev * 0.01]
    low = low.assign(m=low.gp / low.rev * 100).sort_values("m").head(5)
    low_margin = [
        {"sku": k, "name": nm(k), "margin_pct": _r(v.m, 1), "revenue": _r(v.rev)} for k, v in low.iterrows() if v.m < 20
    ]

    # growing / falling (last 28 days vs the 28 before)
    a = s[s.date > last - pd.Timedelta(days=28)].groupby("sku").quantity.sum()
    b = (
        s[(s.date <= last - pd.Timedelta(days=28)) & (s.date > last - pd.Timedelta(days=56))]
        .groupby("sku")
        .quantity.sum()
    )
    chg = pd.DataFrame({"now": a, "before": b}).fillna(0)
    chg = chg[chg.before >= 5]
    chg["pct"] = (chg.now - chg.before) / chg.before * 100
    growing = [
        {"sku": k, "name": nm(k), "change_pct": _r(v.pct)}
        for k, v in chg[chg.pct >= 10].sort_values("pct", ascending=False).head(5).iterrows()
    ]
    falling = [
        {"sku": k, "name": nm(k), "change_pct": _r(v.pct)}
        for k, v in chg[chg.pct <= -10].sort_values("pct").head(5).iterrows()
    ]

    # money stuck in slow stock
    stuck_rows = []
    for p in plan:
        if p["status"] == "overstock" and p["sku"] in prices.index:
            stuck_rows.append(
                {
                    "sku": p["sku"],
                    "name": nm(p["sku"]),
                    "stock": p["stock"],
                    "days_cover": p["days_cover"],
                    "money_stuck": _r(p["stock"] * float(prices.at[p["sku"], "cost"])),
                }
            )
    stuck_rows.sort(key=lambda x: -x["money_stuck"])
    slow_stock = {
        "total": _r(sum(x["money_stuck"] for x in stuck_rows)),
        "count": len(stuck_rows),
        "items": stuck_rows[:5],
    }

    # weekday pattern (last 8 weeks)
    w = s[s.date > last - pd.Timedelta(days=56)]
    day_rev = w.groupby("date").rev.sum().reindex(pd.date_range(last - pd.Timedelta(days=55), last), fill_value=0)
    per_dow = day_rev.groupby(day_rev.index.day_of_week).mean()
    avg = float(per_dow.mean()) or 1.0
    weekdays = [
        {
            "day": forecast.DAY_NAMES[i],
            "revenue": _r(per_dow.get(i, 0)),
            "vs_avg_pct": _r((per_dow.get(i, 0) / avg - 1) * 100),
        }
        for i in range(7)
    ]

    # monthly revenue / profit (last 6 months incl. current)
    m = s.assign(month=s.date.dt.strftime("%Y-%m")).groupby("month")[["rev", "gp"]].sum().tail(6)
    monthly = [{"month": k, "revenue": _r(v.rev), "profit": _r(v.gp)} for k, v in m.iterrows()]

    # expenses by category (last 90 days)
    exp_rows = []
    if expenses is not None and not expenses.empty:
        e = expenses[expenses.date > expenses.date.max() - pd.Timedelta(days=90)]
        cat = (
            e.assign(category=e.get("category", pd.Series("other", index=e.index)).fillna("other"))
            .groupby("category")
            .amount.sum()
        )
        tot = float(cat.sum()) or 1.0
        exp_rows = [
            {"category": str(k), "amount": _r(v), "share_pct": _r(v / tot * 100, 1)}
            for k, v in cat.sort_values(ascending=False).head(6).items()
        ]

    # products that are hard to predict
    hard = []
    for sku, f in fc.items():
        if forecast.confidence(f) == "low" and float(np.mean(f["fc"])) > 0:
            hard.append(
                {
                    "sku": sku,
                    "name": nm(sku),
                    "reason": forecast.DEMAND_WORDS.get(f.get("demand_class", "smooth"), "steadily"),
                    "weight": float(np.mean(f["fc"])),
                }
            )
    hard.sort(key=lambda x: -x["weight"])
    hard_to_predict = [{"sku": h["sku"], "name": h["name"], "reason": f"Sells {h['reason']}"} for h in hard[:5]]

    # one-line story
    story = []
    if best_sellers:
        b0 = best_sellers[0]
        story.append(f"{label(b0['sku'])} is your top seller: {b0['share_pct']:.0f}% of sales in the last 90 days.")
    if growing:
        story.append(
            f"{label(growing[0]['sku'])} is growing fast (+{growing[0]['change_pct']:.0f}% vs the month before). "
            "Keep it in stock."
        )
    if falling:
        story.append(f"{label(falling[0]['sku'])} is slowing down ({falling[0]['change_pct']:.0f}%). Avoid big orders.")
    if slow_stock["count"]:
        story.append(f"About {slow_stock['total']:,.0f} rupees is stuck in {slow_stock['count']} slow-moving products.")
    best_day = max(weekdays, key=lambda x: x["revenue"])
    story.append(f"{best_day['day']} is your best day ({best_day['vs_avg_pct']:+.0f}% vs an average day).")

    notes = []
    if history_days < 90:
        notes.append(
            f"You shared only {history_days} days of sales. Predictions get better with 6 to 12 months of history."
        )

    return {
        "history_days": history_days,
        "story": story,
        "notes": notes,
        "best_sellers": best_sellers,
        "low_margin": low_margin,
        "growing": growing,
        "falling": falling,
        "slow_stock": slow_stock,
        "weekdays": weekdays,
        "monthly": monthly,
        "expenses": exp_rows,
        "hard_to_predict": hard_to_predict,
    }
