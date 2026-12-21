"""Runtime configuration from environment variables (all optional)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from .models import ConsumerCategory, Tariff
from .tariffs import default_tariff


@dataclass
class Settings:
    project_name: str = "BijliSmart Bill Analyzer"
    currency: str = "PKR"
    default_category: str = "unprotected"
    default_load_kw: float = 1.0

    @classmethod
    def from_env(cls) -> "Settings":
        load_raw = os.getenv("BIJLISMART_DEFAULT_LOAD_KW")
        try:
            load = float(load_raw) if load_raw is not None else cls.default_load_kw
        except ValueError as exc:
            raise ValueError(
                f"BIJLISMART_DEFAULT_LOAD_KW must be a number, got {load_raw!r}") from exc
        category = os.getenv("BIJLISMART_DEFAULT_CATEGORY", cls.default_category)
        ConsumerCategory.parse(category)  # validate early
        return cls(
            project_name=os.getenv("BIJLISMART_PROJECT_NAME", cls.project_name),
            currency=os.getenv("BIJLISMART_CURRENCY", cls.currency),
            default_category=category.lower(),
            default_load_kw=load,
        )

    def tariff_for(self, category: str | ConsumerCategory | None = None) -> Tariff:
        """Default tariff with optional env overrides for FPA / GST.

        BIJLISMART_FPA_PKR_PER_UNIT and BIJLISMART_GST_PCT let a deployment
        track the current month's FPA without code changes.
        """
        tariff = default_tariff(category or self.default_category)
        overrides = {
            "fpa_pkr_per_unit": "BIJLISMART_FPA_PKR_PER_UNIT",
            "gst_pct": "BIJLISMART_GST_PCT",
            "surcharge_pkr_per_unit": "BIJLISMART_SURCHARGE_PKR_PER_UNIT",
        }
        for field_name, env_name in overrides.items():
            raw = os.getenv(env_name)
            if raw is not None:
                try:
                    setattr(tariff, field_name, float(raw))
                except ValueError as exc:
                    raise ValueError(f"{env_name} must be a number, got {raw!r}") from exc
        return tariff
