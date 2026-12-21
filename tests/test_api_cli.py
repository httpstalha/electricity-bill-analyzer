import json

import pytest
from fastapi.testclient import TestClient

from bijlismart import __version__
from bijlismart.api import app
from bijlismart.cli import main

client = TestClient(app)


def test_root_and_health():
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["version"] == __version__
    assert "disclaimer" in root.json()
    assert client.get("/health").json()["status"] == "ok"


def test_tariffs_endpoint():
    data = client.get("/tariffs").json()
    assert set(data["tariffs"]) == {"protected", "unprotected", "commercial"}
    assert "illustrative" in data["disclaimer"].lower()


def test_catalogue_endpoint():
    data = client.get("/appliances/catalogue").json()
    assert any(a["name"] == "ceiling_fan" for a in data["appliances"])


def test_bill_endpoint():
    resp = client.post("/bill", json={"units": 320, "category": "unprotected",
                                      "sanctioned_load_kw": 2.0})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_pkr"] > 0
    assert data["lines"]


def test_bill_endpoint_bad_category():
    resp = client.post("/bill", json={"units": 100, "category": "industrial"})
    assert resp.status_code == 422


def test_bill_endpoint_negative_units():
    resp = client.post("/bill", json={"units": -5})
    assert resp.status_code == 422


def test_appliances_endpoint():
    resp = client.post("/appliances/analyze", json={
        "units": 320, "category": "unprotected", "sanctioned_load_kw": 2.0,
        "appliances": [
            {"name": "ac_inverter_1_5ton", "quantity": 1, "hours_per_day": 8},
            {"name": "custom_heater", "watts": 2000, "quantity": 1,
             "hours_per_day": 2},
        ]})
    assert resp.status_code == 200
    assert resp.json()["top_consumer"] == "ac_inverter_1_5ton"


def test_savings_endpoint_cliff():
    resp = client.post("/savings", json={"units": 210, "category": "unprotected"})
    assert resp.status_code == 200
    assert resp.json()["cliff_avoidance"]["threshold_units"] == 200


def test_budget_endpoint():
    resp = client.post("/budget", json={"budget_pkr": 10000})
    assert resp.status_code == 200
    assert resp.json()["bill_at_max_pkr"] <= 10000


def test_alternatives_endpoint():
    resp = client.post("/alternatives", json={"grid_marginal_rate_pkr": 45})
    assert resp.status_code == 200
    assert resp.json()["ranking_cheapest_first"][-1]["source"] == "generator"


def test_forecast_endpoint():
    resp = client.post("/forecast", json={
        "history": [180, 210, 260, 320], "current_month": 4, "next_month": 5})
    assert resp.status_code == 200
    assert resp.json()["predicted_units"] > 0


def test_cli_demo(capsys):
    assert main(["demo"]) == 0
    assert "320 units" in capsys.readouterr().out


def test_cli_bill_text(capsys):
    assert main(["bill", "--units", "210"]) == 0
    out = capsys.readouterr().out
    assert "TOTAL" in out


def test_cli_bill_json(capsys):
    assert main(["bill", "--units", "210", "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["units"] == 210


def test_cli_bill_csv(capsys):
    assert main(["bill", "--units", "210", "--format", "csv"]) == 0
    assert "TOTAL" in capsys.readouterr().out


def test_cli_savings(capsys):
    assert main(["savings", "--units", "210"]) == 0
    assert "SLAB CLIFF" in capsys.readouterr().out


def test_cli_appliances(capsys):
    assert main(["appliances", "--units", "320", "--load-kw", "2"]) == 0
    assert "ac_inverter_1_5ton" in capsys.readouterr().out


def test_cli_alternatives(capsys):
    assert main(["alternatives", "--grid-rate", "45"]) == 0
    out = capsys.readouterr().out
    assert "generator" in out and "solar" in out


def test_cli_forecast(capsys):
    assert main(["forecast", "--history", "180,210,260,320"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["predicted_units"] > 0


def test_cli_budget(capsys):
    assert main(["budget", "--budget-pkr", "10000"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["max_units"] > 0


def test_cli_tariffs_and_catalogue(capsys):
    assert main(["tariffs"]) == 0
    assert "unprotected" in capsys.readouterr().out
    assert main(["catalogue"]) == 0
    assert "ceiling_fan" in capsys.readouterr().out


def test_cli_bad_units(capsys):
    assert main(["bill", "--units", "-5"]) == 2
    assert "error" in capsys.readouterr().err
