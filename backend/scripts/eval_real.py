"""Rolling-origin evaluation on a real sales file (CSV/XLSX) or the synthetic demo data.

python scripts/eval_real.py data/online_retail_II.xlsx
python scripts/eval_real.py data/train.csv --horizon 14 --folds 4 --policy --md ../docs/EVAL.md
python scripts/eval_real.py --synthetic
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import evaluation, ingest, sample  # noqa: E402


def pct(x):
    return "n/a" if x != x else f"{x * 100:.1f}%"


def num(x):
    return "n/a" if x != x else f"{x:.3f}"


def to_markdown(name, cv, pol):
    lines = [
        f"## {name}",
        "",
        f"{cv['n_skus']} SKUs, rolling-origin CV, {cv['folds']} folds x {cv['horizon']}-day horizon. "
        f"Demand mix: {cv['demand_classes']}.",
        "",
        "| Model | WAPE (lower better) | MASE (<1 beats seasonal-naive) | Bias |",
        "|---|---|---|---|",
    ]
    for m, v in sorted(cv["models"].items(), key=lambda kv: (kv[1]["wape"] != kv[1]["wape"], kv[1]["wape"])):
        lines.append(f"| {m} | {pct(v['wape'])} | {num(v['mase'])} | {pct(v['bias'])} |")
    if "skill_vs_snaive" in cv:
        lines += [
            "",
            f"App model (`auto`) vs seasonal-naive: {pct(cv['skill_vs_snaive'])} lower error; "
            f"wins on {pct(cv['win_rate_vs_snaive'])} of SKUs. Best model per SKU: {cv['best_model_counts']}.",
        ]
    cov = cv["coverage80"]
    lines += [
        "",
        f"80% interval coverage (target 80%): overall {pct(cov['overall'])}; by class "
        + ", ".join(f"{k} {pct(v)}" for k, v in cov["by_class"].items()),
    ]
    if pol:
        lines += [
            "",
            f"Policy replay ({pol['n_skus']} SKUs, last {pol['sim_days']} days, lead {pol['lead_days']}d, review {pol['review_days']}d, 95% service target):",
            "",
            "| Policy | Fill rate | Avg units on hand |",
            "|---|---|---|",
            f"| Cash2Cart (forecast + safety stock) | {pct(pol['model']['fill_rate'])} | {pol['model']['avg_units_on_hand']:.0f} |",
            f"| Baseline (28-day mean) | {pct(pol['baseline']['fill_rate'])} | {pol['baseline']['avg_units_on_hand']:.0f} |",
        ]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--horizon", type=int, default=14)
    ap.add_argument("--folds", type=int, default=4)
    ap.add_argument("--policy", action="store_true", help="also replay the reorder policy (slower)")
    ap.add_argument("--json", help="write raw results here")
    ap.add_argument("--md", help="write markdown table here")
    a = ap.parse_args()
    if not a.path and not a.synthetic:
        ap.error("give a file path or --synthetic")

    if a.synthetic:
        df, name = ingest.clean("sales", sample.generate()[0]), "synthetic demo data"
    else:
        raw = ingest.read_any(Path(a.path).read_bytes(), a.path)
        df, name = ingest.clean("sales", raw), Path(a.path).name
    rep = df.attrs["report"]
    print(
        f"{name}: {rep['rows_out']} rows, {rep['skus']} SKUs kept (cap {rep['sku_cap']}), {rep['skus_dropped']} dropped"
    )

    t0 = time.time()
    cv = evaluation.cross_validate(df, a.horizon, a.folds)
    pol = evaluation.policy_eval(df) if a.policy else None
    print(f"done in {time.time() - t0:.0f}s\n")
    md = to_markdown(name, cv, pol)
    print(md)
    if a.json:
        Path(a.json).write_text(json.dumps({"cv": cv, "policy": pol}, indent=2, default=float))
    if a.md:
        Path(a.md).parent.mkdir(parents=True, exist_ok=True)
        Path(a.md).write_text(md)


if __name__ == "__main__":
    main()
