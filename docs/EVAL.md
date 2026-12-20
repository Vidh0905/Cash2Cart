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
| 150 SKUs, Holt-Winters only (current) | 104.8% / 1.001 | 95.6% / 0.916 | 94.9% / 0.907 | 95.6% / 0.916 | -0.1% | 91.1% | 89.1% vs 88.0% (+17.9%) |
| 300 SKUs, Holt-Winters only (current) | 106.8% / 1.126 | 98.4% / 1.027 | 97.7% / 1.020 | 98.4% / 1.027 | +0.2% | 90.7% | 88.5% vs 87.4% (+7.6%) |
| 150 SKUs, Croston/Holt-Winters routing (old) | 104.8% / 1.001 | 95.6% / 0.916 | 94.9% / 0.907 | 104.7% / 1.020 | +6.2% | 88.7% | 91.1% vs 88.0% (+12.1%) |
| 300 SKUs, Croston/Holt-Winters routing (old) | 106.8% / 1.126 | 98.4% / 1.027 | 97.7% / 1.020 | 110.7% / 1.140 | +9.8% | 86.5% | 90.5% vs 87.4% (+6.5%) |

The old version chose per product between Croston-SBA and Holt-Winters using the last 14 days of that
product's history. It was removed: the app model scored worse than plain Holt-Winters, and Croston-SBA was the
weakest model in this test. The current `auto` is Holt-Winters for products with 4+ weeks of history and a
28-day moving average below that. The interval multiplier `SIGMA_K` is 0.85 in the current rows.

## What the results show

- **Removing the routing improved the app model by about 9-11%** (WAPE 104.7% to 95.6% at 150 SKUs, 110.7% to
  98.4% at 300 SKUs) and removed the over-forecasting bias (+6.2% / +9.8% to about 0%).
- **The app model now beats seasonal-naive by 8.8% (150 SKUs) and 7.9% (300 SKUs).** It beats seasonal-naive
  on about 69-71% of individual products. It wins on fewer products than the old routing (74%) but loses by
  less on the rest.
- **ETS is marginally better than Holt-Winters** (MASE 0.907 vs 0.916 and 1.020 vs 1.027). The difference is
  small and ETS tries three configurations per product and fits several times slower, so the app uses Holt-Winters.
- **Absolute error is still high** (WAPE about 96-98%). The data is noisy and lumpy, so the gain over the
  baseline is modest.
- **More SKUs means a harder test.** Going from 150 to 300 SKUs adds slower-selling, lumpier products,
  so every model's error rises. That is a change in the data mix, not in the models.
- **Prediction intervals are conservative:** 80% intervals contained the actual demand about 91% of the time
  (93.6% with `SIGMA_K` = 1.15, 91% with 0.85). Coverage falls slowly as the multiplier drops, probably because
  many zero-demand days sit inside the interval.
- **Reorder simulation** (last 56 days, 7-day lead time, weekly review, 95% service-level target): the
  forecast-based policy reached about 1.1 points higher fill rate than a 28-day-average baseline, with 8-18%
  more stock. It did not reach the 95% target. The comparison is not at equal inventory.
- **The old routing gave a better fill-rate-for-stock trade-off in the replay** (150 SKUs: 91.1% at +12% stock
  vs 89.1% at +18% now; 300 SKUs: 90.5% at +6.5% vs 88.5% at +7.6%), even though its forecasts were less
  accurate. Safety-stock calibration is the next thing to improve.
- Raising `SIGMA_K` to 1.15 gave 92.2% / 91.4% fill rate but 44% / 31% more stock than the baseline.
- `SAFETY_K` (safety stock only) gives the same direction: 1.0 reaches 90.8% fill rate at +31% stock (150 SKUs). The default stays 0.85, since each extra point of fill rate costs a lot of stock.

## Full results

<details>
<summary>150 SKUs, Holt-Winters only (current)</summary>

150 SKUs. Demand mix: erratic 25, lumpy 125.

| Model | WAPE | MASE | Bias |
|---|---|---|---|
| ets_auto | 94.9% | 0.907 | -0.9% |
| holt_winters | 95.6% | 0.916 | -0.1% |
| auto | 95.6% | 0.916 | -0.1% |
| ma28 | 96.1% | 0.942 | -8.8% |
| snaive | 104.8% | 1.001 | -10.6% |
| croston_sba | 108.9% | 1.068 | 3.8% |
| naive | 124.7% | 1.188 | 10.8% |

`auto` beats seasonal-naive on 69.4% of SKUs. Best model per SKU: holt_winters 66, naive 30, snaive 17,
ma28 14, ets_auto 9, croston_sba 8. 80% interval coverage: 91.1% overall (erratic 91.5%, lumpy 91.0%).

Reorder simulation (144 SKUs): Cash2Cart 89.1% fill rate with 118,240 average units on hand;
baseline 88.0% with 100,253.
</details>

