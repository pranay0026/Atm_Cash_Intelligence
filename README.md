# ATM Cash Intelligence

An end-to-end **ATM cash demand forecasting and intelligent replenishment platform** with a clean, jargon-free **Operations Console** for mounting ATMs, logging daily withdrawals, and generating next-day refill recommendations.

**Live App (Google Cloud Run):** https://atm-cash-intelligence-80513703535.asia-south1.run.app  
**Interactive API Docs (Swagger):** https://atm-cash-intelligence-80513703535.asia-south1.run.app/docs

---

## Why This Project Exists

Bank and ATM operations teams face a daily balancing act:
- **Too little cash** causes stockouts, lost customer trust, and emergency cash deliveries.
- **Too much cash** locks up working capital and increases holding and insurance costs.

**ATM Cash Intelligence** pairs a rigorously validated **XGBoost forecasting model** with a **cost-aware smart replenishment policy** behind a simple web dashboard where staff only enter everyday information — **ATM profile details, current vault cash, and daily withdrawal totals** — without ever seeing ML jargon.

---

## Key Results (Mount Road ATM Holdout Test)

Evaluated chronologically on **245 unseen test days** (`2015-04-02` to `2015-12-05`) with zero future data leakage:

| Metric | Result |
| --- | --- |
| Final Model | Tuned XGBoost (`models/final_xgboost.joblib`) |
| Holdout Test MAE | **₹1,56,948.77** |
| Holdout Test RMSE | ₹2,07,025.48 |
| Holdout Test WAPE | **26.17%** |
| 7-Day Moving Average Baseline MAE | ₹1,78,310.99 |
| **MAE Improvement over Baseline** | **11.98%** |

### Replenishment Policy Simulation (245 Test Days)

*Simulation parameters: Initial cash ₹10,00,000 · Vault capacity ₹20,00,000 · Safety buffer ₹2,00,000 · Fixed threshold ₹5,00,000 · Delivery cost ₹1,000/trip · Annual holding cost 6% · Shortage penalty 10%.*

| Policy | Refill Trips | Stockout Days | Unmet Demand | Total Operational Cost |
| --- | ---: | ---: | ---: | ---: |
| **Smart Coverage Plan (2-day)** | 164 | **0** | **₹0** | **₹2,13,250.63** |
| Fixed Threshold Rule (₹5L) | 81 | 17 | ₹30,19,800.00 | ₹4,17,031.76 |
| Single-Day Forecast Rule | 240 | 28 | ₹26,20,148.71 | ₹5,11,378.79 |

The Smart Coverage Plan eliminated all stockout days and lowered total operational cost by **58.3%** compared to the single-day forecast rule and **48.9%** compared to the fixed-threshold rule.

---

## Architecture

```mermaid
flowchart LR
    U[ATM Operations Staff] --> UI[Web Operations Console<br/>Mount ATM · Log Cash · Plan Refill]
    UI -->|POST /api/daily-plan| OPS[Operations Service<br/>src/api/operations_service.py]
    UI -->|localStorage + JSON/CSV Backup| LS[(Browser Storage)]
    OPS -->|Auto-computes 15 model inputs| PS[Prediction Service<br/>src/api/prediction_service.py]
    PS --> MODEL[(final_xgboost.joblib)]
    OPS --> REP[Replenishment Engine<br/>src/replenishment/replenishment_engine.py]
    EXT[API Integrators] -->|POST /predict<br/>POST /recommend-replenishment| PS
```

- **Zero ML changes for the frontend:** `operations_service.py` translates plain-English dates and daily withdrawal logs into the exact 15 features expected by the unchanged `final_xgboost.joblib` pipeline and calls `predict_demand()` and `intelligent_replenishment()` directly.
- **Persistent ATM profiles at zero extra cloud cost:** Mounted ATMs and daily withdrawal histories are stored in the browser (`localStorage`), with one-click **JSON Backup/Restore** and **CSV Import/Export**, plus a pre-loaded **Mount Road ATM** demo sample (35 real historical days).

---

## Quick Start (Local)

### 1. Create virtual environment & install dependencies

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Run the web app and API

```powershell
uvicorn src.api.main:app --reload --port 8080
```

