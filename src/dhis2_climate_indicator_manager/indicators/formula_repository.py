"""Repository for loading indicator formula definitions."""

from __future__ import annotations

from pathlib import Path

from dhis2_climate_indicator_manager.config.loader import ConfigLoader
from dhis2_climate_indicator_manager.indicators.formula_models import IndicatorCatalog, IndicatorDefinition


class FormulaRepository:
    def __init__(self, loader: ConfigLoader) -> None:
        self.loader = loader

    def load(self, path: Path) -> list[IndicatorDefinition]:
        payload = self.loader.load_json(path)
        catalog = IndicatorCatalog.model_validate(payload)
        return catalog.indicators
