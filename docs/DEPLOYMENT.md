# Deployment Guide (Docker & Google Cloud Run)

This service runs as a single lightweight container serving **both** the FastAPI backend and the Operations Console frontend on port `8080`.

---

## Current Cloud Run Deployment

| Setting | Value |
| --- | --- |
| GCP Project ID | `ml-monitoring-pranay-2026` |
| Service Name | `atm-cash-intelligence` |
| Region | `asia-south1` (Mumbai) |
| Access | Public (`--allow-unauthenticated`) |
| Live URL | https://atm-cash-intelligence-80513703535.asia-south1.run.app |

---

## Prerequisites

- [Google Cloud CLI (`gcloud`)](https://cloud.google.com/sdk/docs/install) authenticated (`gcloud auth login`)
- Project selected:
  ```powershell
  gcloud config set project ml-monitoring-pranay-2026
  gcloud config set run/region asia-south1
  ```

---

## Deploy / Update Cloud Run

Cloud Build builds the image from `Dockerfile` directly — no local Docker installation is required:

```powershell
gcloud run deploy atm-cash-intelligence `
  --source . `
  --region asia-south1 `
  --project ml-monitoring-pranay-2026 `
  --allow-unauthenticated `
  --max-instances 1 `
  --set-env-vars "APP_USERNAME=<USER_ID>,APP_PASSWORD=<PASSWORD>,APP_SESSION_SECRET=<RANDOM_HEX>"
```

### Access Protection (Environment Variables)

Never commit credentials to Git. When `APP_USERNAME` and `APP_PASSWORD` are set, `src/api/auth.py` protects the web console, `/static/app.js`, `/docs`, and all prediction endpoints (`/api/*`, `/predict`, `/recommend-replenishment`) behind a signed `HttpOnly` session cookie (and also accepts HTTP Basic Auth for API scripts). Only `/health`, `/login`, `/api/login`, `/api/logout`, and `/static/styles.css` remain public.

- **`APP_USERNAME`** — Authorized login User ID
- **`APP_PASSWORD`** — Authorized login password
- **`APP_SESSION_SECRET`** — Random hex string used to sign session cookies consistently across container restarts
- **`--max-instances 1`** — Caps scaling to keep Cloud Run credit usage tightly bounded

### What Is Included in the Container

Per `Dockerfile` and `.dockerignore`:
- `requirements.txt` (installed with `--no-cache-dir`)
- `src/` (FastAPI API + prediction wrapper + replenishment engine)
- `frontend/` (HTML shell, CSS, JS, and `sample_data.json`)
- `models/final_xgboost.joblib` (deployed model artifact only)

Excluded to keep the container small and fast: `venv/`, `data/`, `reports/`, `notebooks/`, `.git/`, tests, and logs.

---

## Post-Deployment Verification

```powershell
# 1. Health check
curl https://atm-cash-intelligence-80513703535.asia-south1.run.app/health

# 2. Sample ATM payload
curl https://atm-cash-intelligence-80513703535.asia-south1.run.app/api/sample-atm

# 3. Verified insights payload
curl https://atm-cash-intelligence-80513703535.asia-south1.run.app/api/insights
```

Open https://atm-cash-intelligence-80513703535.asia-south1.run.app/ in a browser to verify the Operations Console loads cleanly and predictions return immediately.

---

## Operational Notes

- **Scaling & Cost:** Cloud Run scales to zero when idle and incurs no extra database cost because ATM profiles and daily logs persist client-side in `localStorage` with JSON/CSV export and import.
- **Cold Starts:** First request after idle loads `models/final_xgboost.joblib` (~352 KB) during FastAPI lifespan startup.
- **Logs:**
  ```powershell
  gcloud run services logs read atm-cash-intelligence --region asia-south1 --project ml-monitoring-pranay-2026 --limit 50
  ```
