import pytest

from bijlismart.appliances import (
    analyze_appliances,
    catalogue,
    monthly_units,
    usage_from_catalogue,
)
from bijlismart.billing import calculate_bill
from bijlismart.optimizer import (
    appliance_reductions,
    cliff_avoidance,
    cut_scenarios,
    max_units_for_budget,
    savings_plan,
)


def test_catalogue_sorted_and_positive():
    rows = catalogue()
    assert rows == sorted(rows, key=lambda r: r["name"])
    assert all(r["watts"] > 0 for r in rows)
    assert any(r["name"] == "ac_inverter_1_5ton" for r in rows)


def test_usage_from_catalogue():
    usage = usage_from_catalogue("ceiling_fan", quantity=2, hours_per_day=10)
    assert usage.watts == 75
    assert usage.monthly_units == pytest.approx(45.0)


def test_usage_from_catalogue_unknown():
    with pytest.raises(ValueError):
        usage_from_catalogue("jacuzzi")


def test_monthly_units_formula():
    assert monthly_units(1000, 1, 1, 30) == pytest.approx(30.0)
    assert monthly_units(100, 2, 5, 30) == pytest.approx(30.0)


def test_analyze_ranking_and_shares(usages):
    analysis = analyze_appliances(usages, 40.0)
    units = [r["monthly_units"] for r in analysis["appliances"]]
    assert units == sorted(units, reverse=True)
    assert analysis["top_consumer"] == "ac_inverter_1_5ton"
    assert sum(r["share_pct"] for r in analysis["appliances"]) == pytest.approx(
        100.0, abs=0.5)
    assert analysis["total_monthly_cost_pkr"] == pytest.approx(
        analysis["total_monthly_units"] * 40.0, abs=0.1)


def test_analyze_empty():
    analysis = analyze_appliances([], 40.0)
    assert analysis["total_monthly_units"] == 0
    assert analysis["top_consumer"] is None


def test_analyze_negative_rate_rejected(usages):
    with pytest.raises(ValueError):
        analyze_appliances(usages, -1)


def test_cliff_avoidance_just_above_threshold():
    advice = cliff_avoidance(210, "unprotected", 1.0)
    assert advice is not None
    assert advice["threshold_units"] == 200
    assert advice["units_to_cut"] == pytest.approx(10)
    assert advice["saving_pkr"] > 1000
    assert advice["saving_pct"] > 5


def test_cliff_avoidance_none_when_far_above():
    assert cliff_avoidance(280, "unprotected", 1.0) is None


def test_cliff_avoidance_none_for_progressive():
    assert cliff_avoidance(210, "protected", 1.0) is None


def test_cliff_avoidance_none_below_first_threshold():
    assert cliff_avoidance(90, "unprotected", 1.0) is None


def test_cut_scenarios():
    rows = cut_scenarios(320, "unprotected", 2.0)
    assert [r["cut_pct"] for r in rows] == [5, 10, 20]
    savings = [r["saving_pkr"] for r in rows]
    assert savings == sorted(savings)
    assert all(s > 0 for s in savings)


def test_cut_scenarios_invalid_pct():
    with pytest.raises(ValueError):
        cut_scenarios(320, "unprotected", 1.0, percentages=(0,))
    with pytest.raises(ValueError):
        cut_scenarios(320, "unprotected", 1.0, percentages=(100,))


def test_max_units_for_budget():
    result = max_units_for_budget(10000, "unprotected", 1.0)
    assert result["bill_at_max_pkr"] <= 10000
    assert result["next_unit_bill_pkr"] > 10000
    assert calculate_bill(result["max_units"], "unprotected", 1.0).total_pkr <= 10000


def test_max_units_for_tiny_budget():
    result = max_units_for_budget(10, "unprotected", 1.0)
    assert result["max_units"] == 0
    assert "Fixed charges" in result["note"]


def test_max_units_negative_budget_rejected():
    with pytest.raises(ValueError):
        max_units_for_budget(-100, "unprotected", 1.0)


def test_budget_monotonic():
    small = max_units_for_budget(5000, "unprotected", 1.0)["max_units"]
    big = max_units_for_budget(30000, "unprotected", 1.0)["max_units"]
    assert big > small


def test_appliance_reductions(usages):
    rows = appliance_reductions(usages, 40.0, hours_cut=1.0)
    assert rows[0]["name"] == "ac_inverter_1_5ton"
    assert all(r["saving_pkr"] > 0 for r in rows)
    savings = [r["saving_pkr"] for r in rows]
    assert savings == sorted(savings, reverse=True)


def test_appliance_reductions_invalid_hours(usages):
    with pytest.raises(ValueError):
        appliance_reductions(usages, 40.0, hours_cut=0)


def test_savings_plan_structure(usages):
    plan = savings_plan(210, "unprotected", 1.0, usages=usages)
    assert plan["cliff_avoidance"] is not None
    assert len(plan["cut_scenarios"]) == 3
    assert "appliance_ranking" in plan
    assert "one_hour_less_per_day" in plan
    assert plan["marginal_rate_pkr"] > plan["effective_rate_pkr"] * 0.8


def test_savings_plan_without_usages():
    plan = savings_plan(150, "protected", 1.0)
    assert "appliance_ranking" not in plan
    assert plan["cliff_avoidance"] is None
