"""Grid vs generator vs UPS vs solar: honest cost per unit (PKR/kWh).

The comparison that matters is against the household's *marginal* grid
rate. A UPS charged from the grid can never beat the grid on cost — it
buys backup during load-shedding, and this module says so plainly instead
of pretending otherwise. Solar is amortised over its lifetime generation.
"""

from __future__ import annotations


def generator_cost_per_unit(fuel_price_pkr_per_litre: float = 280.0,
                            litres_per_hour: float = 1.0,
                            load_kw: float = 2.0,
                            maintenance_pkr_per_hour: float = 50.0) -> dict:
    """Petrol/diesel generator running cost per unit generated."""
    if fuel_price_pkr_per_litre < 0 or litres_per_hour <= 0:
        raise ValueError("fuel price must be >= 0 and litres_per_hour > 0")
    if load_kw <= 0:
        raise ValueError("load_kw must be > 0")
    if maintenance_pkr_per_hour < 0:
        raise ValueError("maintenance_pkr_per_hour must be >= 0")
    hourly = fuel_price_pkr_per_litre * litres_per_hour + maintenance_pkr_per_hour
    return {
        "source": "generator",
        "cost_per_unit_pkr": round(hourly / load_kw, 2),
        "hourly_cost_pkr": round(hourly, 2),
        "assumptions": {
            "fuel_price_pkr_per_litre": fuel_price_pkr_per_litre,
            "litres_per_hour": litres_per_hour,
            "load_kw": load_kw,
            "maintenance_pkr_per_hour": maintenance_pkr_per_hour,
        },
    }


def ups_cost_per_unit(grid_rate_pkr: float, battery_cost_pkr: float = 60000.0,
                      battery_capacity_kwh: float = 2.4,
                      lifetime_cycles: float = 800.0,
                      round_trip_efficiency: float = 0.80) -> dict:
    """UPS/inverter cost per delivered unit, charged from the grid.

    Delivered energy costs grid_rate / efficiency (charging losses) plus
    battery wear: battery price spread over lifetime delivered kWh.
    """
    if grid_rate_pkr < 0 or battery_cost_pkr < 0:
        raise ValueError("rates and battery cost must be >= 0")
    if battery_capacity_kwh <= 0 or lifetime_cycles <= 0:
        raise ValueError("battery capacity and cycles must be > 0")
    if not 0 < round_trip_efficiency <= 1:
        raise ValueError("round_trip_efficiency must be in (0, 1]")
    wear = battery_cost_pkr / (battery_capacity_kwh * lifetime_cycles)
    charging = grid_rate_pkr / round_trip_efficiency
    return {
        "source": "ups_grid_charged",
        "cost_per_unit_pkr": round(charging + wear, 2),
        "charging_cost_pkr": round(charging, 2),
        "battery_wear_pkr": round(wear, 2),
        "note": ("A grid-charged UPS buys backup during load-shedding; it "
                 "cannot be cheaper per unit than the grid itself."),
        "assumptions": {
            "grid_rate_pkr": grid_rate_pkr,
            "battery_cost_pkr": battery_cost_pkr,
            "battery_capacity_kwh": battery_capacity_kwh,
            "lifetime_cycles": lifetime_cycles,
            "round_trip_efficiency": round_trip_efficiency,
        },
    }


def solar_cost_per_unit(system_cost_pkr: float = 900000.0,
                        capacity_kw: float = 5.0,
                        units_per_kw_month: float = 120.0,
                        lifetime_years: float = 20.0,
                        maintenance_pkr_per_year: float = 15000.0,
                        degradation_pct_per_year: float = 0.7) -> dict:
    """Amortised solar cost per unit over the system lifetime."""
    if system_cost_pkr < 0 or maintenance_pkr_per_year < 0:
        raise ValueError("costs must be >= 0")
    if capacity_kw <= 0 or units_per_kw_month <= 0 or lifetime_years <= 0:
        raise ValueError("capacity, generation and lifetime must be > 0")
    if not 0 <= degradation_pct_per_year < 100:
        raise ValueError("degradation_pct_per_year must be in [0, 100)")
    monthly_units = capacity_kw * units_per_kw_month
    lifetime_units = 0.0
    for year in range(int(lifetime_years)):
        factor = (1 - degradation_pct_per_year / 100.0) ** year
        lifetime_units += monthly_units * 12 * factor
    lifetime_cost = system_cost_pkr + maintenance_pkr_per_year * lifetime_years
    return {
        "source": "solar",
        "cost_per_unit_pkr": round(lifetime_cost / lifetime_units, 2),
        "monthly_generation_units": round(monthly_units, 1),
        "lifetime_generation_units": round(lifetime_units, 1),
        "lifetime_cost_pkr": round(lifetime_cost, 2),
        "assumptions": {
            "system_cost_pkr": system_cost_pkr,
            "capacity_kw": capacity_kw,
            "units_per_kw_month": units_per_kw_month,
            "lifetime_years": lifetime_years,
            "maintenance_pkr_per_year": maintenance_pkr_per_year,
            "degradation_pct_per_year": degradation_pct_per_year,
        },
    }


def solar_break_even_months(system_cost_pkr: float, monthly_units_offset: float,
                            grid_marginal_rate_pkr: float,
                            maintenance_pkr_per_year: float = 15000.0) -> float | None:
    """Months until solar savings repay the system cost (None if never)."""
    if system_cost_pkr < 0 or monthly_units_offset < 0 or grid_marginal_rate_pkr < 0:
        raise ValueError("inputs must be >= 0")
    monthly_saving = (monthly_units_offset * grid_marginal_rate_pkr
                      - maintenance_pkr_per_year / 12.0)
    if monthly_saving <= 0:
        return None
    return round(system_cost_pkr / monthly_saving, 1)


def compare_alternatives(grid_marginal_rate_pkr: float, **overrides) -> dict:
    """Rank grid / generator / UPS / solar by cost per unit."""
    if grid_marginal_rate_pkr < 0:
        raise ValueError("grid_marginal_rate_pkr must be >= 0")
    gen = generator_cost_per_unit(**overrides.get("generator", {}))
    ups = ups_cost_per_unit(grid_marginal_rate_pkr, **overrides.get("ups", {}))
    solar = solar_cost_per_unit(**overrides.get("solar", {}))
    rows = [
        {"source": "grid_marginal", "cost_per_unit_pkr": round(grid_marginal_rate_pkr, 2)},
        {"source": gen["source"], "cost_per_unit_pkr": gen["cost_per_unit_pkr"]},
        {"source": ups["source"], "cost_per_unit_pkr": ups["cost_per_unit_pkr"]},
        {"source": solar["source"], "cost_per_unit_pkr": solar["cost_per_unit_pkr"]},
    ]
    rows.sort(key=lambda r: r["cost_per_unit_pkr"])
    solar_cfg = solar["assumptions"]
    break_even = solar_break_even_months(
        solar_cfg["system_cost_pkr"], solar["monthly_generation_units"],
        grid_marginal_rate_pkr, solar_cfg["maintenance_pkr_per_year"])
    return {
        "grid_marginal_rate_pkr": round(grid_marginal_rate_pkr, 2),
        "ranking_cheapest_first": rows,
        "generator": gen,
        "ups": ups,
        "solar": solar,
        "solar_break_even_months": break_even,
        "solar_break_even_years": (None if break_even is None
                                   else round(break_even / 12.0, 2)),
    }
