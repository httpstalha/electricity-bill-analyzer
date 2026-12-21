import pytest

from bijlismart.billing import calculate_bill
from bijlismart.service import sample_usages
from bijlismart.tariffs import default_tariff


@pytest.fixture()
def unprotected():
    return default_tariff("unprotected")


@pytest.fixture()
def protected():
    return default_tariff("protected")


@pytest.fixture()
def commercial():
    return default_tariff("commercial")


@pytest.fixture()
def sample_bill():
    return calculate_bill(320, "unprotected", 2.0)


@pytest.fixture()
def usages():
    return sample_usages()
