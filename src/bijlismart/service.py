"""Service layer: one tested core behind CLI, API and Streamlit."""

from __future__ import annotations

from .alternatives import compare_alternatives
from .appliances import analyze_appliances, catalogue, usage_from_catalogue
from .billing import calculate_bill
from .export import bill_to_text, savings_to_text
from .forecast import forecast_bill
from .models import ApplianceUsage, ConsumerCategory
from .optimizer import max_units_for_budget, savings_plan
from .tariffs import DISCLAIMER, all_default_tariffs, default_tariff

SAMPLE_UNITS = 320.0
SAMPLE_APPLIANCES = [
    ("ac_inverter_1_5ton", 1, 8.0),
    ("ceiling_fan", 4, 14.0),
    ("fridge", 1, 12.0),
    ("led_bulb", 8, 6.0),
    ("water_pump_1hp", 1, 1.0),
    ("tv_led_43", 1, 5.0),
    ("washing_machine", 1, 1.0),
]


def sample_usages() -> list[ApplianceUsage]:
    return [usage_from_catalogue(name, qty, hours)
            for name, qty, hours in SAMPLE_APPLIANCES]


def estimate_bill(units: float, category: str = "unprotected",
                  sanctioned_load_kw: float = 1.0,
                  fpa_pkr_per_unit: float | None = None) -> dict:
    tariff = default_tariff(category)
    if fpa_pkr_per_unit is not None:
        tariff.fpa_pkr_per_unit = fpa_pkr_per_unit
    bill = calculate_bill(units, tariff=tariff, sanctioned_load_kw=sanctioned_load_kw)
    result = bill.as_dict()
    result["disclaimer"] = DISCLAIMER
    return result


def full_analysis(units: float, category: str = "unprotected",
                   sanctioned_load_kw: float = 1.0,
                   usages: list[ApplianceUsage] | None = None,
                   budget_pkr: float | None = None,
                   history: list[float] | None = None,
                   next_month: int | None = None,
                   current_month: int | None = None) -> dict:
    """Bill + savings + alternatives (+ optional budget/forecast) in one call."""
    tariff = default_tariff(category)
    bill = calculate_bill(units, tariff=tariff, sanctioned_load_kw=sanctioned_load_kw)
    result = {
        "bill": bill.as_dict(),
        "savings": savings_plan(units, tariff=tariff,
                                sanctioned_load_kw=sanctioned_load_kw,
                                usages=usages),
        "alternatives": compare_alternatives(bill.marginal_rate_pkr),
        "disclaimer": DISCLAIMER,
    }
    if usages:
        result["appliances"] = analyze_appliances(usages, bill.marginal_rate_pkr)
    if budget_pkr is not None:
        result["budget"] = max_units_for_budget(
            budget_pkr, tariff=tariff, sanctioned_load_kw=sanctioned_load_kw)
    if history:
        result["forecast"] = forecast_bill(
            history, next_month=next_month, current_month=current_month,
            tariff=tariff, sanctioned_load_kw=sanctioned_load_kw)
    return result


def demo_report() -> str:
    """Text demo used by the CLI: a 320-unit unprotected household."""
    tariff = default_tariff(ConsumerCategory.UNPROTECTED)
    bill = calculate_bill(SAMPLE_UNITS, tariff=tariff, sanctioned_load_kw=2.0)
    plan = savings_plan(SAMPLE_UNITS, tariff=tariff, sanctioned_load_kw=2.0,
                        usages=sample_usages())
    analysis = analyze_appliances(sample_usages(), bill.marginal_rate_pkr)
    lines = [bill_to_text(bill), "", savings_to_text(plan), "",
             f"Appliance estimate totals {analysis['total_monthly_units']:g} "
             f"units/month; top consumer: {analysis['top_consumer']}."]
    return "\n".join(lines)


def tariffs_payload() -> dict:
    return {"disclaimer": DISCLAIMER, "tariffs": all_default_tariffs()}


def catalogue_payload() -> dict:
    return {"appliances": catalogue()}
