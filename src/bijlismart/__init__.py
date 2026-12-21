"""BijliSmart — Pakistani electricity bill analyzer.

Explains slab tariffs and the slab cliff, taxes/FPA, appliance costs,
savings, generator/UPS/solar comparison and next-month forecasting.
Default tariff tables are illustrative and editable, not official rates.
"""

__version__ = "0.1.0"

from .billing import calculate_bill
from .models import ConsumerCategory, Tariff
from .service import estimate_bill, full_analysis

__all__ = [
    "ConsumerCategory",
    "Tariff",
    "calculate_bill",
    "estimate_bill",
    "full_analysis",
    "__version__",
]
