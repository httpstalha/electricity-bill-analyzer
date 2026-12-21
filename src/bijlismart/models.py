"""Core data models for BijliSmart.

All money is in PKR and one "unit" is one kWh, matching how Pakistani
electricity bills are written. Tariff numbers shipped with this project are
clearly-labelled *illustrative, editable defaults* — they are NOT claimed
to be current official NEPRA/DISCO rates. Update them from your own bill
or the latest tariff notification before relying on an estimate.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum


class ConsumerCategory(str, Enum):
    """DISCO consumer categories modelled by BijliSmart."""

    PROTECTED = "protected"      # residential, low-consumption (lifeline-style)
    UNPROTECTED = "unprotected"  # residential, regular
    COMMERCIAL = "commercial"    # shops / small businesses

    @classmethod
    def parse(cls, value: str) -> "ConsumerCategory":
        try:
            return cls(value.strip().lower())
        except ValueError as exc:
            valid = ", ".join(c.value for c in cls)
            raise ValueError(f"unknown category {value!r}; expected one of: {valid}") from exc


class SlabMode(str, Enum):
    """How slab rates are applied to consumption.

    PROGRESSIVE: each block of units is priced at its own slab rate
    (e.g. first 100 units cheap, next 100 dearer).
    WHOLE: the slab your *total* consumption falls into re-prices **all**
    units at that slab's rate. This is what creates the famous "slab
    cliff": unit 201 can make the whole bill jump far more than one
    unit's worth of electricity.
    """

    PROGRESSIVE = "progressive"
    WHOLE = "whole"


@dataclass(frozen=True)
class Slab:
    """One tariff slab: units up to ``upper_units`` priced at ``rate_pkr``.

    ``upper_units=None`` means "and above" (the final, open-ended slab).
    """

    upper_units: float | None
    rate_pkr: float

    def __post_init__(self) -> None:
        if self.rate_pkr < 0:
            raise ValueError("slab rate_pkr must be >= 0")
        if self.upper_units is not None and self.upper_units <= 0:
            raise ValueError("slab upper_units must be > 0 or None")

    @property
    def label(self) -> str:
        if self.upper_units is None:
            return "above previous slab"
        return f"up to {self.upper_units:g} units"


@dataclass
class Tariff:
    """An editable tariff table for one consumer category.

    Every number here is a default the user can (and should) replace with
    the values printed on their own DISCO bill / latest notification.
    """

    category: ConsumerCategory
    slabs: tuple[Slab, ...]
    mode: SlabMode = SlabMode.WHOLE
    fixed_charge_pkr_per_kw: float = 0.0   # monthly, per kW sanctioned load
    meter_rent_pkr: float = 0.0            # monthly flat
    ptv_fee_pkr: float = 0.0               # monthly flat (TV licence fee line)
    gst_pct: float = 18.0                  # % on taxable subtotal
    electricity_duty_pct: float = 0.0      # % on energy charge
    fpa_pkr_per_unit: float = 0.0          # fuel price adjustment (can be < 0)
    surcharge_pkr_per_unit: float = 0.0    # e.g. financing-cost surcharge
    note: str = "Illustrative editable default — update from your DISCO bill."

    def __post_init__(self) -> None:
        if not self.slabs:
            raise ValueError("tariff needs at least one slab")
        bounds = [s.upper_units for s in self.slabs]
        if bounds[-1] is not None:
            raise ValueError("last slab must be open-ended (upper_units=None)")
        finite = [b for b in bounds if b is not None]
        if finite != sorted(finite) or len(set(finite)) != len(finite):
            raise ValueError("slab upper bounds must be strictly increasing")
        for name in ("fixed_charge_pkr_per_kw", "meter_rent_pkr", "ptv_fee_pkr",
                     "gst_pct", "electricity_duty_pct", "surcharge_pkr_per_unit"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be >= 0")

    @property
    def thresholds(self) -> list[float]:
        """Finite slab boundaries — the points where cliffs can occur."""
        return [s.upper_units for s in self.slabs if s.upper_units is not None]

    def slab_index_for(self, units: float) -> int:
        for i, slab in enumerate(self.slabs):
            if slab.upper_units is None or units <= slab.upper_units:
                return i
        return len(self.slabs) - 1  # pragma: no cover - unreachable

    def rate_for_total(self, units: float) -> float:
        """Slab rate that applies to a given total consumption."""
        return self.slabs[self.slab_index_for(units)].rate_pkr

    def as_dict(self) -> dict:
        data = asdict(self)
        data["category"] = self.category.value
        data["mode"] = self.mode.value
        return data


@dataclass
class BillLine:
    """One explained line of a bill."""

    name: str
    amount_pkr: float
    detail: str = ""

    def as_dict(self) -> dict:
        return {"name": self.name, "amount_pkr": round(self.amount_pkr, 2),
                "detail": self.detail}


@dataclass
class BillBreakdown:
    """A fully explained estimated bill."""

    units: float
    category: ConsumerCategory
    sanctioned_load_kw: float
    lines: list[BillLine] = field(default_factory=list)
    energy_charge_pkr: float = 0.0
    fixed_charge_pkr: float = 0.0
    taxes_pkr: float = 0.0
    total_pkr: float = 0.0
    slab_rate_pkr: float = 0.0        # rate of the slab the total falls in
    effective_rate_pkr: float = 0.0   # total / units (all-in cost per unit)
    marginal_rate_pkr: float = 0.0    # cost of ONE more unit, all-in
    next_threshold_units: float | None = None
    units_to_next_threshold: float | None = None
    cliff_cost_pkr: float | None = None  # extra cost of crossing next threshold
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "units": self.units,
            "category": self.category.value,
            "sanctioned_load_kw": self.sanctioned_load_kw,
            "lines": [line.as_dict() for line in self.lines],
            "energy_charge_pkr": round(self.energy_charge_pkr, 2),
            "fixed_charge_pkr": round(self.fixed_charge_pkr, 2),
            "taxes_pkr": round(self.taxes_pkr, 2),
            "total_pkr": round(self.total_pkr, 2),
            "slab_rate_pkr": round(self.slab_rate_pkr, 2),
            "effective_rate_pkr": round(self.effective_rate_pkr, 2),
            "marginal_rate_pkr": round(self.marginal_rate_pkr, 2),
            "next_threshold_units": self.next_threshold_units,
            "units_to_next_threshold": self.units_to_next_threshold,
            "cliff_cost_pkr": (None if self.cliff_cost_pkr is None
                               else round(self.cliff_cost_pkr, 2)),
            "warnings": list(self.warnings),
        }


@dataclass
class ApplianceUsage:
    """How one appliance type is used in a month."""

    name: str
    watts: float
    quantity: int = 1
    hours_per_day: float = 1.0
    days_per_month: float = 30.0

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("appliance name must not be empty")
        if self.watts <= 0:
            raise ValueError("watts must be > 0")
        if self.quantity < 1:
            raise ValueError("quantity must be >= 1")
        if not 0 <= self.hours_per_day <= 24:
            raise ValueError("hours_per_day must be between 0 and 24")
        if not 0 < self.days_per_month <= 31:
            raise ValueError("days_per_month must be between 1 and 31")

    @property
    def monthly_units(self) -> float:
        return self.watts * self.quantity * self.hours_per_day * self.days_per_month / 1000.0


def _check_units(units: float) -> float:
    if units < 0:
        raise ValueError("units must be >= 0")
    return float(units)


def _check_load(load_kw: float) -> float:
    if load_kw <= 0:
        raise ValueError("sanctioned_load_kw must be > 0")
    return float(load_kw)
