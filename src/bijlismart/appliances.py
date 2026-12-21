"""Appliance catalogue and per-appliance monthly cost.

Appliance costs are priced at the household's *marginal* rate (the all-in
cost of one more unit at its current slab), not the average rate — because
switching an appliance off saves marginal units, and near a slab cliff
those units are the most expensive ones on the bill.
"""

from __future__ import annotations

from .models import ApplianceUsage

# Typical nameplate / average draw in watts. AC and fridge figures are
# average draw while running, not peak; inverter ACs draw less once the
# room is cool. Edit to match your own appliances.
APPLIANCE_CATALOGUE: dict[str, float] = {
    "led_bulb": 12,
    "tube_light": 20,
    "ceiling_fan": 75,
    "pedestal_fan": 60,
    "tv_led_43": 80,
    "router_modem": 10,
    "laptop_charger": 65,
    "fridge": 150,
    "deep_freezer": 200,
    "washing_machine": 500,
    "water_pump_1hp": 750,
    "microwave": 1200,
    "iron": 1000,
    "electric_geyser": 2000,
    "ac_inverter_1ton": 1100,
    "ac_inverter_1_5ton": 1500,
    "ac_non_inverter_1_5ton": 2200,
    "ups_charging": 250,
}


def catalogue() -> list[dict]:
    """Catalogue as a sorted list of {name, watts} dicts."""
    return [{"name": name, "watts": watts}
            for name, watts in sorted(APPLIANCE_CATALOGUE.items())]


def usage_from_catalogue(name: str, quantity: int = 1, hours_per_day: float = 1.0,
                         days_per_month: float = 30.0) -> ApplianceUsage:
    if name not in APPLIANCE_CATALOGUE:
        raise ValueError(
            f"unknown appliance {name!r}; known: {', '.join(sorted(APPLIANCE_CATALOGUE))}")
    return ApplianceUsage(name=name, watts=APPLIANCE_CATALOGUE[name],
                          quantity=quantity, hours_per_day=hours_per_day,
                          days_per_month=days_per_month)


def monthly_units(watts: float, quantity: int = 1, hours_per_day: float = 1.0,
                  days_per_month: float = 30.0) -> float:
    """kWh per month for a load: watts x qty x hours x days / 1000."""
    return ApplianceUsage("load", watts, quantity, hours_per_day,
                          days_per_month).monthly_units


def analyze_appliances(usages: list[ApplianceUsage],
                       marginal_rate_pkr: float) -> dict:
    """Rank appliances by monthly units and cost at the marginal rate."""
    if marginal_rate_pkr < 0:
        raise ValueError("marginal_rate_pkr must be >= 0")
    rows = []
    total_units = sum(u.monthly_units for u in usages)
    for usage in usages:
        units = usage.monthly_units
        rows.append({
            "name": usage.name,
            "watts": usage.watts,
            "quantity": usage.quantity,
            "hours_per_day": usage.hours_per_day,
            "days_per_month": usage.days_per_month,
            "monthly_units": round(units, 2),
            "monthly_cost_pkr": round(units * marginal_rate_pkr, 2),
            "share_pct": round(100.0 * units / total_units, 1) if total_units else 0.0,
            "cost_per_hour_pkr": round(
                usage.watts * usage.quantity / 1000.0 * marginal_rate_pkr, 2),
        })
    rows.sort(key=lambda r: r["monthly_units"], reverse=True)
    return {
        "marginal_rate_pkr": round(marginal_rate_pkr, 2),
        "total_monthly_units": round(total_units, 2),
        "total_monthly_cost_pkr": round(total_units * marginal_rate_pkr, 2),
        "appliances": rows,
        "top_consumer": rows[0]["name"] if rows else None,
    }
