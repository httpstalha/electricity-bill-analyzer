"""Validate the shipped sample data files against the core models.

Usage:  PYTHONPATH=src python scripts/check_data.py
Exit code 0 = all checks passed.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bijlismart.appliances import APPLIANCE_CATALOGUE, usage_from_catalogue  # noqa: E402
from bijlismart.billing import calculate_bill  # noqa: E402
from bijlismart.models import ConsumerCategory  # noqa: E402


def main() -> int:
    sample = json.loads((ROOT / "data" / "sample_bill.json").read_text(encoding="utf-8"))
    ConsumerCategory.parse(sample["category"])
    assert sample["units"] >= 0, "sample units must be >= 0"
    assert sample["sanctioned_load_kw"] > 0, "sample load must be > 0"
    assert all(v >= 0 for v in sample["history_units"]), "history must be >= 0"
    bill = calculate_bill(sample["units"], sample["category"],
                          sample["sanctioned_load_kw"])
    assert bill.total_pkr > 0, "sample bill should be positive"
    for item in sample["appliances"]:
        usage_from_catalogue(item["name"], item["quantity"], item["hours_per_day"])

    with (ROOT / "data" / "appliances.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert rows, "appliances.csv must not be empty"
    for row in rows:
        assert row["name"] in APPLIANCE_CATALOGUE, f"unknown appliance {row['name']}"
        assert float(row["watts"]) == APPLIANCE_CATALOGUE[row["name"]], (
            f"wattage mismatch for {row['name']}")
        assert int(row["quantity"]) >= 1
        assert 0 <= float(row["hours_per_day"]) <= 24

    print(f"OK: sample bill {sample['units']:g} units -> "
          f"PKR {bill.total_pkr:,.2f}; {len(rows)} appliance rows valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
