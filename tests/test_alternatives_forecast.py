import pytest

from bijlismart.alternatives import (
    compare_alternatives,
    generator_cost_per_unit,
    solar_break_even_months,
    solar_cost_per_unit,
    ups_cost_per_unit,
)
from bijlismart.forecast import (
    forecast_bill,
    linear_trend,
    moving_average,
    predict_next_units,
    seasonal_factor,
)


def test_generator_cost():
    result = generator_cost_per_unit(280, 1.0, 2.0, 50)
    assert result["hourly_cost_pkr"] == pytest.approx(330)
    assert result["cost_per_unit_pkr"] == pytest.approx(165)


def test_generator_heavier_load_cheaper_per_unit():
    light = generator_cost_per_unit(load_kw=1.0)["cost_per_unit_pkr"]
    heavy = generator_cost_per_unit(load_kw=3.0)["cost_per_unit_pkr"]
    assert heavy < light


def test_generator_validation():
    with pytest.raises(ValueError):
        generator_cost_per_unit(load_kw=0)
    with pytest.raises(ValueError):
        generator_cost_per_unit(litres_per_hour=0)


def test_ups_costlier_than_grid():
    result = ups_cost_per_unit(40.0)
    assert result["cost_per_unit_pkr"] > 40.0
    assert "backup" in result["note"]


def test_ups_components():
    result = ups_cost_per_unit(40.0, battery_cost_pkr=48000,
                               battery_capacity_kwh=2.0, lifetime_cycles=800,
                               round_trip_efficiency=0.8)
    assert result["charging_cost_pkr"] == pytest.approx(50.0)
    assert result["battery_wear_pkr"] == pytest.approx(30.0)
    assert result["cost_per_unit_pkr"] == pytest.approx(80.0)


def test_ups_validation():
    with pytest.raises(ValueError):
        ups_cost_per_unit(40.0, round_trip_efficiency=1.5)
    with pytest.raises(ValueError):
        ups_cost_per_unit(40.0, battery_capacity_kwh=0)


def test_solar_cost_per_unit_reasonable():
    result = solar_cost_per_unit()
    assert result["monthly_generation_units"] == pytest.approx(600)
    assert 5 < result["cost_per_unit_pkr"] < 40
    assert result["lifetime_generation_units"] > 100_000


def test_solar_degradation_reduces_generation():
    plain = solar_cost_per_unit(degradation_pct_per_year=0)
    degraded = solar_cost_per_unit(degradation_pct_per_year=2.0)
    assert degraded["lifetime_generation_units"] < plain["lifetime_generation_units"]
    assert degraded["cost_per_unit_pkr"] > plain["cost_per_unit_pkr"]


def test_solar_validation():
    with pytest.raises(ValueError):
        solar_cost_per_unit(capacity_kw=0)
    with pytest.raises(ValueError):
        solar_cost_per_unit(degradation_pct_per_year=100)


def test_solar_break_even():
    months = solar_break_even_months(900000, 600, 45.0, 15000)
    assert months is not None and 24 < months < 60


def test_solar_break_even_never():
    assert solar_break_even_months(900000, 10, 20.0, 15000) is None


def test_compare_alternatives_ranking():
    result = compare_alternatives(45.0)
    costs = [r["cost_per_unit_pkr"] for r in result["ranking_cheapest_first"]]
    assert costs == sorted(costs)
    sources = {r["source"] for r in result["ranking_cheapest_first"]}
    assert sources == {"grid_marginal", "generator", "ups_grid_charged", "solar"}
    # Generator is by far the most expensive way to make a unit.
    assert result["ranking_cheapest_first"][-1]["source"] == "generator"
    assert result["solar_break_even_months"] is not None


def test_moving_average():
    assert moving_average([100, 200, 300, 400], window=3) == pytest.approx(300)
    assert moving_average([100], window=3) == pytest.approx(100)


def test_moving_average_validation():
    with pytest.raises(ValueError):
        moving_average([])
    with pytest.raises(ValueError):
        moving_average([100], window=0)


def test_linear_trend_rising():
    slope, intercept = linear_trend([100, 150, 200, 250])
    assert slope == pytest.approx(50)
    assert intercept == pytest.approx(100)


def test_linear_trend_single_point():
    slope, intercept = linear_trend([123])
    assert slope == 0
    assert intercept == 123


def test_seasonal_factor_summer_peak():
    assert seasonal_factor(6) > seasonal_factor(1)
    with pytest.raises(ValueError):
        seasonal_factor(13)


def test_predict_next_units_rising_history():
    result = predict_next_units([180, 210, 260, 320, 380, 410])
    assert result["predicted_units"] > 410
    assert result["low_units"] < result["predicted_units"] < result["high_units"]


def test_predict_seasonal_jump():
    plain = predict_next_units([200, 210, 220])["predicted_units"]
    summer = predict_next_units([200, 210, 220], next_month=6,
                                current_month=4)["predicted_units"]
    assert summer > plain


def test_predict_validation():
    with pytest.raises(ValueError):
        predict_next_units([])
    with pytest.raises(ValueError):
        predict_next_units([100, -5])


def test_forecast_bill():
    result = forecast_bill([180, 210, 260, 320], category="unprotected",
                           sanctioned_load_kw=2.0)
    assert result["predicted_bill_pkr"] > 0
    assert result["low_bill_pkr"] <= result["predicted_bill_pkr"] <= result["high_bill_pkr"]
    assert result["category"] == "unprotected"
