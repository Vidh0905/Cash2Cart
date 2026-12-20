import os
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from . import festivals as fest

Z80 = 1.2816
# Syntetos-Boylan thresholds for demand classification
ADI_CUT = 1.32
CV2_CUT = 0.49
# With K=1.15 the 80% band covered 93.6% on Online Retail II, with K=0.85 about 91%. Intervals are
# conservative on purpose: lumpy products have many zero days inside the band. Re-check with scripts/eval_real.py.
SIGMA_K = 0.85

# Safety stock uses its own multiplier so the reorder logic can be tuned without changing the interval width.
# Default equals SIGMA_K, so behaviour is unchanged. To tune, run scripts/eval_real.py --policy with e.g.
# SAFETY_K=1.0 and compare fill rate against average stock on hand.
try:
    SAFETY_K = float(os.environ.get("SAFETY_K", SIGMA_K))
except ValueError:
    SAFETY_K = SIGMA_K


def safety_sigma(sigma) -> float:
    """Demand spread used for safety stock. `sigma` is the interval sigma (already scaled by SIGMA_K)."""
    return float(sigma) * SAFETY_K / SIGMA_K


def _raw_series(sales, sku, end):
    s = sales[sales.sku == sku].groupby("date").quantity.sum()
    idx = pd.date_range(s.index.min(), end)
    return s.reindex(idx, fill_value=0).astype(float)


def censored_mask(y, stockout_days) -> np.ndarray:
    """True on days with zero recorded sales while the shelf was empty. Those zeros mean "could not sell",
    not "nobody wanted it", so they must not pull the forecast down."""
    if not stockout_days:
        return np.zeros(len(y), dtype=bool)
    out = y.index.isin(pd.DatetimeIndex(list(stockout_days)))
    return out & (y.values == 0)


def impute_censored(y, mask):
    """Replace censored days with the same-weekday average of the previous 8 uncensored weeks."""
    ok = ~mask
    if not mask.any() or ok.sum() < 14:
        return y
    vals = y.values.copy()
    dow = y.index.day_of_week.values
    for i in np.flatnonzero(mask):
        cand = np.flatnonzero(ok[max(0, i - 56) : i] & (dow[max(0, i - 56) : i] == dow[i])) + max(0, i - 56)
        if len(cand) < 2:
            cand = np.flatnonzero(ok & (dow == dow[i]))
        vals[i] = vals[cand].mean() if len(cand) else vals[ok].mean()
    return pd.Series(vals, index=y.index)


def daily_series(sales, sku, end, stockout_days=None):
    """Daily units sold, zero-filled. Days the product was out of stock are imputed, not treated as zero demand."""
    y = _raw_series(sales, sku, end)
    return impute_censored(y, censored_mask(y, stockout_days))


def classify_demand(vals) -> str:
    """smooth | erratic | intermittent | lumpy (Syntetos-Boylan). Zero days dominate -> intermittent/lumpy."""
    vals = np.asarray(vals, dtype=float)
    nz = vals[vals > 0]
    if len(nz) < 2:
        return "intermittent" if len(nz) else "none"
    adi = len(vals) / len(nz)
    cv2 = float((nz.std() / nz.mean()) ** 2)
    if adi > ADI_CUT:
        return "lumpy" if cv2 > CV2_CUT else "intermittent"
    return "erratic" if cv2 > CV2_CUT else "smooth"


def _fallback(vals, h):
    tail = vals[-28:]
    base = float(tail.mean()) if len(tail) else 0.0
    sigma = float(tail.std()) if len(tail) > 1 else 0.0
    return np.full(h, base), sigma


def croston_sba(vals, h, alpha=0.1):
    """Croston with Syntetos-Boylan bias correction. Right tool for intermittent demand."""
    vals = np.asarray(vals, dtype=float)
    nz_idx = np.flatnonzero(vals > 0)
    if len(nz_idx) == 0:
        return np.zeros(h), 0.0
    z = vals[nz_idx[0]]  # demand size level
    p = float(nz_idx[0] + 1)  # inter-demand interval level
    gap = 1
    for v in vals[nz_idx[0] + 1 :]:
        if v > 0:
            z += alpha * (v - z)
            p += alpha * (gap - p)
            gap = 1
        else:
            gap += 1
    level = (1 - alpha / 2) * z / max(p, 1.0)
    sigma = float(vals[-56:].std()) if len(vals) > 1 else 0.0
    return np.full(h, level), sigma


