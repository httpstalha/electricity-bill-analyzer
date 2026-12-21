"""CSV / JSON / plain-text export of bills and appliance analysis."""

from __future__ import annotations

import csv
import io
import json

from .models import BillBreakdown


def bill_to_dict(bill: BillBreakdown) -> dict:
    return bill.as_dict()


def bill_to_json(bill: BillBreakdown, indent: int = 2) -> str:
    return json.dumps(bill.as_dict(), indent=indent)


def bill_to_csv(bill: BillBreakdown) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["line", "amount_pkr", "detail"])
    for line in bill.lines:
        writer.writerow([line.name, f"{line.amount_pkr:.2f}", line.detail])
    writer.writerow(["TOTAL", f"{bill.total_pkr:.2f}",
                     f"{bill.units:g} units, {bill.category.value}"])
    return buffer.getvalue()


def bill_to_text(bill: BillBreakdown) -> str:
    """Human-readable explained bill, suitable for CLI/WhatsApp sharing."""
    out = [
        f"BijliSmart bill estimate — {bill.units:g} units "
        f"({bill.category.value}, {bill.sanctioned_load_kw:g} kW load)",
        "-" * 60,
    ]
    for line in bill.lines:
        out.append(f"{line.name:<38} PKR {line.amount_pkr:>10,.2f}")
        if line.detail:
            out.append(f"    {line.detail}")
    out.append("-" * 60)
    out.append(f"{'TOTAL':<38} PKR {bill.total_pkr:>10,.2f}")
    out.append(f"Effective rate: PKR {bill.effective_rate_pkr:.2f}/unit | "
               f"Next unit costs: PKR {bill.marginal_rate_pkr:.2f}")
    for warning in bill.warnings:
        out.append(f"WARNING: {warning}")
    out.append("Note: illustrative editable tariff defaults — verify "
               "against your DISCO bill.")
    return "\n".join(out)


def appliances_to_csv(analysis: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["appliance", "watts", "quantity", "hours_per_day",
                     "monthly_units", "monthly_cost_pkr", "share_pct"])
    for row in analysis["appliances"]:
        writer.writerow([row["name"], row["watts"], row["quantity"],
                         row["hours_per_day"], row["monthly_units"],
                         row["monthly_cost_pkr"], row["share_pct"]])
    return buffer.getvalue()


def savings_to_text(plan: dict) -> str:
    out = [
        f"Savings plan at {plan['units']:g} units ({plan['category']})",
        f"Current bill: PKR {plan['current_bill_pkr']:,.2f} "
        f"(effective PKR {plan['effective_rate_pkr']:.2f}/unit, "
        f"marginal PKR {plan['marginal_rate_pkr']:.2f}/unit)",
    ]
    cliff = plan.get("cliff_avoidance")
    if cliff:
        out.append(f"SLAB CLIFF: {cliff['advice']}")
    for row in plan.get("cut_scenarios", []):
        out.append(f"Cut {row['cut_pct']:g}% -> {row['units']:g} units, "
                   f"bill PKR {row['bill_pkr']:,.2f}, "
                   f"saves PKR {row['saving_pkr']:,.2f}")
    for warning in plan.get("warnings", []):
        out.append(f"WARNING: {warning}")
    return "\n".join(out)
