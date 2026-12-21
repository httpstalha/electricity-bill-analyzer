# ⚡ BijliSmart — Bill Analyzer

[![CI](https://github.com/httpstalha/electricity-bill-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/httpstalha/electricity-bill-analyzer/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**Bijli ka bill itna kyun aaya — aur kam kaise ho?** BijliSmart explains a
Pakistani electricity bill line by line for households and small shops:
slab tariffs, the dreaded **slab cliff** (crossing 200/300 units re-prices
*every* earlier unit at the higher rate), fixed charges, fuel price
adjustment (FPA), surcharges, GST, electricity duty and the PTV fee. It
then prices your appliances at the rate that actually matters — the
**marginal rate**, what one more (or one less) unit really costs — and
turns that into concrete savings: how many units to cut to drop back
below a slab threshold and exactly how many rupees that saves, what a
generator/UPS/solar unit really costs versus the grid, and what next
month's bill will probably look like. FastAPI service, Streamlit
dashboard and CLI over one tested core.

> ⚠️ **Tariff honesty note:** Pakistani electricity tariffs are revised by
> notification (NEPRA / federal government / DISCOs) and differ by DISCO
> and consumer category. The tariff tables shipped in
> `src/bijlismart/tariffs.py` are **illustrative, editable defaults** —
> they are **not** claimed to be current official rates. Copy the slab
> rates, fixed charge, FPA and tax percentages from your own latest bill
> (or the current notification) into the tables, or override FPA per
> request, before trusting an estimate for a real decision. All money is
> PKR; one unit = 1 kWh.

## The problem

Every summer the same shock arrives with the bill. A family that used
"almost the same" electricity as last month pays thousands more, and
nobody can say why. The answer is usually the slab system: in the
unprotected residential category the slab your *total* consumption falls
into sets the rate for **all** units, so unit 201 doesn't just cost one
unit's price — it re-prices the first 200 units too. On top of the energy
charge sit a per-kW fixed charge, meter rent, a per-unit surcharge, a
monthly fuel price adjustment that can be positive or negative, 18% GST,
electricity duty and a PTV fee. A flat "roughly 35 rupees a unit" guess
misses all of this — in the evaluation below it is off by ~31% on
average. BijliSmart replaces the guess with transparent arithmetic: every
rupee is an explained line you can match against the printed bill, and
every saving suggestion is priced, not hand-waved.

## What it does

- **Explained bill estimate** — protected (progressive blocks),
  unprotected and commercial (whole-consumption slab) categories; energy
  charge, fixed charge per kW sanctioned load, meter rent, FPA,
  surcharge, GST, electricity duty, PTV fee — each as a labelled line.
- **Slab-cliff detection** — warns when you are within 20 units of a
  threshold and prices the crossing (that one extra unit can add
  thousands of rupees); prices the reverse too: cut back to the
  threshold and save an exact PKR amount.
- **Effective vs marginal rate** — all-in PKR/unit, and the true cost of
  the *next* unit including taxes, which is the honest price for
  appliance decisions.
- **Appliance costing** — 18-appliance wattage catalogue (inverter /
  non-inverter AC, fans, fridge, geyser, pump, UPS charging…), monthly
  units and cost per appliance ranked by share, cost per hour, and the
  saving from one hour less per day.
- **Savings plan** — cliff avoidance, 5/10/20% cut scenarios, and
  "how many units fit my PKR budget?" (binary search that stays correct
  across cliffs).
- **Generator vs UPS vs solar** — honest cost per unit for each:
  fuel + maintenance for a generator; charging losses + battery wear for
  a grid-charged UPS (it buys backup during load-shedding, it cannot beat
  the grid on cost — the tool says so); amortised lifetime cost and
  break-even months for solar.
- **Next-month forecast** — moving average blended with a trend,
  rescaled by seasonal factors (May–August AC peak), with a low–high
  bill range.
- **CSV/JSON/text export** — bill breakdown for Excel/Sheets or sharing
  as plain text.
- **Three interfaces** — FastAPI, Streamlit and CLI over one tested core
  (123 tests, no network).

## Quick start

```bash
pip install -r requirements.txt

# CLI — sample household (320 units, unprotected, 2 kW)
PYTHONPATH=src python -m bijlismart.cli demo

# CLI — your bill
PYTHONPATH=src python -m bijlismart.cli bill --units 210 --category unprotected --load-kw 2
PYTHONPATH=src python -m bijlismart.cli bill --units 450 --fpa 1.25 --format json
PYTHONPATH=src python -m bijlismart.cli savings --units 210
PYTHONPATH=src python -m bijlismart.cli appliances --units 320 --load-kw 2
PYTHONPATH=src python -m bijlismart.cli alternatives --grid-rate 46.56
PYTHONPATH=src python -m bijlismart.cli forecast --history 180,210,260,320,380,410 --current-month 5 --next-month 6
PYTHONPATH=src python -m bijlismart.cli budget --budget-pkr 15000
PYTHONPATH=src python -m bijlismart.cli tariffs      # editable default tables

# API
PYTHONPATH=src uvicorn bijlismart.api:app --reload   # http://127.0.0.1:8000/docs

# Dashboard
PYTHONPATH=src streamlit run app.py
```

Or with Docker:

```bash
docker compose up --build
# API       http://127.0.0.1:8000/docs
# Dashboard http://127.0.0.1:8501
```

Sample output (`demo`, 320 units): total **PKR 15,524.20**, effective
rate PKR 48.51/unit, next unit PKR 46.56 — and because 320 sits just
above the 300-unit threshold, cutting 20 units back to 300 saves about
**PKR 2,007** by re-pricing every unit at the lower slab rate.

## API

| Endpoint | What it does |
|---|---|
| `GET /` , `GET /health` | Service info / health check |
| `GET /tariffs` | Editable default tariff tables + disclaimer |
| `GET /appliances/catalogue` | Appliance wattage catalogue |
| `POST /bill` | Explained bill for `units`, `category`, `sanctioned_load_kw`, optional `fpa_pkr_per_unit` |
| `POST /appliances/analyze` | Rank appliances by monthly units/cost at your marginal rate |
| `POST /savings` | Cliff avoidance + cut scenarios (+ optional appliances) |
| `POST /budget` | Maximum units that fit a PKR budget |
| `POST /alternatives` | Grid vs generator/UPS/solar cost per unit + solar break-even |
| `POST /forecast` | Next-month units and bill from consumption history |

## Architecture

```
src/bijlismart/
  models.py        ConsumerCategory, Slab, Tariff, BillBreakdown, ApplianceUsage
  tariffs.py       editable default tables (protected / unprotected / commercial)
  billing.py       slab maths (progressive vs whole), cliff, FPA, taxes, marginal rate
  appliances.py    wattage catalogue, monthly units, ranking at marginal rate
  optimizer.py     cliff avoidance, cut scenarios, budget targeting, reductions
  alternatives.py  generator / UPS / solar cost per unit, solar break-even
  forecast.py      moving average + trend + seasonal factors
  export.py        CSV / JSON / text bill & savings export
  schemas.py       pydantic request models
  api.py           FastAPI app
  cli.py           argparse CLI (bijlismart command)
  service.py       orchestration shared by CLI/API/Streamlit
  config.py        env-based settings (incl. FPA/GST overrides)
app.py             Streamlit dashboard (only file importing streamlit)
data/              sample_bill.json, appliances.csv
scripts/           generate_data.py (seeded synthetic households), check_data.py
eval/run_eval.py   offline synthetic evaluation -> eval/results.json
tests/             123 deterministic tests, no network
```

## Evaluation

`python eval/run_eval.py` (seed 42, 500 synthetic unprotected households,
60–900 units). "True" bills are generated with a jittered tariff (slab
rates ±8%, FPA −1.5…+2.5 PKR/unit, surcharge ±20%) to simulate how a real
notification differs from any shipped default table:

| Method | Mean abs. % error | Median abs. % error |
|---|---|---|
| **BijliSmart slab-aware estimate** | **4.04%** | **3.59%** |
| Naive flat rate (units × PKR 35) | 30.64% | 31.94% |

Cliff advice: 266 of the 500 households sat just above a slab threshold
where cutting back to the threshold pays; following the advice saves
**PKR 3,334/month on average (12.88% of the bill)**, up to PKR 8,401.
These are synthetic-evaluation numbers against illustrative tariffs, not
claims about any real DISCO bill.

## Configuration

All optional, via environment (see `.env.example`):
`BIJLISMART_DEFAULT_CATEGORY`, `BIJLISMART_DEFAULT_LOAD_KW`, and monthly
overrides `BIJLISMART_FPA_PKR_PER_UNIT`, `BIJLISMART_GST_PCT`,
`BIJLISMART_SURCHARGE_PKR_PER_UNIT`. The tariff tables themselves are
plain data in `src/bijlismart/tariffs.py` — edit them to match your DISCO.

## Roadmap

- Per-DISCO tariff presets (LESCO, K-Electric, IESCO…) updated per
  notification, with the notification date shown next to every estimate.
- Bill-photo/OCR import so users don't type units and FPA by hand.
- Time-of-use (peak/off-peak) metering support for commercial users.
- Net-metering export credit in the solar comparison.
- Roman Urdu explanations in the dashboard ("bill itna kyun aaya?").

## License

MIT — see [LICENSE](LICENSE). Built by Muhammad Talha Mazhar.
