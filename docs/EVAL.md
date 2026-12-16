# Forecast evaluation

Offline evaluation of the forecasting engine on a public dataset, using rolling-origin cross-validation:
4 folds x 14-day horizon (the last 56 days of the data), compared against a seasonal-naive baseline
(`snaive`: "same weekday last week"). Run in December 2026.

- **Dataset:** [Online Retail II (UCI)](https://archive.ics.uci.edu/dataset/502/online+retail+ii), UK wholesale
  transactions. Not Indian retail data, so results do not prove accuracy for Indian shops.
- **SKUs:** the top N products by total volume (N = 150 and 300). All products in both runs were classified
  as `erratic` or `lumpy` (none smooth), so this is a hard, noisy test.
- **Metrics:** WAPE and MASE (lower is better; compare models with the `snaive` row, not with 1),
  Bias (positive = over-forecast) and 80% prediction-interval coverage.

## Summary

| Run | Seasonal-naive<br>WAPE / MASE | Holt-Winters<br>WAPE / MASE | ETS<br>WAPE / MASE | App model (`auto`)<br>WAPE / MASE | `auto` bias | 80% range coverage | Fill rate: Cash2Cart vs baseline (avg stock vs baseline) |
|---|---|---|---|---|---|---|---|
| 150 SKUs, before routing change | 104.8% / 1.001 | 95.6% / 0.916 | 94.9% / 0.907 | 107.3% / 1.056 | +4.0% | 88.9% | 91.5% vs 88.0% (+9.4%) |
| 150 SKUs, after routing change | 104.8% / 1.001 | 95.6% / 0.916 | 94.9% / 0.907 | 104.7% / 1.020 | +6.2% | 88.7% | 91.1% vs 88.0% (+12.1%) |
| 300 SKUs, after routing change | 106.8% / 1.126 | 98.4% / 1.027 | 97.7% / 1.020 | 110.7% / 1.140 | +9.8% | 86.5% | 90.5% vs 87.4% (+6.5%) |

The "routing change" is the per-product model selection in `fit_forecast`: for lumpy or intermittent products
it compares Croston-SBA and Holt-Winters on the last 14 days of that product's own history. There is no
"before" run at 300 SKUs.

## What the results show

- **Holt-Winters and ETS consistently beat the seasonal-naive baseline**, by about 8-9% in both WAPE and MASE,
  at both 150 and 300 SKUs, with almost no bias.
- **The app's automatic model (`auto`) does not yet beat the baseline.** It is roughly level at 150 SKUs
  and slightly behind at 300 SKUs. It beats seasonal-naive on about 74% of individual products, but is worse
  on the rest by more than it gains. It is also biased towards over-forecasting.
- **The routing change helped a little at 150 SKUs** (WAPE 107.3% to 104.7%, products beating the baseline
  66.7% to 74.3%) but increased bias, and did not improve the reorder simulation.
- Most products are routed to Croston-SBA, which was the weakest model here (MASE 1.068 at 150 SKUs and
  1.193 at 300 SKUs). Improving how lumpy products are routed is the next step.
- **More SKUs means a harder test.** Going from 150 to 300 SKUs adds slower-selling, lumpier products,
  so every model's error rises. That is a change in the data mix, not in the models.
- **Prediction intervals are conservative:** 80% intervals contained the actual demand 86-89% of the time.
  This is safe for stock planning, but it means more safety stock than necessary.
- **Reorder simulation** (last 56 days, 7-day lead time, weekly review, 95% service-level target): the
  forecast-based policy reached a 3-point higher fill rate than a 28-day-average baseline, but also held
  6-12% more stock, and it did not reach the 95% target. The comparison is not at equal inventory.

## Full results

<details>
<summary>150 SKUs, after routing change</summary>

150 SKUs. Demand mix: erratic 25, lumpy 125.

| Model | WAPE | MASE | Bias |
|---|---|---|---|
| ets_auto | 94.9% | 0.907 | -0.9% |
| holt_winters | 95.6% | 0.916 | -0.1% |
| ma28 | 96.1% | 0.942 | -8.8% |
| auto | 104.7% | 1.020 | 6.2% |
| snaive | 104.8% | 1.001 | -10.6% |
| croston_sba | 108.9% | 1.068 | 3.8% |
| naive | 124.7% | 1.188 | 10.8% |

`auto` beats seasonal-naive on 74.3% of SKUs. Best model per SKU: holt_winters 66, naive 30, snaive 17,
ma28 14, ets_auto 9, croston_sba 8. 80% interval coverage: 88.7% overall (erratic 94.2%, lumpy 87.8%).

Reorder simulation (144 SKUs): Cash2Cart 91.1% fill rate with 112,343 average units on hand;
baseline 88.0% with 100,253.
</details>

<details>
<summary>300 SKUs, after routing change</summary>

300 SKUs. Demand mix: erratic 40, lumpy 260.

| Model | WAPE | MASE | Bias |
|---|---|---|---|
| ets_auto | 97.7% | 1.020 | -0.7% |
| holt_winters | 98.4% | 1.027 | 0.2% |
| ma28 | 98.7% | 1.047 | -7.6% |
| snaive | 106.8% | 1.126 | -10.5% |
| auto | 110.7% | 1.140 | 9.8% |
| croston_sba | 115.3% | 1.193 | 8.2% |
| naive | 119.7% | 1.188 | 0.6% |

`auto` beats seasonal-naive on 73.9% of SKUs. Best model per SKU: holt_winters 112, naive 67, snaive 37,
ets_auto 28, ma28 25, croston_sba 14. 80% interval coverage: 86.5% overall (erratic 93.7%, lumpy 85.5%).

Reorder simulation (283 SKUs): Cash2Cart 90.5% fill rate with 170,417 average units on hand;
baseline 87.4% with 160,051.
</details>

<details>
<summary>150 SKUs, before routing change</summary>

| Model | WAPE | MASE | Bias |
|---|---|---|---|
| ets_auto | 94.9% | 0.907 | -0.9% |
| holt_winters | 95.6% | 0.916 | -0.1% |
| ma28 | 96.1% | 0.942 | -8.8% |
| snaive | 104.8% | 1.001 | -10.6% |
| auto | 107.3% | 1.056 | 4.0% |
| croston_sba | 108.9% | 1.068 | 3.8% |
| naive | 124.7% | 1.188 | 10.8% |

`auto` beats seasonal-naive on 66.7% of SKUs. 80% interval coverage: 88.9% overall.

Reorder simulation (144 SKUs): Cash2Cart 91.5% fill rate with 109,715 average units on hand;
baseline 88.0% with 100,253.
</details>

## Caveats

- The data is UK wholesale, not Indian retail. All products are erratic or lumpy.
- The top N products are chosen by total volume over the whole period.
- The test window is the final 56 days of the data, a single period, so results may not carry over to
  other times of the year.
- This evaluation measures the base forecasting model only. Festival adjustments, stock-out handling and
  promotion effects are not measured here.
- The reorder simulation compares against a simple 28-day-average policy at different stock levels, and
  is not a full cost comparison.

## Reproduce

Download `online_retail_II.xlsx` from the UCI link above into `backend/data/` (not committed), then:

```bash
cd backend
MAX_SKUS=150 python scripts/eval_real.py data/online_retail_II.xlsx --horizon 14 --folds 4 --policy
MAX_SKUS=300 python scripts/eval_real.py data/online_retail_II.xlsx --horizon 14 --folds 4 --policy
```

(On Windows PowerShell, set the cap first with `$env:MAX_SKUS = "150"`.)