import csv
import io
import json

import pytest

from bijlismart.appliances import analyze_appliances
from bijlismart.config import Settings
from bijlismart.export import (
    appliances_to_csv,
    bill_to_csv,
    bill_to_json,
    bill_to_text,
    savings_to_text,
)
from bijlismart.optimizer import savings_plan
from bijlismart.service import (
    catalogue_payload,
    demo_report,
    estimate_bill,
    full_analysis,
    sample_usages,
    tariffs_payload,
)


def test_bill_to_json_roundtrip(sample_bill):
    data = json.loads(bill_to_json(sample_bill))
    assert data["units"] == 320
    assert data["total_pkr"] == pytest.approx(sample_bill.total_pkr, abs=0.01)


def test_bill_to_csv(sample_bill):
    rows = list(csv.reader(io.StringIO(bill_to_csv(sample_bill))))
    assert rows[0] == ["line", "amount_pkr", "detail"]
    assert rows[-1][0] == "TOTAL"
    assert float(rows[-1][1]) == pytest.approx(sample_bill.total_pkr, abs=0.01)


def test_bill_to_text(sample_bill):
    text = bill_to_text(sample_bill)
    assert "TOTAL" in text
    assert "320 units" in text
    assert "illustrative" in text.lower()


def test_appliances_to_csv(usages):
    text = appliances_to_csv(analyze_appliances(usages, 40.0))
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0][0] == "appliance"
    assert len(rows) == len(usages) + 1


def test_savings_to_text():
    text = savings_to_text(savings_plan(210, "unprotected", 1.0))
    assert "SLAB CLIFF" in text
    assert "Cut 5%" in text


def test_estimate_bill_service():
    result = estimate_bill(320, "unprotected", 2.0)
    assert result["total_pkr"] > 0
    assert "disclaimer" in result


def test_estimate_bill_fpa_override():
    base = estimate_bill(300, "unprotected", 1.0)["total_pkr"]
    with_fpa = estimate_bill(300, "unprotected", 1.0, fpa_pkr_per_unit=2.0)
    assert with_fpa["total_pkr"] > base


def test_full_analysis(usages):
    result = full_analysis(320, "unprotected", 2.0, usages=usages,
                           budget_pkr=15000, history=[180, 210, 260, 320])
    for key in ("bill", "savings", "alternatives", "appliances",
                "budget", "forecast", "disclaimer"):
        assert key in result


def test_demo_report():
    text = demo_report()
    assert "320 units" in text
    assert "top consumer" in text.lower()


def test_payloads():
    assert set(tariffs_payload()["tariffs"]) == {
        "protected", "unprotected", "commercial"}
    assert catalogue_payload()["appliances"]


def test_sample_usages_positive():
    assert all(u.monthly_units > 0 for u in sample_usages())


def test_settings_defaults(monkeypatch):
    for var in ("BIJLISMART_PROJECT_NAME", "BIJLISMART_CURRENCY",
                "BIJLISMART_DEFAULT_CATEGORY", "BIJLISMART_DEFAULT_LOAD_KW"):
        monkeypatch.delenv(var, raising=False)
    settings = Settings.from_env()
    assert settings.currency == "PKR"
    assert settings.default_category == "unprotected"


def test_settings_env_override(monkeypatch):
    monkeypatch.setenv("BIJLISMART_DEFAULT_CATEGORY", "protected")
    monkeypatch.setenv("BIJLISMART_DEFAULT_LOAD_KW", "3.5")
    settings = Settings.from_env()
    assert settings.default_category == "protected"
    assert settings.default_load_kw == 3.5


def test_settings_bad_env(monkeypatch):
    monkeypatch.setenv("BIJLISMART_DEFAULT_LOAD_KW", "abc")
    with pytest.raises(ValueError):
        Settings.from_env()
    monkeypatch.setenv("BIJLISMART_DEFAULT_LOAD_KW", "1")
    monkeypatch.setenv("BIJLISMART_DEFAULT_CATEGORY", "industrial")
    with pytest.raises(ValueError):
        Settings.from_env()


def test_settings_tariff_env_overrides(monkeypatch):
    monkeypatch.setenv("BIJLISMART_FPA_PKR_PER_UNIT", "1.25")
    tariff = Settings().tariff_for("unprotected")
    assert tariff.fpa_pkr_per_unit == 1.25
    monkeypatch.setenv("BIJLISMART_FPA_PKR_PER_UNIT", "xyz")
    with pytest.raises(ValueError):
        Settings().tariff_for("unprotected")
