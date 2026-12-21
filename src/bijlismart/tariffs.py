"""Editable default tariff tables.

⚠️ HONESTY NOTE: Pakistani electricity tariffs are revised by notification
(NEPRA / federal government / DISCOs) and differ by DISCO and consumer
category. The tables below are **illustrative defaults** shipped so the
tool works out of the box — they are NOT claimed to be current official
rates. Copy the slab rates, fixed charge, FPA and tax percentages from
your own latest bill (or the current notification) into these tables, or
override them per-request through the API/CLI, before trusting an estimate
for a real decision.
"""

from __future__ import annotations

import copy

from .models import ConsumerCategory, Slab, SlabMode, Tariff

DISCLAIMER = (
    "Default tariff tables are illustrative and editable; they are not "
    "claimed to be current official NEPRA/DISCO rates. Update them from "
    "your own bill or the latest tariff notification."
)

# Protected residential: progressive blocks — each block keeps its own rate,
# so there is no whole-bill re-pricing cliff inside this table. (In reality
# a household that consistently exceeds the protected ceiling is moved to
# the unprotected category; BijliSmart warns instead of silently switching.)
PROTECTED_TARIFF = Tariff(
    category=ConsumerCategory.PROTECTED,
    mode=SlabMode.PROGRESSIVE,
    slabs=(
        Slab(100, 8.00),
        Slab(200, 11.00),
        Slab(300, 14.00),
        Slab(None, 20.00),
    ),
    fixed_charge_pkr_per_kw=0.0,
    meter_rent_pkr=50.0,
    ptv_fee_pkr=35.0,
    gst_pct=18.0,
    electricity_duty_pct=1.5,
    fpa_pkr_per_unit=0.0,
    surcharge_pkr_per_unit=0.0,
)

# Unprotected residential: WHOLE mode — the slab your total falls into
# re-prices every unit. Crossing 200 → 201 units therefore jumps the rate
# on all 201 units: the classic slab cliff this tool exists to explain.
UNPROTECTED_TARIFF = Tariff(
    category=ConsumerCategory.UNPROTECTED,
    mode=SlabMode.WHOLE,
    slabs=(
        Slab(100, 22.00),
        Slab(200, 28.00),
        Slab(300, 33.00),
        Slab(400, 36.00),
        Slab(500, 38.00),
        Slab(600, 40.00),
        Slab(700, 42.00),
        Slab(None, 45.00),
    ),
    fixed_charge_pkr_per_kw=200.0,
    meter_rent_pkr=100.0,
    ptv_fee_pkr=35.0,
    gst_pct=18.0,
    electricity_duty_pct=1.5,
    fpa_pkr_per_unit=0.0,
    surcharge_pkr_per_unit=3.00,
)

# Commercial (shops / small businesses): higher flat-ish energy rate plus a
# meaningful per-kW fixed charge, so sanctioned load matters.
COMMERCIAL_TARIFF = Tariff(
    category=ConsumerCategory.COMMERCIAL,
    mode=SlabMode.WHOLE,
    slabs=(
        Slab(100, 30.00),
        Slab(None, 38.00),
    ),
    fixed_charge_pkr_per_kw=500.0,
    meter_rent_pkr=150.0,
    ptv_fee_pkr=60.0,
    gst_pct=18.0,
    electricity_duty_pct=1.5,
    fpa_pkr_per_unit=0.0,
    surcharge_pkr_per_unit=3.00,
)

_DEFAULTS: dict[ConsumerCategory, Tariff] = {
    ConsumerCategory.PROTECTED: PROTECTED_TARIFF,
    ConsumerCategory.UNPROTECTED: UNPROTECTED_TARIFF,
    ConsumerCategory.COMMERCIAL: COMMERCIAL_TARIFF,
}


def default_tariff(category: ConsumerCategory | str) -> Tariff:
    """Return a fresh, editable copy of the default tariff for a category."""
    if isinstance(category, str):
        category = ConsumerCategory.parse(category)
    return copy.deepcopy(_DEFAULTS[category])


def all_default_tariffs() -> dict[str, dict]:
    """All default tables as plain dicts (for API/README display)."""
    return {cat.value: default_tariff(cat).as_dict() for cat in ConsumerCategory}
