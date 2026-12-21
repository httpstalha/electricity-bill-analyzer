import pytest

from bijlismart.models import (
    ApplianceUsage,
    ConsumerCategory,
    Slab,
    SlabMode,
    Tariff,
)
from bijlismart.tariffs import DISCLAIMER, all_default_tariffs, default_tariff


def test_category_parse():
    assert ConsumerCategory.parse(" Protected ") is ConsumerCategory.PROTECTED
    assert ConsumerCategory.parse("commercial") is ConsumerCategory.COMMERCIAL


def test_category_parse_invalid():
    with pytest.raises(ValueError):
        ConsumerCategory.parse("industrial")


def test_default_tariffs_all_categories():
    tariffs = all_default_tariffs()
    assert set(tariffs) == {"protected", "unprotected", "commercial"}


def test_default_tariff_is_editable_copy():
    first = default_tariff("unprotected")
    first.fpa_pkr_per_unit = 99
    assert default_tariff("unprotected").fpa_pkr_per_unit == 0


def test_disclaimer_mentions_illustrative():
    assert "illustrative" in DISCLAIMER.lower()
    assert "not" in DISCLAIMER.lower()


def test_protected_is_progressive_unprotected_whole(protected, unprotected):
    assert protected.mode is SlabMode.PROGRESSIVE
    assert unprotected.mode is SlabMode.WHOLE


def test_thresholds(unprotected):
    assert unprotected.thresholds == [100, 200, 300, 400, 500, 600, 700]


def test_rate_for_total(unprotected):
    assert unprotected.rate_for_total(100) == 22.0
    assert unprotected.rate_for_total(101) == 28.0
    assert unprotected.rate_for_total(5000) == 45.0


def test_slab_validation():
    with pytest.raises(ValueError):
        Slab(100, -1)
    with pytest.raises(ValueError):
        Slab(0, 10)


def test_tariff_requires_open_ended_last_slab():
    with pytest.raises(ValueError):
        Tariff(category=ConsumerCategory.PROTECTED, slabs=(Slab(100, 5.0),))


def test_tariff_requires_increasing_bounds():
    with pytest.raises(ValueError):
        Tariff(category=ConsumerCategory.PROTECTED,
               slabs=(Slab(200, 5.0), Slab(100, 6.0), Slab(None, 7.0)))


def test_tariff_rejects_negative_charges():
    with pytest.raises(ValueError):
        Tariff(category=ConsumerCategory.PROTECTED,
               slabs=(Slab(None, 5.0),), gst_pct=-1)


def test_tariff_as_dict(unprotected):
    data = unprotected.as_dict()
    assert data["category"] == "unprotected"
    assert data["mode"] == "whole"
    assert data["slabs"][-1]["upper_units"] is None


def test_appliance_usage_monthly_units():
    usage = ApplianceUsage("fan", 75, quantity=4, hours_per_day=10,
                           days_per_month=30)
    assert usage.monthly_units == pytest.approx(90.0)


@pytest.mark.parametrize("kwargs", [
    {"name": " ", "watts": 100},
    {"name": "x", "watts": 0},
    {"name": "x", "watts": 100, "quantity": 0},
    {"name": "x", "watts": 100, "hours_per_day": 25},
    {"name": "x", "watts": 100, "days_per_month": 0},
    {"name": "x", "watts": 100, "days_per_month": 32},
])
def test_appliance_usage_validation(kwargs):
    with pytest.raises(ValueError):
        ApplianceUsage(**kwargs)
