import pytest

from bijlismart.billing import calculate_bill, energy_charge, marginal_rate
from bijlismart.models import ConsumerCategory, Slab, SlabMode, Tariff
from bijlismart.tariffs import default_tariff


def test_whole_mode_energy_charge(unprotected):
    amount, lines = energy_charge(150, unprotected)
    assert amount == pytest.approx(150 * 28.0)
    assert len(lines) == 1


def test_whole_mode_reprices_all_units(unprotected):
    # 200 units at PKR 28; 201 units ALL at PKR 33 — the cliff.
    assert energy_charge(200, unprotected)[0] == pytest.approx(5600)
    assert energy_charge(201, unprotected)[0] == pytest.approx(201 * 33.0)


def test_progressive_mode_blocks(protected):
    amount, lines = energy_charge(250, protected)
    assert amount == pytest.approx(100 * 8 + 100 * 11 + 50 * 14)
    assert len(lines) == 3


def test_progressive_first_block_only(protected):
    assert energy_charge(50, protected)[0] == pytest.approx(400)


def test_zero_units_energy(protected):
    amount, lines = energy_charge(0, protected)
    assert amount == 0
    assert lines


def test_bill_total_is_sum_of_lines(sample_bill):
    assert sample_bill.total_pkr == pytest.approx(
        sum(line.amount_pkr for line in sample_bill.lines), abs=0.01)


def test_bill_increases_with_units():
    totals = [calculate_bill(u, "unprotected", 1.0).total_pkr
              for u in (50, 100, 200, 300, 500, 800)]
    assert totals == sorted(totals)


def test_effective_rate_above_slab_rate(sample_bill):
    # Taxes/surcharges/fixed charges push all-in rate above energy rate.
    assert sample_bill.effective_rate_pkr > sample_bill.slab_rate_pkr
    assert sample_bill.effective_rate_pkr == pytest.approx(
        sample_bill.total_pkr / 320)


def test_fixed_charge_scales_with_load():
    low = calculate_bill(300, "commercial", 1.0)
    high = calculate_bill(300, "commercial", 5.0)
    assert high.fixed_charge_pkr - low.fixed_charge_pkr == pytest.approx(4 * 500)


def test_fpa_positive_and_negative(unprotected):
    base = calculate_bill(300, tariff=unprotected).total_pkr
    up_tariff = default_tariff("unprotected")
    up_tariff.fpa_pkr_per_unit = 2.0
    down_tariff = default_tariff("unprotected")
    down_tariff.fpa_pkr_per_unit = -1.0
    assert calculate_bill(300, tariff=up_tariff).total_pkr > base
    assert calculate_bill(300, tariff=down_tariff).total_pkr < base


def test_gst_applied(unprotected):
    no_gst = default_tariff("unprotected")
    no_gst.gst_pct = 0
    assert (calculate_bill(300, tariff=unprotected).total_pkr
            > calculate_bill(300, tariff=no_gst).total_pkr)


def test_ptv_and_meter_rent_lines(sample_bill):
    names = [line.name for line in sample_bill.lines]
    assert "PTV fee" in names
    assert "Meter rent" in names
    assert "Fixed charge" in names
    assert "Surcharge" in names


def test_zero_units_bill_only_fixed():
    bill = calculate_bill(0, "unprotected", 1.0)
    assert bill.energy_charge_pkr == 0
    assert bill.total_pkr > 0  # fixed + meter rent + PTV (+GST on fixed part)
    assert bill.effective_rate_pkr == 0
    assert any("Zero units" in w for w in bill.warnings)


def test_marginal_rate_includes_taxes(unprotected):
    rate = marginal_rate(250, unprotected, 1.0)
    # slab 33 + surcharge 3, plus GST 18% and duty 1.5% on energy part
    assert rate > 36.0
    assert rate == pytest.approx((33 + 3) * 1.18 + 33 * 0.015, abs=0.01)


def test_marginal_rate_spikes_at_cliff(unprotected):
    normal = marginal_rate(250, unprotected, 1.0)
    at_cliff = marginal_rate(200, unprotected, 1.0)  # unit 201 re-prices all
    assert at_cliff > 10 * normal


def test_cliff_warning_near_threshold():
    bill = calculate_bill(195, "unprotected", 1.0)
    assert bill.next_threshold_units == 200
    assert bill.units_to_next_threshold == 5
    assert bill.cliff_cost_pkr > 1000
    assert any("Slab cliff" in w for w in bill.warnings)


def test_no_cliff_warning_far_from_threshold():
    bill = calculate_bill(150, "unprotected", 1.0)
    assert not any("Slab cliff" in w for w in bill.warnings)


def test_protected_high_usage_warning():
    bill = calculate_bill(350, "protected", 1.0)
    assert any("protected" in w.lower() for w in bill.warnings)


def test_commercial_bill_higher_than_residential():
    assert (calculate_bill(300, "commercial", 2.0).total_pkr
            > calculate_bill(300, "unprotected", 2.0).total_pkr)


def test_protected_cheaper_than_unprotected():
    assert (calculate_bill(150, "protected", 1.0).total_pkr
            < calculate_bill(150, "unprotected", 1.0).total_pkr)


def test_custom_tariff():
    tariff = Tariff(category=ConsumerCategory.UNPROTECTED,
                    mode=SlabMode.WHOLE, slabs=(Slab(None, 10.0),),
                    gst_pct=0, electricity_duty_pct=0)
    bill = calculate_bill(100, tariff=tariff)
    assert bill.total_pkr == pytest.approx(1000)


def test_negative_units_rejected():
    with pytest.raises(ValueError):
        calculate_bill(-5, "unprotected", 1.0)


def test_bad_load_rejected():
    with pytest.raises(ValueError):
        calculate_bill(100, "unprotected", 0)


def test_bill_as_dict_keys(sample_bill):
    data = sample_bill.as_dict()
    for key in ("units", "category", "lines", "total_pkr",
                "effective_rate_pkr", "marginal_rate_pkr", "warnings"):
        assert key in data
    assert data["category"] == "unprotected"