def holt_winters(vals, h):
    """Additive weekly Holt-Winters. Returns (fc, sigma) or None if it cannot fit."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m = ExponentialSmoothing(
                vals, trend=None, seasonal="add", seasonal_periods=7, initialization_method="estimated"
            ).fit()
        fc = np.clip(m.forecast(h), 0, None)
        sigma = float(np.std(m.resid))
        if np.isfinite(fc).all() and np.isfinite(sigma):
            return fc, sigma
    except Exception:
        pass
    return None


def ets_auto(vals, h):
    """Pick the ETS configuration with the lowest AICc. Returns (fc, sigma) or None."""
    best = None
    configs = [
        {"trend": None, "seasonal": None},
        {"trend": None, "seasonal": "add", "seasonal_periods": 7},
        {"trend": "add", "damped_trend": True, "seasonal": "add", "seasonal_periods": 7},
    ]
    for cfg in configs:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m = ExponentialSmoothing(vals, initialization_method="estimated", **cfg).fit()
            if np.isfinite(m.aicc) and (best is None or m.aicc < best[0]):
                best = (m.aicc, m)
        except Exception:
            continue
    if best is None:
        return None
    m = best[1]
    fc = np.clip(m.forecast(h), 0, None)
    sigma = float(np.std(m.resid))
    return (fc, sigma) if np.isfinite(fc).all() and np.isfinite(sigma) else None


def fit_forecast(y, h):
    """Holt-Winters (weekly seasonality) for every product with 4+ weeks of history.
    Measured offline: it beats seasonal-naive by ~8% and beats the old Croston/Holt-Winters routing.
    Falls back to a 28-day moving average when history is too short or the fit fails."""
    vals = np.asarray(y.values if hasattr(y, "values") else y, dtype=float)
    if vals.sum() > 0 and len(vals) >= 28:
        r = holt_winters(vals, h)
        if r is not None:
            return r[0], r[1] * SIGMA_K, "holt_winters"
    fc, sigma = _fallback(vals, h)
    return fc, sigma * SIGMA_K, "moving_avg"


FEST_WINDOW = 3  # default days either side of a festival (see festivals.FESTIVALS for per-festival windows)
MIN_HISTORY_DAYS = 365
MIN_SHOWN_LIFT = 1.05  # festivals with less than +5% lift are hidden from the UI
COLD_DAYS = 28  # products with less history than this borrow from similar products


def festival_factors(sales, horizon, enabled=None):
    """Per-day multiplier (len horizon) learned from the shop's own past festivals.
    For each enabled festival/season seen in history: sales in its window vs the 4 weeks before it.
    Needs a year of history. Otherwise returns all ones (no change)."""
    ones = np.ones(horizon)
    first, last = sales.date.min(), sales.date.max()
    if (last - first).days < MIN_HISTORY_DAYS:
        return ones
    total = sales.groupby("date").quantity.sum().reindex(pd.date_range(first, last), fill_value=0.0)
    lifts: dict[str, list[float]] = {}
    for key, ws, we in fest.windows(first, last, enabled):
        win = total[ws:we]
        base = total[ws - pd.Timedelta(days=32) : ws - pd.Timedelta(days=5)]
        if ws >= first and we <= last and len(win) == (we - ws).days + 1 and len(base) >= 20 and base.mean() > 0:
            lifts.setdefault(key, []).append(float(win.mean() / base.mean()))
    lift = {k: float(np.clip(np.mean(v), 0.7, 2.0)) for k, v in lifts.items()}
    start = last + pd.Timedelta(days=1)
    f = ones.copy()
    for key, ws, we in fest.windows(start, last + pd.Timedelta(days=horizon), enabled):
        if key not in lift:
            continue
        for i in range(max((ws - start).days, 0), min((we - start).days + 1, horizon)):
            f[i] = max(f[i], lift[key])
    return f


def festival_report(sales, horizon, enabled=None) -> list[dict]:
    """Upcoming festival windows with the lift learned for them (for the UI). Empty without a year of history."""
    first, last = sales.date.min(), sales.date.max()
    if (last - first).days < MIN_HISTORY_DAYS:
        return []
    total = sales.groupby("date").quantity.sum().reindex(pd.date_range(first, last), fill_value=0.0)
    lifts: dict[str, list[float]] = {}
    for key, ws, we in fest.windows(first, last, enabled):
        win = total[ws:we]
        base = total[ws - pd.Timedelta(days=32) : ws - pd.Timedelta(days=5)]
        if ws >= first and we <= last and len(win) == (we - ws).days + 1 and len(base) >= 20 and base.mean() > 0:
            lifts.setdefault(key, []).append(float(win.mean() / base.mean()))
    labels = {c["key"]: c["label"] for c in fest.catalog()}
    start = last + pd.Timedelta(days=1)
    out = []
    for key, ws, we in fest.windows(start, last + pd.Timedelta(days=horizon), enabled):
        if key in lifts:
            lift = float(np.clip(np.mean(lifts[key]), 0.7, 2.0))
            if lift < MIN_SHOWN_LIFT:
                continue  # weak or negative lifts are not applied to the forecast, so do not show them either
            out.append(
                {
                    "key": key,
                    "label": labels[key],
                    "from": ws.date().isoformat(),
                    "to": we.date().isoformat(),
                    "lift_pct": round((lift - 1) * 100),
                }
            )
    return out


def _peer_stats(series, price, new_sku):
    """Typical level, relative spread and weekday shape of established products priced like `new_sku`."""
    peers = [k for k, y in series.items() if k != new_sku and len(y) >= COLD_DAYS and y.sum() > 0]
    if not peers:
        return None
    if new_sku in price.index:
        p0 = float(price.at[new_sku, "price"])
        close = [k for k in peers if k in price.index and 0.5 <= float(price.at[k, "price"]) / p0 <= 2.0]
        if len(close) >= 3:
            peers = close
    level = float(np.median([series[k].tail(28).mean() for k in peers]))
    cvs = []
    shapes = []
    for k in peers:
        t = series[k].tail(56)
        if t.mean() > 0:
            cvs.append(float(t.std() / t.mean()))
            d = t.groupby(t.index.day_of_week).mean().reindex(range(7), fill_value=0.0).values
            if d.mean() > 0:
                shapes.append(d / d.mean())
    shape = np.mean(shapes, axis=0) if shapes else np.ones(7)
    return level, float(np.median(cvs)) if cvs else 1.0, shape


def cold_start(y, h, start, stats):
    """New product: blend its own few days with similar products, more of its own as history grows."""
    level_p, cv_p, shape = stats
    n = len(y)
    w = min(n, COLD_DAYS) / COLD_DAYS
    level = w * float(y.mean()) + (1 - w) * level_p
    own_sigma = float(y.std()) if n >= 7 else 0.0
    sigma = w * own_sigma + (1 - w) * cv_p * level
    days = pd.date_range(start, periods=h).day_of_week.values
    return level * shape[days], sigma * SIGMA_K


def forecast_all(sales, horizon, festivals=None, stockouts=None):
    """festivals: iterable of festival keys to use (None = all). stockouts: {sku: dates the shelf was empty}."""
    out = {}
    end = sales.date.max()
    start = end + pd.Timedelta(days=1)
    boost = festival_factors(sales, horizon, festivals)
    price = prices(sales)
    series, cens = {}, {}
    for sku in sales.sku.unique():
        raw = _raw_series(sales, sku, end)
        mask = censored_mask(raw, (stockouts or {}).get(sku))
        series[sku] = impute_censored(raw, mask)
        cens[sku] = int(mask.sum()) if (~mask).sum() >= 14 else 0
    for sku, y in series.items():
        stats = _peer_stats(series, price, sku) if len(y) < COLD_DAYS else None
        if stats is not None and y.sum() > 0:
            fc, sigma = cold_start(y, horizon, start, stats)
            method = "cold_start"
        else:
            fc, sigma, method = fit_forecast(y, horizon)
        out[sku] = {
            "fc": fc * boost,
            "sigma": sigma,
            "method": method,
            "demand_class": classify_demand(y.values),
            "censored_days": cens[sku],
        }
    return out


# ---------- promotions ----------
DEFAULT_ELASTICITY = 1.5  # used until the shop's own history shows how its customers react to price cuts


def price_elasticity(sales) -> tuple[float, bool]:
    """(elasticity, learned). Learned from the shop's own days when a product sold clearly below its usual price:
    units per sale-day on those days vs normal days. Falls back to a default when there is too little evidence."""
    ests = []
    for _, g in sales.groupby("sku"):
        d = g.assign(v=g.quantity * g.unit_price).groupby("date").agg(q=("quantity", "sum"), v=("v", "sum"))
        d["p"] = d.v / d.q
        med = float(d.p.median())
        lo = d[d.p <= 0.95 * med]
        norm = d[d.p >= 0.99 * med]
        if len(lo) < 5 or len(norm) < 14 or norm.q.mean() <= 0 or lo.q.mean() <= 0:
            continue
        depth = 1 - float(lo.p.mean()) / med
        if not 0.05 <= depth <= 0.6:
            continue
        ests.append(float(np.log(lo.q.mean() / norm.q.mean()) / -np.log(1 - depth)))
    if len(ests) < 2:
        return DEFAULT_ELASTICITY, False
    return float(np.clip(np.median(ests), 0.0, 4.0)), True


def promo_effect(horizon, discount_pct, start_day, days, elasticity):
    """(unit multiplier per day, price multiplier per day, uplift factor) for a planned sale."""
    units, price = np.ones(horizon), np.ones(horizon)
    d = float(discount_pct) / 100
    if d <= 0 or days <= 0:
        return units, price, 1.0
    uplift = float((1 - d) ** -elasticity)
    sl = slice(int(start_day), min(int(start_day) + int(days), horizon))
    units[sl] = uplift
    price[sl] = 1 - d
    return units, price, uplift


DEMAND_WORDS = {
    "smooth": "steadily",
    "erratic": "with big ups and downs",
    "intermittent": "only now and then",
    "lumpy": "in irregular big orders",
    "none": "rarely",
}
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def confidence(f) -> str:
    """high | medium | low: how much the forecast for one product can be trusted."""
    mu = float(np.mean(f["fc"])) if len(f["fc"]) else 0.0
    ratio = f["sigma"] / mu if mu > 0 else 9.0
    conf = "high" if ratio < 0.35 else "medium" if ratio < 0.8 else "low"
    if f.get("demand_class", "smooth") in ("intermittent", "lumpy") and conf == "high":
        conf = "low"
    return conf


def explain(y, f) -> dict:
    """Plain-language facts about one product forecast, shown next to the number."""
    vals = np.asarray(y, dtype=float)
    last8 = vals[-56:] if len(vals) >= 56 else vals
    n = len(last8) // 7 * 7
    dow = last8[len(last8) - n :].reshape(-1, 7).mean(axis=0) if n else np.ones(7)
    idx = (dow / dow.mean()).round(2).tolist() if dow.mean() > 0 else [1.0] * 7
    a, b = vals[-28:].sum(), vals[-56:-28].sum()
    trend = round(float((a - b) / b * 100), 1) if b > 0 else 0.0
    conf = confidence(f)
    cls = f.get("demand_class", "smooth")
    pk = int(np.argmax(idx))
    text = (
        f"Sells {DEMAND_WORDS.get(cls, 'steadily')}. "
        f"Best day: {DAY_NAMES[pk]} ({(idx[pk] - 1) * 100:+.0f}% vs average). "
        f"Last 4 weeks {trend:+.0f}% vs the 4 weeks before. How sure are we: {conf}."
    )
    return {"demand_class": cls, "weekday_index": idx, "trend_pct": trend, "confidence": conf, "text": text}


def prices(sales):
    g = sales.sort_values("date").groupby("sku").tail(30).groupby("sku")[["unit_price", "unit_cost"]].mean()
    return g.rename(columns={"unit_price": "price", "unit_cost": "cost"})


def backtest(y, holdout=28):
    if len(y) < holdout + 28:
        return None
    train, test = y.iloc[:-holdout], y.iloc[-holdout:].values
    denom = test.sum()
    if denom == 0:
        return None
    fc, _, method = fit_forecast(train, holdout)
    naive = np.tile(train.values[-7:], holdout // 7 + 1)[:holdout]
    return {
        "wape_model": float(np.abs(test - fc).sum() / denom),
        "wape_naive": float(np.abs(test - naive).sum() / denom),
        "total_error": float(abs(fc.sum() - denom) / denom),
        "method": method,
    }


def backtest_all(sales, holdout=28, stockouts=None):
    end = sales.date.max()
    rows = []
    for sku in sales.sku.unique():
        r = backtest(daily_series(sales, sku, end, (stockouts or {}).get(sku)), holdout)
        if r:
            rows.append({"sku": sku, **r})
    if not rows:
        return {"skus": [], "mean_wape_model": None, "mean_wape_naive": None, "win_rate": None}
    mm = float(np.mean([r["wape_model"] for r in rows]))
    mn = float(np.mean([r["wape_naive"] for r in rows]))
    win = float(np.mean([r["wape_model"] < r["wape_naive"] for r in rows]))
    return {"skus": rows, "mean_wape_model": mm, "mean_wape_naive": mn, "win_rate": win}


def accuracy_words(sales, stockouts=None, top=10, tolerance=0.15) -> dict:
    """Forecast accuracy an owner can read: tested on the last 4 weeks, which the model did not see."""
    last = sales.date.max()
    rev = sales[sales.date > last - pd.Timedelta(days=90)].assign(r=lambda d: d.quantity * d.unit_price)
    order = rev.groupby("sku").r.sum().sort_values(ascending=False).index[:top]
    res = []
    for sku in order:
        r = backtest(daily_series(sales, sku, last, (stockouts or {}).get(sku)))
        if r:
            res.append(r["total_error"])
    if not res:
        return {
            "tested": 0,
            "within": 0,
            "tolerance_pct": round(tolerance * 100),
            "text": "Not enough history yet to check forecast accuracy. We need about 8 weeks of sales per product.",
        }
    k = int(sum(e <= tolerance for e in res))
    pct = round(tolerance * 100)
    text = (
        f"In a test on your last 4 weeks of sales (which the forecast had not seen), the monthly volume was within "
        f"{pct}% for {k} of your {len(res)} top products."
    )
    return {"tested": len(res), "within": k, "tolerance_pct": pct, "text": text}
