"""Streamlit dashboard for BijliSmart (streamlit is imported only here).

Run:  PYTHONPATH=src streamlit run app.py
"""

import streamlit as st

from bijlismart.appliances import APPLIANCE_CATALOGUE, analyze_appliances, usage_from_catalogue
from bijlismart.billing import calculate_bill
from bijlismart.optimizer import max_units_for_budget, savings_plan
from bijlismart.alternatives import compare_alternatives
from bijlismart.forecast import forecast_bill
from bijlismart.tariffs import DISCLAIMER, default_tariff

st.set_page_config(page_title="BijliSmart Bill Analyzer", page_icon="⚡", layout="wide")
st.title("⚡ BijliSmart — Bill Analyzer")
st.caption("Slab tariffs, the slab cliff, taxes, appliance costs and savings — explained.")
st.warning(DISCLAIMER)

with st.sidebar:
    st.header("Your bill")
    category = st.selectbox("Consumer category",
                            ["unprotected", "protected", "commercial"])
    units = st.slider("Units consumed this month (kWh)", 0, 1500, 320)
    load_kw = st.number_input("Sanctioned load (kW)", 0.5, 50.0, 2.0, step=0.5)
    fpa = st.number_input("Fuel price adjustment (PKR/unit)", -10.0, 10.0, 0.0, step=0.1)
    budget = st.number_input("Monthly budget (PKR)", 0, 500000, 15000, step=500)

tariff = default_tariff(category)
tariff.fpa_pkr_per_unit = fpa
bill = calculate_bill(units, tariff=tariff, sanctioned_load_kw=load_kw)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Estimated bill", f"PKR {bill.total_pkr:,.0f}")
col2.metric("Effective rate", f"PKR {bill.effective_rate_pkr:.2f}/unit")
col3.metric("Next unit costs", f"PKR {bill.marginal_rate_pkr:.2f}")
col4.metric("Slab rate", f"PKR {bill.slab_rate_pkr:.2f}/unit")
for warning in bill.warnings:
    st.error(warning)

st.subheader("Line-by-line breakdown")
st.table([{"Line": line.name, "PKR": round(line.amount_pkr, 2), "Detail": line.detail}
          for line in bill.lines])

st.subheader("Savings")
plan = savings_plan(units, tariff=tariff, sanctioned_load_kw=load_kw)
if plan["cliff_avoidance"]:
    st.success(plan["cliff_avoidance"]["advice"])
st.table([{"Cut": f"{r['cut_pct']:g}%", "Units": r["units"],
           "Bill (PKR)": r["bill_pkr"], "Saving (PKR)": r["saving_pkr"]}
          for r in plan["cut_scenarios"]])
budget_result = max_units_for_budget(budget, tariff=tariff, sanctioned_load_kw=load_kw)
st.info(f"Budget PKR {budget:,.0f} allows at most "
        f"{budget_result['max_units']} units "
        f"(bill PKR {budget_result['bill_at_max_pkr']:,.0f}).")

st.subheader("Which appliance is eating the bill?")
names = st.multiselect("Appliances", sorted(APPLIANCE_CATALOGUE),
                       default=["ac_inverter_1_5ton", "ceiling_fan", "fridge"])
usages = []
for name in names:
    c1, c2 = st.columns(2)
    qty = c1.number_input(f"{name} — quantity", 1, 50, 1, key=f"qty_{name}")
    hours = c2.slider(f"{name} — hours/day", 0.0, 24.0, 6.0, key=f"hrs_{name}")
    usages.append(usage_from_catalogue(name, int(qty), hours))
if usages:
    analysis = analyze_appliances(usages, bill.marginal_rate_pkr)
    st.table(analysis["appliances"])
    st.caption(f"Priced at the marginal rate PKR {bill.marginal_rate_pkr:.2f}/unit — "
               "the units you save are the most expensive ones.")

st.subheader("Grid vs generator vs UPS vs solar (PKR/unit)")
alternatives = compare_alternatives(bill.marginal_rate_pkr)
st.table(alternatives["ranking_cheapest_first"])
st.caption(f"Solar break-even at this marginal rate: "
           f"{alternatives['solar_break_even_months']} months. "
           "A grid-charged UPS buys backup, not savings.")

st.subheader("Next-month forecast")
history_text = st.text_input("Past monthly units (comma-separated, oldest first)",
                             "180,210,260,320,380,410")
try:
    history = [float(v) for v in history_text.split(",") if v.strip()]
    forecast = forecast_bill(history, tariff=tariff, sanctioned_load_kw=load_kw)
    st.metric("Predicted units", f"{forecast['predicted_units']:g}",
              f"bill ≈ PKR {forecast['predicted_bill_pkr']:,.0f}")
    st.caption(f"Range {forecast['low_units']:g}–{forecast['high_units']:g} units "
               f"(PKR {forecast['low_bill_pkr']:,.0f}–{forecast['high_bill_pkr']:,.0f}).")
except ValueError as exc:
    st.error(str(exc))