<details>
<summary>300 SKUs, Holt-Winters only (current)</summary>

300 SKUs. Demand mix: erratic 40, lumpy 260.

| Model | WAPE | MASE | Bias |
|---|---|---|---|
| ets_auto | 97.7% | 1.020 | -0.7% |
| holt_winters | 98.4% | 1.027 | 0.2% |
| auto | 98.4% | 1.027 | 0.2% |
| ma28 | 98.7% | 1.047 | -7.6% |
| snaive | 106.8% | 1.126 | -10.5% |
| croston_sba | 115.3% | 1.193 | 8.2% |
| naive | 119.7% | 1.188 | 0.6% |

`auto` beats seasonal-naive on 70.7% of SKUs. Best model per SKU: holt_winters 112, naive 67, snaive 37,
ets_auto 28, ma28 25, croston_sba 14. 80% interval coverage: 90.7% overall (erratic 90.0%, lumpy 90.8%).

Reorder simulation (283 SKUs): Cash2Cart 88.5% fill rate with 172,151 average units on hand;
baseline 87.4% with 160,051.
</details>

<details>
<summary>Same runs with SIGMA_K = 1.15</summary>

Point forecasts are identical to the current runs. Only the interval width and safety stock change.

| Run | 80% range coverage | Fill rate: Cash2Cart vs baseline | Avg units on hand: Cash2Cart vs baseline |
|---|---|---|---|
| 150 SKUs | 93.6% | 92.2% vs 88.0% | 144,051 vs 100,253 |
| 300 SKUs | 93.6% | 91.4% vs 87.4% | 209,016 vs 160,051 |
</details>

<details>
<summary>150 SKUs, safety-stock multiplier sweep (SAFETY_K)</summary>

`SAFETY_K` changes only safety stock, not the interval width (coverage stays 91.1%). Default equals `SIGMA_K` (0.85).

| SAFETY_K | Fill rate | Avg units on hand | Stock vs baseline |
|---|---|---|---|
| 0.85 (default) | 89.1% | 118,240 | +17.9% |
| 1.0 | 90.8% | 131,079 | +30.7% |
| 1.15 (same as SIGMA_K = 1.15 run) | 92.2% | 144,051 | +43.7% |
| Baseline (28-day mean) | 88.0% | 100,253 | 0% |

Each step up buys about 1.5 points of fill rate for about 13,000 more units on hand. None of these beat the old Croston routing trade-off (91.1% at +12.1%). Run on 150 SKUs only.
</details>

<details>
<summary>150 SKUs, Croston/Holt-Winters routing (old)</summary>

| Model | WAPE | MASE | Bias |
|---|---|---|---|
| ets_auto | 94.9% | 0.907 | -0.9% |
| holt_winters | 95.6% | 0.916 | -0.1% |
| ma28 | 96.1% | 0.942 | -8.8% |
| auto | 104.7% | 1.020 | 6.2% |
| snaive | 104.8% | 1.001 | -10.6% |
| croston_sba | 108.9% | 1.068 | 3.8% |
| naive | 124.7% | 1.188 | 10.8% |

`auto` beat seasonal-naive on 74.3% of SKUs. 80% interval coverage: 88.7% overall.

Reorder simulation (144 SKUs): Cash2Cart 91.1% fill rate with 112,343 average units on hand;
baseline 88.0% with 100,253.
</details>

<details>
<summary>300 SKUs, Croston/Holt-Winters routing (old)</summary>

| Model | WAPE | MASE | Bias |
|---|---|---|---|
| ets_auto | 97.7% | 1.020 | -0.7% |
| holt_winters | 98.4% | 1.027 | 0.2% |
| ma28 | 98.7% | 1.047 | -7.6% |
| snaive | 106.8% | 1.126 | -10.5% |
| auto | 110.7% | 1.140 | 9.8% |
| croston_sba | 115.3% | 1.193 | 8.2% |
| naive | 119.7% | 1.188 | 0.6% |

`auto` beat seasonal-naive on 73.9% of SKUs. 80% interval coverage: 86.5% overall.

Reorder simulation (283 SKUs): Cash2Cart 90.5% fill rate with 170,417 average units on hand;
baseline 87.4% with 160,051.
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
- `SIGMA_K` was tuned on this same dataset, so the interval and reorder numbers are not out-of-sample.

## Reproduce

Download `online_retail_II.xlsx` from the UCI link above into `backend/data/` (not committed), then:

```bash
cd backend
MAX_SKUS=150 python scripts/eval_real.py data/online_retail_II.xlsx --horizon 14 --folds 4 --policy
MAX_SKUS=300 python scripts/eval_real.py data/online_retail_II.xlsx --horizon 14 --folds 4 --policy
```

(On Windows PowerShell, set the cap first with `$env:MAX_SKUS = "150"`. If `DATABASE_URL` points at Postgres
and you only want the evaluation, also set `$env:DATABASE_URL = "sqlite:///./eval.db"`.)
