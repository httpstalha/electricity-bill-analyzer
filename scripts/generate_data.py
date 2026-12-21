"""Generate a deterministic synthetic household dataset (offline, seeded).

Usage:  PYTHONPATH=src python scripts/generate_data.py [count]
Writes data/synthetic_households.json (gitignored).
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bijlismart.billing import calculate_bill  # noqa: E402


def generate(count: int = 200, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for i in range(count):
        category = rng.choices(
            ["protected", "unprotected", "commercial"], weights=[3, 6, 1])[0]
        if category == "protected":
            units = round(rng.uniform(40, 220), 1)
        elif category == "commercial":
            units = round(rng.uniform(150, 1200), 1)
        else:
            units = round(rng.uniform(80, 900), 1)
        load_kw = rng.choice([1.0, 2.0, 3.0, 5.0])
        bill = calculate_bill(units, category, load_kw)
        rows.append({
            "household_id": i + 1,
            "category": category,
            "units": units,
            "sanctioned_load_kw": load_kw,
            "estimated_bill_pkr": round(bill.total_pkr, 2),
            "effective_rate_pkr": round(bill.effective_rate_pkr, 2),
        })
    return rows


def main() -> int:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    rows = generate(count)
    out = ROOT / "data" / "synthetic_households.json"
    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"Wrote {len(rows)} synthetic households to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
