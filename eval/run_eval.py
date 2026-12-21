"""Offline evaluation on synthetic households (deterministic, seeded).

Two questions:
1. Estimation accuracy — how much better is the slab-aware bill model than
   a naive flat-rate guess (units x one average rate) at reproducing bills
   generated with a perturbed "true" tariff (rates/taxes jittered, as real
   notifications differ from any shipped default table)?
2. Advice value — for households sitting just above a slab cliff, how much
   does following the cliff-avoidance advice (cut back to the threshold)
   save versus doing nothing?

Writes eval/results.json and prints a summary. No network, fixed seed.
"""

from __future__ import annotations

import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bijlismart.billing import calculate_bill  # noqa: E402
from bijlismart.models import Slab  # noqa: E402
from bijlismart.optimizer import cliff_avoidance  # noqa: E402
from bijlismart.tariffs import default_tariff  # noqa: E402

SEED = 42
HOUSEHOLDS = 500
NAIVE_FLAT_RATE_PKR = 35.0  # the "roughly 35 rupees a unit" guess people make


def perturbed_tariff(rng: random.Random):
    """A plausible 'true' tariff: default table with jittered numbers."""
    tariff = default_tariff("unprotected")
    tariff.slabs = tuple(
        Slab(s.upper_units, round(s.rate_pkr * rng.uniform(0.92, 1.08), 2))
        for s in tariff.slabs
    )
    tariff.fpa_pkr_per_unit = round(rng.uniform(-1.5, 2.5), 2)
    tariff.surcharge_pkr_per_unit = round(
        tariff.surcharge_pkr_per_unit * rng.uniform(0.8, 1.2), 2)
    return tariff


def main() -> int:
    rng = random.Random(SEED)
    slab_errors, naive_errors = [], []
    cliff_cases, cliff_savings, cliff_saving_pcts = 0, [], []

    for _ in range(HOUSEHOLDS):
        units = round(rng.uniform(60, 900), 1)
        load_kw = rng.choice([1.0, 2.0, 3.0])
        true_bill = calculate_bill(
            units, tariff=perturbed_tariff(rng),
            sanctioned_load_kw=load_kw).total_pkr
        slab_estimate = calculate_bill(
            units, "unprotected", load_kw).total_pkr
        naive_estimate = units * NAIVE_FLAT_RATE_PKR
        slab_errors.append(abs(slab_estimate - true_bill) / true_bill * 100)
        naive_errors.append(abs(naive_estimate - true_bill) / true_bill * 100)

        advice = cliff_avoidance(units, "unprotected", load_kw)
        if advice:
            cliff_cases += 1
            cliff_savings.append(advice["saving_pkr"])
            cliff_saving_pcts.append(advice["saving_pct"])

    results = {
        "seed": SEED,
        "households": HOUSEHOLDS,
        "naive_flat_rate_pkr": NAIVE_FLAT_RATE_PKR,
        "slab_aware_mape_pct": round(statistics.fmean(slab_errors), 2),
        "naive_flat_mape_pct": round(statistics.fmean(naive_errors), 2),
        "slab_aware_median_ape_pct": round(statistics.median(slab_errors), 2),
        "naive_flat_median_ape_pct": round(statistics.median(naive_errors), 2),
        "cliff_households": cliff_cases,
        "cliff_avg_saving_pkr": (round(statistics.fmean(cliff_savings), 2)
                                 if cliff_savings else 0.0),
        "cliff_avg_saving_pct": (round(statistics.fmean(cliff_saving_pcts), 2)
                                 if cliff_saving_pcts else 0.0),
        "cliff_max_saving_pkr": (round(max(cliff_savings), 2)
                                 if cliff_savings else 0.0),
        "note": ("Synthetic evaluation against a jittered tariff; default "
                 "tables are illustrative, not official rates."),
    }
    out = ROOT / "eval" / "results.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