Open:
- **Operations Console:** http://localhost:8080/
- **API Documentation (Swagger):** http://localhost:8080/docs
- **Health Check:** http://localhost:8080/health

### 3. Run automated tests

```powershell
python -m pytest -v
```

### 4. Run with Docker

```powershell
docker build -t atm-cash-intelligence .
docker run -p 8080:8080 atm-cash-intelligence
```

---

## Using the Operations Console

1. **Fleet Overview** — See every mounted ATM at a glance, cash vault utilization bars, next-day predicted demand, and total recommended refill.
2. **Mount / Edit ATM** — Register any ATM (name, ID, location, cash capacity, current balance, safety buffer, coverage target). Choose to start fresh or pre-load the 35-day **Mount Road ATM** historical sample.
3. **Daily Prediction & Refill** — Pick a forecast date and confirm cash currently inside the ATM. Optionally record yesterday's total withdrawal right on the form. Click **Predict Cash & Refill Plan** to view:
   - Clear **Refill Needed / Cash Healthy** decision banner
   - Predicted cash needed & recommended refill amount
   - Vault capacity gauge & expected end-of-day balance
   - 14-day withdrawal trend chart
   - One-click **Confirm & Record Refill** button
4. **Daily Withdrawal Log** — Enter each day's total withdrawal (or mark *"ATM closed / no record"*), edit past rows, or bulk **Import / Export CSV**.
5. **Accuracy & Guide** — View verified forecast accuracy, policy cost comparisons, and top drivers of daily cash demand.

For the full staff manual, see [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

---

## Documentation Index

| Guide | Purpose |
| --- | --- |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Step-by-step guide for bank & ATM operations teams (non-technical) |
| [docs/ML_PIPELINE.md](docs/ML_PIPELINE.md) | Dataset, cleaning, splits, feature engineering, CV, tuning, and replenishment math |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) | Full HTTP API docs with request/response examples and `curl` snippets |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Docker & Google Cloud Run deployment, updates, and verification |

---

## Repository Structure

```text
ATM-Cash-Intelligence/
├── data/
│   ├── raw/                        # Original AggregatedData.csv (5 ATMs)
│   └── processed/                  # Cleaned Mount Road series & chronological splits
├── docs/                           # User, ML, API, and Deployment guides
├── frontend/
│   ├── index.html                  # Operations Console HTML shell
│   └── static/
│       ├── styles.css              # Design system & responsive layout
│       ├── app.js                  # ATM registration, daily logging, charts & API integration
│       └── sample_data.json        # 35-day real Mount Road ATM sample (Aug–Sep 2015)
├── models/
│   └── final_xgboost.joblib        # Deployed Tuned XGBoost Pipeline (Imputer + Regressor)
├── reports/                        # Evaluation CSVs, simulation outputs, and EDA figures
├── src/
│   ├── api/
│   │   ├── main.py                 # FastAPI app, frontend serving, and route wiring
│   │   ├── model_loader.py         # Loads final_xgboost.joblib
│   │   ├── prediction_service.py   # Unchanged 15-feature prediction wrapper
│   │   ├── schemas.py              # Direct ML API Pydantic schemas
│   │   └── operations_service.py   # Plain-English daily plan adapter & insights
│   ├── models/                     # Training, CV, tuning, and holdout test scripts
│   ├── replenishment/              # Policy engine, simulator, and cost comparisons
│   └── *.py                        # EDA, gap analysis, cleaning, splitting, feature engineering
├── tests/
│   ├── test_api.py                 # API unit & integration tests
│   └── verify_model_prediction.py  # Direct-vs-API prediction consistency check
├── Dockerfile
├── .dockerignore
├── .gitignore
└── requirements.txt
```

---

## Google Cloud Deployment

Deployed to **Google Cloud Run**:
- **Project ID:** `ml-monitoring-pranay-2026`
- **Service:** `atm-cash-intelligence`
- **Region:** `asia-south1` (Mumbai)
- **URL:** https://atm-cash-intelligence-80513703535.asia-south1.run.app

To redeploy after changes:

```powershell
gcloud run deploy atm-cash-intelligence `
  --source . `
  --region asia-south1 `
  --project ml-monitoring-pranay-2026 `
  --allow-unauthenticated
```

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for full details.
