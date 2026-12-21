"""Pydantic request schemas for the FastAPI layer."""

from __future__ import annotations

from pydantic import BaseModel, Field


class BillRequest(BaseModel):
    units: float = Field(..., ge=0, description="Units (kWh) consumed this month")
    category: str = Field("unprotected",
                          description="protected | unprotected | commercial")
    sanctioned_load_kw: float = Field(1.0, gt=0)
    fpa_pkr_per_unit: float | None = Field(
        None, description="Override fuel price adjustment (PKR/unit, may be negative)")


class ApplianceItem(BaseModel):
    name: str
    watts: float | None = Field(None, gt=0,
                                description="Omit to use the catalogue wattage")
    quantity: int = Field(1, ge=1)
    hours_per_day: float = Field(1.0, ge=0, le=24)
    days_per_month: float = Field(30.0, gt=0, le=31)


class ApplianceRequest(BaseModel):
    units: float = Field(..., ge=0, description="Current monthly units (sets marginal rate)")
    category: str = "unprotected"
    sanctioned_load_kw: float = Field(1.0, gt=0)
    appliances: list[ApplianceItem]


class SavingsRequest(BillRequest):
    appliances: list[ApplianceItem] = []


class BudgetRequest(BaseModel):
    budget_pkr: float = Field(..., ge=0)
    category: str = "unprotected"
    sanctioned_load_kw: float = Field(1.0, gt=0)


class AlternativesRequest(BaseModel):
    grid_marginal_rate_pkr: float = Field(..., ge=0)
    generator: dict = {}
    ups: dict = {}
    solar: dict = {}


class ForecastRequest(BaseModel):
    history: list[float] = Field(..., min_length=1,
                                 description="Past monthly units, oldest first")
    next_month: int | None = Field(None, ge=1, le=12)
    current_month: int | None = Field(None, ge=1, le=12)
    category: str = "unprotected"
    sanctioned_load_kw: float = Field(1.0, gt=0)
