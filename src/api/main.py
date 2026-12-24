
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.replenishment.replenishment_engine import intelligent_replenishment

from .model_loader import load_model
from .operations_service import (
    DailyForecastRequest,
    DailyForecastResponse,
    generate_daily_plan,
    get_model_insights,
    load_sample_atm,
)
from .prediction_service import predict_demand
from .schemas import (
    PredictionRequest,
    PredictionResponse,
    ReplenishmentRequest,
    ReplenishmentResponse,
)

# Project root directory
BASE_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = BASE_DIR / "frontend"
STATIC_DIR = FRONTEND_DIR / "static"


# Load ML model when API starts
@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model = load_model()
    print("XGBoost model loaded successfully!")

    yield

    app.state.model = None


# FastAPI application
app = FastAPI(
    title="ATM Cash Intelligence API",
    description=(
        "ATM cash demand forecasting and intelligent replenishment — "
        "includes both plain-English operations endpoints (/api/*) and "
        "direct ML endpoints (/predict, /recommend-replenishment)."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

if STATIC_DIR.is_dir():
    app.mount(
        "/static",
        StaticFiles(directory=str(STATIC_DIR)),
        name="static",
    )


def _serve_frontend():
    dashboard_path = FRONTEND_DIR / "index.html"
    if not dashboard_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Frontend application not found",
        )
    return FileResponse(dashboard_path, media_type="text/html")


# Home endpoint serves the ATM Operations Console
@app.get("/", include_in_schema=False)
def home():
    return _serve_frontend()


# Dashboard alias (kept for backwards compatibility)
@app.get("/dashboard", include_in_schema=False)
def dashboard():
    return _serve_frontend()


# Service status JSON endpoint
@app.get("/api/status")
def api_status():
    return {
        "project": "ATM Cash Intelligence",
        "status": "running",
        "version": "2.0.0",
        "dashboard": "/",
        "documentation": "/docs",
    }


# Health check endpoint
@app.get("/health")
def health(request: Request):
    return {
        "status": "healthy",
        "model_loaded": request.app.state.model is not None,
    }


# Plain-English daily forecast & refill plan endpoint
@app.post("/api/daily-plan", response_model=DailyForecastResponse)
def daily_plan(payload: DailyForecastRequest, request: Request):
    try:
        return generate_daily_plan(request.app.state.model, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# Pre-loaded Mount Road ATM historical sample
@app.get("/api/sample-atm")
def sample_atm():
    try:
        return load_sample_atm()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# Verified model performance & policy comparison summary
@app.get("/api/insights")
def insights():
    return get_model_insights()


# Direct ML prediction endpoint (unchanged contract)
@app.post("/predict", response_model=PredictionResponse)
def predict(payload: PredictionRequest, request: Request):
    try:
        predicted = predict_demand(request.app.state.model, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return PredictionResponse(predicted_withdrawal=predicted)


# Direct intelligent replenishment endpoint (unchanged contract)
@app.post(
    "/recommend-replenishment",
    response_model=ReplenishmentResponse,
)
def recommend_replenishment(
    payload: ReplenishmentRequest,
    request: Request,
):
    if payload.current_cash > payload.atm_capacity:
        raise HTTPException(
            status_code=422,
            detail="Current cash exceeds ATM capacity",
        )

    try:
        predicted = predict_demand(request.app.state.model, payload)

        decision = intelligent_replenishment(
            current_cash=payload.current_cash,
            predicted_demand=predicted,
            safety_stock=payload.safety_stock,
            atm_capacity=payload.atm_capacity,
            coverage_days=payload.coverage_days,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return ReplenishmentResponse(
        predicted_withdrawal=predicted,
        current_cash=payload.current_cash,
        required_cash=round(decision["required_cash"], 2),
        recommended_replenishment=round(decision["replenishment"], 2),
        needs_replenishment=decision["needs_replenishment"],
    )
