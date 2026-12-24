# Machine Learning Pipeline Documentation

This document records the exact ML methodology, data splits, model tuning, holdout results, and replenishment optimization logic used in **ATM Cash Intelligence**. All ML scripts and artifacts remain untouched by the frontend redesign.

---

## 1. Source Dataset

- **File:** `data/raw/AggregatedData.csv`
- **ATMs in raw file:** `Big Street ATM`, `Mount Road ATM`, `Airport ATM`, `KK Nagar ATM`, `Christ College ATM`
- **Selected ATM for modeling:** `Mount Road ATM`
- **Target variable:** `Total amount Withdrawn` (INR)
- **Cleaning script:** `src/clean_data.py` → outputs `data/processed/mount_road_daily.csv`
  - Date format normalized (`%d-%m-%Y`) with duplicate check.
  - Full continuous daily calendar created (`2011-01-01` to `2017-09-29`).
  - **2,464 calendar days** · **2,256 observed withdrawal days** · **208 missing days** (explicitly preserved via `is_missing_record`).
  - Zero negative withdrawal amounts.

---

## 2. Chronological Data Splits

Defined in `src/split_data.py` with **no random shuffling** to prevent future-to-past leakage:

| Split | Date Range | Calendar Days | Observed Days | Notes |
| --- | --- | ---: | ---: | --- |
| Training | `2011-01-01` to `2014-07-01` | 1,278 | 1,262 | 70% of 2011–2015 |
| Validation | `2014-07-02` to `2015-04-01` | 274 | 274 | 15% of 2011–2015 |
| Holdout Test | `2015-04-02` to `2015-12-31` | 274 | 245 | Last observed date: `2015-12-05` |
| Drift Period | `2016-01-01` to `2017-09-29` | 638 | 475 | Separated for post-2015 shift analysis |

---

## 3. Feature Engineering (15 Features)

Implemented in `src/feature_engineering.py` (and replicated identically at inference time by `src/api/operations_service.py` using strictly past dates `< forecast_date`):

### Calendar Features
- `day_of_week` (0 = Monday … 6 = Sunday)
- `day_of_month` (1–31)
- `month` (1–12)
- `is_weekend` (1 if Saturday/Sunday, else 0)

### Past Withdrawal Features (Strictly Shifted)
- `lag_1`, `lag_7`, `lag_14` — withdrawal amounts from 1, 7, and 14 calendar days prior
- `lag_1_missing`, `lag_7_missing`, `lag_14_missing` — binary indicators (1 when prior day is missing)

### Rolling Window Features (Calculated on `target.shift(1)`)
- `rolling_mean_7` — 7-day rolling mean (`min_periods=5`)
- `rolling_mean_30` — 30-day rolling mean (`min_periods=20`)
- `rolling_std_7` — 7-day rolling sample std (`min_periods=5`, `ddof=1`)
- `rolling_count_7` — count of observed values in prior 7 days
- `rolling_count_30` — count of observed values in prior 30 days

Missing values inside the feature matrix are handled by `SimpleImputer(strategy="median", keep_empty_features=True)` inside the fitted scikit-learn `Pipeline`.

---

## 4. Model Progression & Benchmarks

### Baselines (`reports/baseline_results.csv`)

| Split | Baseline | Evaluated Days | MAE (INR) | RMSE (INR) | WAPE |
| --- | --- | ---: | ---: | ---: | ---: |
| Validation | Previous Day | 274 | 204,937.23 | 258,725.71 | 30.22% |
| Validation | Same Day Last Week | 274 | 225,425.55 | 275,464.82 | 33.24% |
| Validation | 7-Day Moving Average | 274 | 174,584.10 | 216,528.19 | 25.74% |
| Test | Previous Day | 243 | 234,672.02 | 298,743.10 | 38.94% |
| Test | Same Day Last Week | 244 | 238,037.70 | 296,593.04 | 39.64% |
| Test | 7-Day Moving Average | 245 | 178,310.99 | 229,607.83 | 29.73% |

### Time-Series Cross-Validation (`reports/time_series_cv_summary.csv`)

3 expanding-window folds (637 → 817 → 1,081 training samples):

