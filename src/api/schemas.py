
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day_of_week: int = Field(ge=0, le=6)
    day_of_month: int = Field(ge=1, le=31)
    month: int = Field(ge=1, le=12)
    is_weekend: int = Field(ge=0, le=1)

    lag_1: Optional[float] = Field(default=None, ge=0)
    lag_7: Optional[float] = Field(default=None, ge=0)
    lag_14: Optional[float] = Field(default=None, ge=0)

    lag_1_missing: int = Field(ge=0, le=1)
    lag_7_missing: int = Field(ge=0, le=1)
    lag_14_missing: int = Field(ge=0, le=1)

    rolling_mean_7: Optional[float] = Field(default=None, ge=0)
    rolling_mean_30: Optional[float] = Field(default=None, ge=0)
    rolling_std_7: Optional[float] = Field(default=None, ge=0)

    rolling_count_7: int = Field(ge=0, le=7)
    rolling_count_30: int = Field(ge=0, le=30)


class PredictionResponse(BaseModel):
    predicted_withdrawal: float
    currency: str = "INR"
    model: str = "XGBoost"


class ReplenishmentRequest(PredictionRequest):
    current_cash: float = Field(ge=0)
    safety_stock: float = Field(default=200000, ge=0)
    atm_capacity: float = Field(default=2000000, gt=0)
    coverage_days: float = Field(default=2, gt=0)


class ReplenishmentResponse(BaseModel):
    predicted_withdrawal: float
    current_cash: float
    required_cash: float
    recommended_replenishment: float
    needs_replenishment: bool
    currency: str = "INR"
