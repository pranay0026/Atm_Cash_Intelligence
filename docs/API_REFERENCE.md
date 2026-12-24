# API Reference

Interactive OpenAPI / Swagger UI is automatically served at **`/docs`**.

---

## Endpoints Summary

| Method | Path | Audience | Description |
| --- | --- | --- | --- |
| `GET` | `/` | Browser | Operations Console web application |
| `GET` | `/dashboard` | Browser | Alias for `/` (Operations Console) |
| `GET` | `/health` | Ops / Probes | Health check & model load status |
| `GET` | `/api/status` | Integrations | Service metadata & version JSON |
| `POST` | `/api/daily-plan` | Frontend / Ops | **Plain-English daily forecast & refill plan** (auto-computes model inputs from daily history) |
| `GET` | `/api/sample-atm` | Frontend | Pre-loaded Mount Road ATM 35-day sample |
| `GET` | `/api/insights` | Frontend | Verified evaluation metrics & policy comparison |
| `POST` | `/predict` | ML Integrations | Direct 15-feature XGBoost demand prediction (unchanged) |
| `POST` | `/recommend-replenishment` | ML Integrations | Direct 15-feature prediction + replenishment decision (unchanged) |

---

## `GET /health`

```json
{
  "status": "healthy",
  "model_loaded": true
}
```

---

## `POST /api/daily-plan`

Accepts everyday operational inputs and automatically computes all 15 model features strictly from dates `< forecast_date`.

### Request Body

```json
{
  "forecast_date": "2015-09-16",
  "current_cash": 650000,
  "safety_reserve": 200000,
  "cash_capacity": 2000000,
  "coverage_days": 2,
  "daily_history": [
    { "date": "2015-09-14", "amount": 642400 },
    { "date": "2015-09-15", "amount": 756300 }
  ]
}
```

- `amount` can be `null` to indicate the ATM was closed or had no recorded withdrawal that day.
- Duplicate dates in `daily_history` return HTTP `422`.
- `current_cash > cash_capacity` returns HTTP `422`.

### Example `curl`

```bash
curl -X POST https://atm-cash-intelligence-80513703535.asia-south1.run.app/api/daily-plan \
  -H "Content-Type: application/json" \
  -d '{
    "forecast_date": "2015-09-16",
    "current_cash": 650000,
    "safety_reserve": 200000,
    "cash_capacity": 2000000,
    "coverage_days": 2,
    "daily_history": [
      {"date": "2015-09-14", "amount": 642400},
      {"date": "2015-09-15", "amount": 756300}
    ]
  }'
```

### Response Body

```json
{
  "forecast_date": "2015-09-16",
  "weekday_name": "Wednesday",
  "is_weekend": false,
  "predicted_withdrawal": 698120.5,
  "current_cash": 650000.0,
  "required_cash": 1596241.0,
  "recommended_refill": 1350000.0,
  "needs_refill": true,
  "projected_closing_cash": 1301879.5,
  "projected_cash_after_refill": 2000000.0,
  "days_of_cash_remaining": 0.9,
  "history_days_used": 2,
  "recent_7_day_average": 699350.0,
  "recent_30_day_average": 699350.0,
  "data_quality": "limited",
  "data_quality_message": "Building profile — 2 recent day(s) recorded. Accuracy improves once at least 5 of the last 7 days are logged.",
  "currency": "INR",
  "model_name": "XGBoost"
}
```

---

## `POST /predict` (Direct ML Contract)

Unchanged direct interface to `models/final_xgboost.joblib`. Requires all 15 features (`extra="forbid"`).

```json
{
  "day_of_week": 2,
  "day_of_month": 15,
  "month": 6,
  "is_weekend": 0,
  "lag_1": 600000,
  "lag_7": 650000,
  "lag_14": 580000,
  "lag_1_missing": 0,
  "lag_7_missing": 0,
  "lag_14_missing": 0,
  "rolling_mean_7": 620000,
  "rolling_mean_30": 610000,
  "rolling_std_7": 90000,
  "rolling_count_7": 7,
  "rolling_count_30": 30
}
```

Response:
```json
{
  "predicted_withdrawal": 612345.67,
  "currency": "INR",
  "model": "XGBoost"
}
```

---

## `POST /recommend-replenishment` (Direct ML Contract)

Same 15 features plus:
- `current_cash` (required, ≥ 0)
- `safety_stock` (default `200000`, ≥ 0)
- `atm_capacity` (default `2000000`, > 0)
- `coverage_days` (default `2`, > 0)

Response:
```json
{
  "predicted_withdrawal": 612345.67,
  "current_cash": 400000.0,
  "required_cash": 1424691.34,
  "recommended_replenishment": 1600000.0,
  "needs_replenishment": true,
  "currency": "INR"
}
```
