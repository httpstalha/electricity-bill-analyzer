"""Next-month units/bill forecast from consumption history.

Deliberately simple and explainable: a moving average blended with a
least-squares trend, scaled by a seasonal factor for the target month
(Pakistani consumption peaks in the May–August AC season and dips in
winter). Seasonal factors are editable defaults, not fitted claims.
"""

from __future__ import annotations

import statistics

from .billing import calculate_bill
from .models import ConsumerCategory, Tariff
from .tariffs import default_tariff

# Relative consumption by calendar month (Jan..Dec), 1.0 = average month.
DEFAULT_SEASONAL_FACTORS: tuple[float, ...] = (
    0.72, 0.74, 0.88, 1.05, 1.28, 1.38, 1.35, 1.30, 1.18, 1.00, 0.82, 0.74,
)


def _validate_history(history: list[float]) -> list[float]:
    values = [float(v) for v in history]
    if not values:
        raise ValueError("history must contain at least one month")
    if any(v < 0 for v in values):
        raise ValueError("history units must be >= 0")
    return values


def moving_average(history: list[float], window: int = 3) -> float:
    values = _validate_history(history)
    if window < 1:
        raise ValueError("window must be >= 1")
    tail = values[-window:]
    return sum(tail) / len(tail)


def linear_trend(history: list[float]) -> tuple[float, float]:
    """Least-squares (slope per month, intercept) over month index 0..n-1."""
    values = _validate_history(history)
    n = len(values)
    if n == 1:
        return 0.0, values[0]
    mean_x = (n - 1) / 2.0
    mean_y = statistics.fmean(values)
    denom = sum((x - mean_x) ** 2 for x in range(n))
    slope = sum((x - mean_x) * (y - mean_y) for x, y in enumerate(values)) / denom
    return slope, mean_y - slope * mean_x


def seasonal_factor(month: int,
                    factors: tuple[float, ...] = DEFAULT_SEASONAL_FACTORS) -> float:
    if not 1 <= month <= 12:
        raise ValueError("month must be between 1 and 12")
    if len(factors) != 12 or any(f <= 0 for f in factors):
        raise ValueError("seasonal factors must be 12 positive numbers")
    return factors[month - 1]


def predict_next_units(history: list[float], next_month: int | None = None,
                       current_month: int | None = None,
                       factors: tuple[float, ...] = DEFAULT_SEASONAL_FACTORS) -> dict:
    """Predict next month's units.

    Base = 50/50 blend of the 3-month moving average and the trend
    projection. If both months are given, the base is rescaled by
    seasonal(next)/seasonal(current) so a June forecast after a mild
    April correctly jumps.
    """
    values = _validate_history(history)
    ma = moving_average(values, window=3)
    slope, intercept = linear_trend(values)
    trend_next = max(0.0, intercept + slope * len(values))
    base = 0.5 * ma + 0.5 * trend_next
    factor = 1.0
    if next_month is not None and current_month is not None:
        factor = seasonal_factor(next_month, factors) / seasonal_factor(current_month, factors)
    elif next_month is not None:
        seasonal_factor(next_month, factors)  # validate only
    predicted = max(0.0, base * factor)
    spread = statistics.pstdev(values) if len(values) > 1 else 0.15 * predicted
    return {
        "history_months": len(values),
        "moving_average_3m": round(ma, 2),
        "trend_slope_units_per_month": round(slope, 2),
        "trend_projection": round(trend_next, 2),
        "seasonal_factor_applied": round(factor, 3),
        "predicted_units": round(predicted, 2),
        "low_units": round(max(0.0, predicted - spread), 2),
        "high_units": round(predicted + spread, 2),
    }


def forecast_bill(history: list[float], next_month: int | None = None,
                  current_month: int | None = None,
                  category=ConsumerCategory.UNPROTECTED,
                  sanctioned_load_kw: float = 1.0,
                  tariff: Tariff | None = None) -> dict:
    """Predict next month's units and the corresponding bill (with range)."""
    tariff = tariff if tariff is not None else default_tariff(category)
    prediction = predict_next_units(history, next_month, current_month)

    def bill_at(units: float) -> float:
        return round(calculate_bill(
            units, tariff=tariff, sanctioned_load_kw=sanctioned_load_kw).total_pkr, 2)

    prediction.update({
        "category": tariff.category.value,
        "predicted_bill_pkr": bill_at(prediction["predicted_units"]),
        "low_bill_pkr": bill_at(prediction["low_units"]),
        "high_bill_pkr": bill_at(prediction["high_units"]),
    })
    return prediction
