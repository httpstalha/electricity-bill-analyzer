"""Command-line interface: ``bijlismart <command>`` (or python -m bijlismart.cli)."""

from __future__ import annotations

import argparse
import json
import sys

from .alternatives import compare_alternatives
from .appliances import analyze_appliances, catalogue
from .billing import calculate_bill
from .export import bill_to_csv, bill_to_json, bill_to_text, savings_to_text
from .forecast import forecast_bill
from .optimizer import max_units_for_budget, savings_plan
from .service import demo_report, sample_usages, tariffs_payload
from .tariffs import default_tariff


def _add_bill_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--units", type=float, required=True,
                        help="units (kWh) consumed this month")
    parser.add_argument("--category", default="unprotected",
                        choices=["protected", "unprotected", "commercial"])
    parser.add_argument("--load-kw", type=float, default=1.0,
                        help="sanctioned load in kW")
    parser.add_argument("--fpa", type=float, default=None,
                        help="fuel price adjustment PKR/unit (may be negative)")


def _tariff(args) -> object:
    tariff = default_tariff(args.category)
    if getattr(args, "fpa", None) is not None:
        tariff.fpa_pkr_per_unit = args.fpa
    return tariff


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bijlismart",
        description="Explain a Pakistani electricity bill: slabs, slab "
                    "cliff, taxes, appliance costs and savings. Default "
                    "tariffs are illustrative and editable.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="sample 320-unit household report")

    p_bill = sub.add_parser("bill", help="estimate and explain a bill")
    _add_bill_args(p_bill)
    p_bill.add_argument("--format", default="text",
                        choices=["text", "json", "csv"])

    p_sav = sub.add_parser("savings", help="cliff avoidance + cut scenarios")
    _add_bill_args(p_sav)

    p_app = sub.add_parser("appliances", help="rank sample appliances by cost")
    _add_bill_args(p_app)

    p_alt = sub.add_parser("alternatives",
                           help="grid vs generator/UPS/solar cost per unit")
    p_alt.add_argument("--grid-rate", type=float, required=True,
                       help="grid marginal rate PKR/unit")

    p_fc = sub.add_parser("forecast", help="predict next month from history")
    p_fc.add_argument("--history", required=True,
                      help="comma-separated past monthly units, oldest first")
    p_fc.add_argument("--category", default="unprotected",
                      choices=["protected", "unprotected", "commercial"])
    p_fc.add_argument("--load-kw", type=float, default=1.0)
    p_fc.add_argument("--current-month", type=int, default=None)
    p_fc.add_argument("--next-month", type=int, default=None)

    p_budget = sub.add_parser("budget", help="max units that fit a PKR budget")
    p_budget.add_argument("--budget-pkr", type=float, required=True)
    p_budget.add_argument("--category", default="unprotected",
                          choices=["protected", "unprotected", "commercial"])
    p_budget.add_argument("--load-kw", type=float, default=1.0)

    sub.add_parser("tariffs", help="show editable default tariff tables (JSON)")
    sub.add_parser("catalogue", help="show appliance wattage catalogue")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "demo":
            print(demo_report())
        elif args.command == "bill":
            bill = calculate_bill(args.units, tariff=_tariff(args),
                                  sanctioned_load_kw=args.load_kw)
            print({"text": bill_to_text, "json": bill_to_json,
                   "csv": bill_to_csv}[args.format](bill))
        elif args.command == "savings":
            plan = savings_plan(args.units, tariff=_tariff(args),
                                sanctioned_load_kw=args.load_kw,
                                usages=sample_usages())
            print(savings_to_text(plan))
        elif args.command == "appliances":
            bill = calculate_bill(args.units, tariff=_tariff(args),
                                  sanctioned_load_kw=args.load_kw)
            analysis = analyze_appliances(sample_usages(), bill.marginal_rate_pkr)
            for row in analysis["appliances"]:
                print(f"{row['name']:<26} {row['monthly_units']:>8.1f} units  "
                      f"PKR {row['monthly_cost_pkr']:>10,.0f}  ({row['share_pct']}%)")
            print(f"Total {analysis['total_monthly_units']:g} units at marginal "
                  f"PKR {analysis['marginal_rate_pkr']:.2f}/unit")
        elif args.command == "alternatives":
            result = compare_alternatives(args.grid_rate)
            for row in result["ranking_cheapest_first"]:
                print(f"{row['source']:<18} PKR {row['cost_per_unit_pkr']:>8.2f}/unit")
            print(f"Solar break-even: {result['solar_break_even_months']} months")
        elif args.command == "forecast":
            history = [float(v) for v in args.history.split(",") if v.strip()]
            result = forecast_bill(history, args.next_month, args.current_month,
                                   args.category, args.load_kw)
            print(json.dumps(result, indent=2))
        elif args.command == "budget":
            result = max_units_for_budget(args.budget_pkr, args.category,
                                          args.load_kw)
            print(json.dumps(result, indent=2))
        elif args.command == "tariffs":
            print(json.dumps(tariffs_payload(), indent=2))
        elif args.command == "catalogue":
            for row in catalogue():
                print(f"{row['name']:<26} {row['watts']:>6} W")
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
