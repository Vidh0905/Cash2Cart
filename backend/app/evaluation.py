"""Forecast evaluation: rolling-origin CV, honest metrics, baselines, interval coverage, policy simulation.
Offline use (scripts/eval_real.py). Slow by design: refits models many times."""

from collections import Counter

import numpy as np

from . import forecast

NAN = float("nan")


# ---------- metrics ----------
def wape(a, f) -> float:
    d = float(np.sum(a))
    return float(np.abs(a - f).sum() / d) if d > 0 else NAN


def bias(a, f) -> float:
    d = float(np.sum(a))
    return float((f - a).sum() / d) if d > 0 else NAN  # >0 = over-forecast


def mase(a, f, train, m=7) -> float:
    if len(train) <= m:
        return NAN
    scale = float(np.abs(train[m:] - train[:-m]).mean())  # in-sample seasonal-naive error
    return float(np.abs(a - f).mean() / scale) if scale > 0 else NAN


# ---------- models: (train_values, h) -> point forecast ----------
def m_naive(tr, h):
    return np.full(h, tr[-1])


def m_snaive(tr, h):
    return np.tile(tr[-7:], h // 7 + 1)[:h]


def m_ma28(tr, h):
    return np.full(h, tr[-28:].mean())


def m_hw(tr, h):
    r = forecast.holt_winters(tr, h)
    return r[0] if r else m_ma28(tr, h)


def m_ets(tr, h):
    r = forecast.ets_auto(tr, h)
    return r[0] if r else m_ma28(tr, h)


def m_sba(tr, h):
    return forecast.croston_sba(tr, h)[0]


def m_auto(tr, h):
    return forecast.fit_forecast(tr, h)[0]


MODELS = {
    "naive": m_naive,
    "snaive": m_snaive,
    "ma28": m_ma28,
    "holt_winters": m_hw,
    "ets_auto": m_ets,
    "croston_sba": m_sba,
    "auto": m_auto,  # what the app actually uses
}


def origins(n: int, horizon: int, folds: int, min_train: int = 56) -> list[int]:
    """Train-end indexes for non-overlapping test windows, last window ends at n."""
    ends = [n - horizon * k for k in range(folds, 0, -1)]
    return [e for e in ends if e >= min_train]


def cross_validate(sales, horizon=14, folds=4, models=None) -> dict:
    names = list(models or MODELS)
    end = sales.date.max()
    tot = {m: {"abs": 0.0, "act": 0.0, "fc": 0.0, "mase": []} for m in names}
    per_sku = {}
    cover = {"hit": 0, "n": 0}
    cover_cls: dict[str, list[int]] = {}
    cls_count: Counter = Counter()
    for sku in sales.sku.unique():
        vals = forecast.daily_series(sales, sku, end).values
        ends = origins(len(vals), horizon, folds)
        if not ends:
            continue
        cls_count[forecast.classify_demand(vals)] += 1
        row = {m: [0.0, 0.0] for m in names}
        for e in ends:
            tr, te = vals[:e], vals[e : e + horizon]
            for m in names:
                f = MODELS[m](tr, horizon)
                tot[m]["abs"] += float(np.abs(te - f).sum())
                tot[m]["act"] += float(te.sum())
                tot[m]["fc"] += float(f.sum())
                row[m][0] += float(np.abs(te - f).sum())
                row[m][1] += float(te.sum())
                v = mase(te, f, tr)
                if np.isfinite(v):
                    tot[m]["mase"].append(v)
            fc, sigma, _ = forecast.fit_forecast(tr, horizon)
            hit = np.abs(te - fc) <= forecast.Z80 * sigma
            cover["hit"] += int(hit.sum())
            cover["n"] += len(te)
            c = cover_cls.setdefault(forecast.classify_demand(tr), [0, 0])
            c[0] += int(hit.sum())
            c[1] += len(te)
        per_sku[sku] = row

    def agg(m):
        t = tot[m]
        w = t["abs"] / t["act"] if t["act"] > 0 else NAN
        b = (t["fc"] - t["act"]) / t["act"] if t["act"] > 0 else NAN
        return {"wape": w, "bias": b, "mase": float(np.mean(t["mase"])) if t["mase"] else NAN}

    res = {m: agg(m) for m in names}
    out = {
        "horizon": horizon,
        "folds": folds,
        "n_skus": len(per_sku),
        "demand_classes": dict(cls_count),
        "models": res,
        "coverage80": {
            "overall": cover["hit"] / cover["n"] if cover["n"] else NAN,
            "by_class": {k: v[0] / v[1] for k, v in cover_cls.items() if v[1]},
        },
    }
    if "auto" in names and "snaive" in names:
        wins, best = [], Counter()
        for row in per_sku.values():
            sk = {m: (a / d if d > 0 else NAN) for m, (a, d) in row.items()}
            if np.isfinite(sk["auto"]) and np.isfinite(sk["snaive"]):
                wins.append(sk["auto"] < sk["snaive"])
            ok = {m: v for m, v in sk.items() if np.isfinite(v) and m != "auto"}
            if ok:
                best[min(ok, key=ok.get)] += 1
        out["win_rate_vs_snaive"] = float(np.mean(wins)) if wins else NAN
        out["best_model_counts"] = dict(best)
        ws = res["snaive"]["wape"]
        out["skill_vs_snaive"] = 1 - res["auto"]["wape"] / ws if np.isfinite(ws) and ws > 0 else NAN
    return out


# ---------- inventory policy replay ----------
def _ma_forecaster(hist, h):
    tail = hist[-28:]
    return np.full(h, tail.mean()), float(tail.std())


def _model_forecaster(hist, h):
    fc, sigma, _ = forecast.fit_forecast(hist, h)
    return fc, forecast.safety_sigma(sigma)


def simulate_policy(vals, forecaster, z=1.645, lead=7, review=7, sim_days=56):
    """Order-up-to policy replayed on real history. Returns (served, demand, avg_on_hand) or None."""
    n = len(vals)
    t0 = n - sim_days
    if t0 < 56:
        return None
    on_hand, pipe = 0.0, []
    served = demand = inv_sum = 0.0
    cover = lead + review
    for t in range(t0, n):
        on_hand += sum(q for d, q in pipe if d == t)
        pipe = [(d, q) for d, q in pipe if d > t]
        if (t - t0) % review == 0:
            fc, sig = forecaster(vals[:t], cover)
            target = float(fc.mean()) * cover + z * sig * np.sqrt(cover)
            if t == t0:
                on_hand = target  # start fully stocked
            else:
                q = target - (on_hand + sum(q for _, q in pipe))
                if q > 0:
                    pipe.append((t + lead, q))
        d = float(vals[t])
        s = min(d, on_hand)
        served += s
        demand += d
        on_hand -= s
        inv_sum += on_hand
    return served, demand, inv_sum / sim_days


def policy_eval(sales, z=1.645, lead=7, review=7, sim_days=56) -> dict:
    """Does the safety-stock logic deliver the service it promises? Model vs moving-average baseline."""
    end = sales.date.max()
    acc = {"model": [0.0, 0.0, 0.0], "baseline": [0.0, 0.0, 0.0]}
    n = 0
    for sku in sales.sku.unique():
        vals = forecast.daily_series(sales, sku, end).values
        a = simulate_policy(vals, _model_forecaster, z, lead, review, sim_days)
        b = simulate_policy(vals, _ma_forecaster, z, lead, review, sim_days)
        if a is None or b is None or a[1] <= 0:
            continue
        n += 1
        for k, r in (("model", a), ("baseline", b)):
            acc[k][0] += r[0]
            acc[k][1] += r[1]
            acc[k][2] += r[2]
    out = {"n_skus": n, "sim_days": sim_days, "lead_days": lead, "review_days": review}
    for k, (sv, dm, inv) in acc.items():
        out[k] = {"fill_rate": sv / dm if dm > 0 else NAN, "avg_units_on_hand": inv}
    return out
