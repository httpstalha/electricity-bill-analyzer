"""Bill calculation: slabs, the slab cliff, FPA, surcharges and taxes.

The calculation is deliberately transparent — every rupee appears as an
explained line so a household can match it against the printed bill:

    energy charge (slab calculation)
  + fixed charge (per kW sanctioned load) + meter rent
  + fuel price adjustment (FPA, per unit, may be negative)
  + surcharge (per unit)
  = taxable subtotal  →  GST % on it, electricity duty % on energy charge
  + PTV fee (flat)
  = total
"""

from __future__ import annotations

from .models import (
    BillBreakdown,
    BillLine,
    ConsumerCategory,
    SlabMode,
    Tariff,
    _check_load,
    _check_units,
)
from .tariffs import default_tariff


def energy_charge(units: float, tariff: Tariff) -> tuple[float, list[BillLine]]:
    """Energy charge plus per-slab explanation lines.

    WHOLE mode: all units at the rate of the slab the total falls into.
    PROGRESSIVE mode: each block of units at its own slab rate.
    """
    units = _check_units(units)
    if tariff.mode is SlabMode.WHOLE:
        rate = tariff.rate_for_total(units)
        amount = units * rate
        line = BillLine(
            name="Energy charge",
            amount_pkr=amount,
            detail=(f"{units:g} units x PKR {rate:.2f} "
                    f"(whole-consumption slab rate)"),
        )
        return amount, [line]

    lines: list[BillLine] = []
    total = 0.0
    lower = 0.0
    remaining = units
    for slab in tariff.slabs:
        if remaining <= 0:
            break
        width = remaining if slab.upper_units is None else min(
            remaining, slab.upper_units - lower)
        if width > 0:
            amount = width * slab.rate_pkr
            total += amount
            lines.append(BillLine(
                name=f"Energy charge ({lower:g}-{lower + width:g} units)",
                amount_pkr=amount,
                detail=f"{width:g} units x PKR {slab.rate_pkr:.2f}",
            ))
            remaining -= width
        if slab.upper_units is not None:
            lower = slab.upper_units
    if not lines:  # zero units
        lines.append(BillLine("Energy charge", 0.0, "0 units"))
    return total, lines


def _total_only(units: float, tariff: Tariff, load_kw: float) -> float:
    """Total bill without explanation lines (for marginal/cliff maths)."""
    energy, _ = energy_charge(units, tariff)
    fixed = tariff.fixed_charge_pkr_per_kw * load_kw + tariff.meter_rent_pkr
    fpa = tariff.fpa_pkr_per_unit * units
    surcharge = tariff.surcharge_pkr_per_unit * units
    taxable = energy + fixed + fpa + surcharge
    gst = taxable * tariff.gst_pct / 100.0
    duty = energy * tariff.electricity_duty_pct / 100.0
    return taxable + gst + duty + tariff.ptv_fee_pkr


def marginal_rate(units: float, tariff: Tariff, load_kw: float = 1.0) -> float:
    """All-in cost of consuming ONE more unit at this consumption level.

    This is the honest price for appliance decisions: it includes the slab
    rate, FPA, surcharge and the taxes that scale with them. At a WHOLE-mode
    cliff it spikes, because the extra unit re-prices every earlier unit.
    """
    units = _check_units(units)
    load_kw = _check_load(load_kw)
    return _total_only(units + 1, tariff, load_kw) - _total_only(units, tariff, load_kw)


def calculate_bill(
    units: float,
    category: ConsumerCategory | str = ConsumerCategory.UNPROTECTED,
    sanctioned_load_kw: float = 1.0,
    tariff: Tariff | None = None,
) -> BillBreakdown:
    """Estimate and explain a monthly bill for ``units`` kWh consumed."""
    units = _check_units(units)
    load_kw = _check_load(sanctioned_load_kw)
    if tariff is None:
        tariff = default_tariff(category)
    elif isinstance(category, str):
        category = ConsumerCategory.parse(category)

    energy, lines = energy_charge(units, tariff)
    fixed = tariff.fixed_charge_pkr_per_kw * load_kw
    if fixed:
        lines.append(BillLine(
            "Fixed charge", fixed,
            f"PKR {tariff.fixed_charge_pkr_per_kw:.2f}/kW x {load_kw:g} kW sanctioned load"))
    if tariff.meter_rent_pkr:
        lines.append(BillLine("Meter rent", tariff.meter_rent_pkr, "monthly flat"))
    fpa = tariff.fpa_pkr_per_unit * units
    if fpa:
        lines.append(BillLine(
            "Fuel price adjustment (FPA)", fpa,
            f"{units:g} units x PKR {tariff.fpa_pkr_per_unit:.2f}"))
    surcharge = tariff.surcharge_pkr_per_unit * units
    if surcharge:
        lines.append(BillLine(
            "Surcharge", surcharge,
            f"{units:g} units x PKR {tariff.surcharge_pkr_per_unit:.2f}"))

    taxable = energy + fixed + tariff.meter_rent_pkr + fpa + surcharge
    gst = taxable * tariff.gst_pct / 100.0
    if gst:
        lines.append(BillLine(
            f"GST ({tariff.gst_pct:g}%)", gst,
            f"{tariff.gst_pct:g}% of PKR {taxable:,.2f} taxable subtotal"))
    duty = energy * tariff.electricity_duty_pct / 100.0
    if duty:
        lines.append(BillLine(
            f"Electricity duty ({tariff.electricity_duty_pct:g}%)", duty,
            f"{tariff.electricity_duty_pct:g}% of energy charge"))
    if tariff.ptv_fee_pkr:
        lines.append(BillLine("PTV fee", tariff.ptv_fee_pkr, "monthly flat"))

    total = taxable + gst + duty + tariff.ptv_fee_pkr
    bill = BillBreakdown(
        units=units,
        category=tariff.category,
        sanctioned_load_kw=load_kw,
        lines=lines,
        energy_charge_pkr=energy,
        fixed_charge_pkr=fixed + tariff.meter_rent_pkr,
        taxes_pkr=gst + duty,
        total_pkr=total,
        slab_rate_pkr=tariff.rate_for_total(units),
        effective_rate_pkr=(total / units if units > 0 else 0.0),
        marginal_rate_pkr=marginal_rate(units, tariff, load_kw),
    )

    # Slab-cliff analysis: how close is the next threshold, and what would
    # crossing it cost (in WHOLE mode, far more than one unit)?
    upcoming = [t for t in tariff.thresholds if units <= t]
    if upcoming:
        threshold = upcoming[0]
        bill.next_threshold_units = threshold
        bill.units_to_next_threshold = threshold - units
        bill.cliff_cost_pkr = (
            _total_only(threshold + 1, tariff, load_kw)
            - _total_only(threshold, tariff, load_kw)
        )
        if tariff.mode is SlabMode.WHOLE and bill.units_to_next_threshold <= 20:
            bill.warnings.append(
                f"Slab cliff ahead: only {bill.units_to_next_threshold:g} units "
                f"below the {threshold:g}-unit threshold. Crossing it re-prices "
                f"ALL units at the higher slab rate — that one extra unit would "
                f"add about PKR {bill.cliff_cost_pkr:,.0f} to the bill."
            )
    if tariff.category is ConsumerCategory.PROTECTED and units > 200:
        bill.warnings.append(
            "Consumption above 200 units: protected-category status is "
            "normally lost at sustained high consumption — check the "
            "unprotected estimate too."
        )
    if units == 0:
        bill.warnings.append(
            "Zero units: only fixed charges, meter rent and PTV fee apply.")
    return bill
