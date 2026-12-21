"""Concrete savings advice: slab-cliff avoidance, cuts, budget targeting."""

from __future__ import annotations

from .appliances import analyze_appliances
from .billing import calculate_bill
from .models import ApplianceUsage, ConsumerCategory, SlabMode, Tariff
from .tariffs import default_tariff


def _resolve(category, tariff) -> Tariff:
    return tariff if tariff is not None else default_tariff(category)


def cliff_avoidance(units: float, category=ConsumerCategory.UNPROTECTED,
                    sanctioned_load_kw: float = 1.0,
                    tariff: Tariff | None = None) -> dict | None:
    """If consumption sits just above a WHOLE-mode threshold, price the drop.

    Returns None when there is no cliff worth avoiding (progressive tariff,
    or consumption not within 15% above a threshold).
    """
    tariff = _resolve(category, tariff)
    if tariff.mode is not SlabMode.WHOLE:
        return None
    below = [t for t in tariff.thresholds if units > t]
    if not below:
        return None
    threshold = max(below)
    excess = units - threshold
    if excess > max(30.0, 0.15 * threshold):
        return None
    now = calculate_bill(units, tariff=tariff, sanctioned_load_kw=sanctioned_load_kw)
    dropped = calculate_bill(threshold, tariff=tariff,
                             sanctioned_load_kw=sanctioned_load_kw)
    saved = now.total_pkr - dropped.total_pkr
    return {
        "threshold_units": threshold,
        "current_units": units,
        "units_to_cut": round(excess, 2),
        "current_bill_pkr": round(now.total_pkr, 2),
        "bill_at_threshold_pkr": round(dropped.total_pkr, 2),
        "saving_pkr": round(saved, 2),
        "saving_pct": round(100.0 * saved / now.total_pkr, 1) if now.total_pkr else 0.0,
        "advice": (
            f"Cut {excess:g} units to get back to {threshold:g} units: every "
            f"unit is then re-priced at the lower slab rate, saving about "
            f"PKR {saved:,.0f} this month."
        ),
    }


def cut_scenarios(units: float, category=ConsumerCategory.UNPROTECTED,
                  sanctioned_load_kw: float = 1.0,
                  tariff: Tariff | None = None,
                  percentages: tuple[float, ...] = (5, 10, 20)) -> list[dict]:
    """Bill after cutting consumption by each percentage."""
    tariff = _resolve(category, tariff)
    now = calculate_bill(units, tariff=tariff, sanctioned_load_kw=sanctioned_load_kw)
    rows = []
    for pct in percentages:
        if not 0 < pct < 100:
            raise ValueError("cut percentages must be between 0 and 100")
        reduced_units = units * (1 - pct / 100.0)
        reduced = calculate_bill(reduced_units, tariff=tariff,
                                 sanctioned_load_kw=sanctioned_load_kw)
        rows.append({
            "cut_pct": pct,
            "units": round(reduced_units, 2),
            "bill_pkr": round(reduced.total_pkr, 2),
            "saving_pkr": round(now.total_pkr - reduced.total_pkr, 2),
        })
    return rows


def max_units_for_budget(budget_pkr: float,
                         category=ConsumerCategory.UNPROTECTED,
                         sanctioned_load_kw: float = 1.0,
                         tariff: Tariff | None = None,
                         upper_units: float = 5000.0) -> dict:
    """Largest whole-unit consumption whose estimated bill fits the budget.

    The bill is monotonically increasing in units, so binary search works
    even across slab cliffs.
    """
    if budget_pkr < 0:
        raise ValueError("budget_pkr must be >= 0")
    tariff = _resolve(category, tariff)

    def total(u: float) -> float:
        return calculate_bill(u, tariff=tariff,
                              sanctioned_load_kw=sanctioned_load_kw).total_pkr

    if total(0) > budget_pkr:
        return {"budget_pkr": budget_pkr, "max_units": 0,
                "bill_at_max_pkr": round(total(0), 2),
                "note": "Fixed charges alone exceed this budget."}
    lo, hi = 0, int(upper_units)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if total(mid) <= budget_pkr:
            lo = mid
        else:
            hi = mid - 1
    return {"budget_pkr": budget_pkr, "max_units": lo,
            "bill_at_max_pkr": round(total(lo), 2),
            "next_unit_bill_pkr": round(total(lo + 1), 2)}


def appliance_reductions(usages: list[ApplianceUsage], marginal_rate_pkr: float,
                         hours_cut: float = 1.0) -> list[dict]:
    """Saving from running each appliance ``hours_cut`` fewer hours/day."""
    if hours_cut <= 0:
        raise ValueError("hours_cut must be > 0")
    analysis = analyze_appliances(usages, marginal_rate_pkr)
    rows = []
    for row in analysis["appliances"]:
        cut = min(hours_cut, row["hours_per_day"])
        units_saved = (row["watts"] * row["quantity"] * cut
                       * row["days_per_month"] / 1000.0)
        rows.append({
            "name": row["name"],
            "hours_cut_per_day": cut,
            "units_saved": round(units_saved, 2),
            "saving_pkr": round(units_saved * marginal_rate_pkr, 2),
        })
    rows.sort(key=lambda r: r["saving_pkr"], reverse=True)
    return rows


def savings_plan(units: float, category=ConsumerCategory.UNPROTECTED,
                 sanctioned_load_kw: float = 1.0,
                 tariff: Tariff | None = None,
                 usages: list[ApplianceUsage] | None = None) -> dict:
    """Full savings report for a household at ``units`` consumption."""
    tariff = _resolve(category, tariff)
    bill = calculate_bill(units, tariff=tariff, sanctioned_load_kw=sanctioned_load_kw)
    plan = {
        "units": units,
        "category": tariff.category.value,
        "current_bill_pkr": round(bill.total_pkr, 2),
        "effective_rate_pkr": round(bill.effective_rate_pkr, 2),
        "marginal_rate_pkr": round(bill.marginal_rate_pkr, 2),
        "cliff_avoidance": cliff_avoidance(units, tariff=tariff,
                                           sanctioned_load_kw=sanctioned_load_kw),
        "cut_scenarios": cut_scenarios(units, tariff=tariff,
                                       sanctioned_load_kw=sanctioned_load_kw),
        "warnings": bill.warnings,
    }
    if usages:
        plan["appliance_ranking"] = analyze_appliances(usages, bill.marginal_rate_pkr)
        plan["one_hour_less_per_day"] = appliance_reductions(
            usages, bill.marginal_rate_pkr)
    return plan
