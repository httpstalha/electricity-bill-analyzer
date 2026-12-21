"""FastAPI application for BijliSmart."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from . import __version__
from .alternatives import compare_alternatives
from .appliances import analyze_appliances, usage_from_catalogue
from .billing import calculate_bill
from .config import Settings
from .forecast import forecast_bill
from .models import ApplianceUsage
from .optimizer import max_units_for_budget, savings_plan
from .schemas import (
    AlternativesRequest,
    ApplianceItem,
    ApplianceRequest,
    BillRequest,
    BudgetRequest,
    ForecastRequest,
    SavingsRequest,
)
from .service import catalogue_payload, estimate_bill, tariffs_payload
from .tariffs import DISCLAIMER, default_tariff

settings = Settings.from_env()
app = FastAPI(
    title=settings.project_name,
    version=__version__,
    description=("Explain a Pakistani electricity bill line by line: slab "
                 "tariffs, the slab cliff, FPA, taxes, appliance costs, "
                 "savings, generator/UPS/solar comparison and forecasting. "
                 + DISCLAIMER),
)


def _usages(items: list[ApplianceItem]) -> list[ApplianceUsage]:
    usages = []
    for item in items:
        if item.watts is None:
            usages.append(usage_from_catalogue(
                item.name, item.quantity, item.hours_per_day, item.days_per_month))
        else:
            usages.append(ApplianceUsage(
                item.name, item.watts, item.quantity,
                item.hours_per_day, item.days_per_month))
    return usages


@app.get("/")
def root() -> dict:
    return {"service": settings.project_name, "version": __version__,
            "currency": settings.currency, "disclaimer": DISCLAIMER,
            "docs": "/docs"}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/tariffs")
def tariffs() -> dict:
    return tariffs_payload()


@app.get("/appliances/catalogue")
def appliance_catalogue() -> dict:
    return catalogue_payload()


@app.post("/bill")
def bill(request: BillRequest) -> dict:
    try:
        return estimate_bill(request.units, request.category,
                             request.sanctioned_load_kw,
                             request.fpa_pkr_per_unit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/appliances/analyze")
def appliances_analyze(request: ApplianceRequest) -> dict:
    try:
        tariff = default_tariff(request.category)
        current = calculate_bill(request.units, tariff=tariff,
                                 sanctioned_load_kw=request.sanctioned_load_kw)
        return analyze_appliances(_usages(request.appliances),
                                  current.marginal_rate_pkr)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/savings")
def savings(request: SavingsRequest) -> dict:
    try:
        tariff = default_tariff(request.category)
        if request.fpa_pkr_per_unit is not None:
            tariff.fpa_pkr_per_unit = request.fpa_pkr_per_unit
        return savings_plan(request.units, tariff=tariff,
                            sanctioned_load_kw=request.sanctioned_load_kw,
                            usages=_usages(request.appliances) or None)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/budget")
def budget(request: BudgetRequest) -> dict:
    try:
        return max_units_for_budget(request.budget_pkr, request.category,
                                    request.sanctioned_load_kw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/alternatives")
def alternatives(request: AlternativesRequest) -> dict:
    try:
        return compare_alternatives(
            request.grid_marginal_rate_pkr,
            generator=request.generator, ups=request.ups, solar=request.solar)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/forecast")
def forecast(request: ForecastRequest) -> dict:
    try:
        return forecast_bill(request.history, request.next_month,
                             request.current_month, request.category,
                             request.sanctioned_load_kw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