| Model | Mean MAE (INR) | Std MAE (INR) | Mean WAPE |
| --- | ---: | ---: | ---: |
| XGBoost | 140,728.59 | 11,621.86 | 23.71% |
| LightGBM | 144,315.06 | 3,461.41 | 24.32% |

### Tuned Validation Comparison (`reports/tuned_validation_results.csv`)

| Model | Validation MAE (INR) | RMSE (INR) | WAPE |
| --- | ---: | ---: | ---: |
| **Tuned XGBoost** | **129,653.93** | **166,092.65** | **19.12%** |
| Tuned LightGBM | 130,721.61 | 166,300.96 | 19.28% |

### Final Holdout Test (`src/models/final_test.py` → `reports/final_test_metrics.csv`)

Retrained on **train + validation (1,536 observed rows)** and evaluated once on the **245-day holdout test set**:

- **Pipeline:** `SimpleImputer(strategy="median", keep_empty_features=True)` + `XGBRegressor(n_estimators=300, learning_rate=0.03, max_depth=3, min_child_weight=5, subsample=0.8, colsample_bytree=0.9, reg_lambda=5.0, objective="reg:squarederror", tree_method="hist", random_state=42)`
- **Post-processing:** Clamped to non-negative (`max(0.0, prediction)`)
- **MAE:** ₹156,948.77
- **RMSE:** ₹207,025.48
- **WAPE:** 26.17%
- **7-Day Baseline MAE (common dates):** ₹178,310.99
- **Improvement:** **11.98%**
- **Saved artifact:** `models/final_xgboost.joblib`

### XGBoost Feature Importance (`reports/xgboost_feature_importance.csv`)

| Rank | Feature | Importance |
| ---: | --- | ---: |
| 1 | `day_of_month` | 0.2177 |
| 2 | `day_of_week` | 0.1910 |
| 3 | `is_weekend` | 0.1232 |
| 4 | `lag_1` | 0.0742 |
| 5 | `rolling_mean_7` | 0.0657 |
| 6 | `rolling_mean_30` | 0.0638 |
| 7 | `rolling_std_7` | 0.0567 |
| 8 | `lag_7` | 0.0506 |
| 9 | `lag_14` | 0.0459 |
| 10 | `rolling_count_30` | 0.0420 |
| 11 | `month` | 0.0396 |
| 12 | `rolling_count_7` | 0.0296 |
| 13–15 | `lag_*_missing` | 0.0000 |

---

## 5. Replenishment Optimization Engine

Implemented in `src/replenishment/replenishment_engine.py` and evaluated in `src/replenishment/compare_policies.py`:

### Smart Coverage Policy (`intelligent_replenishment`)
```text
required_cash = predicted_demand * coverage_days + safety_stock

if current_cash < required_cash:
    replenishment = atm_capacity - current_cash
else:
    replenishment = 0
```

### Operational Cost Formula (`calculate_operational_cost`)
- `delivery_cost = replenishment_events * 1,000`
- `holding_cost = average_cash * 0.06 * (days / 365)`
- `shortage_cost = total_unmet_demand * 0.10`
- `total_cost = delivery_cost + holding_cost + shortage_cost`

### Simulated Results (245 Test Days, `reports/policy_comparison.csv`)

| Policy | Refills | Stockouts | Unmet Demand (INR) | Avg Closing Cash (INR) | Delivery (INR) | Holding (INR) | Shortage (INR) | Total Cost (INR) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `intelligent` (2-day) | 164 | **0** | 0.00 | 1,222,889.80 | 164,000 | 49,250.63 | 0.00 | **213,250.63** |
| `fixed` (₹5L threshold) | 81 | 17 | 3,019,800.00 | 845,502.86 | 81,000 | 34,051.76 | 301,980.00 | 417,031.76 |
| `forecast` (1-day) | 240 | 28 | 2,620,148.71 | 232,505.47 | 240,000 | 9,363.92 | 262,014.87 | 511,378.79 |

---

## 6. Reproducing Training & Reports

```powershell
python src/clean_data.py
python src/split_data.py
python src/feature_engineering.py
python src/models/baseline_models.py
python src/models/time_series_cv.py
python src/models/tune_xgboost.py
python src/models/final_test.py
python src/replenishment/compare_policies.py
```
