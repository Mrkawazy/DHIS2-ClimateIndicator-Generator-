"""Indicator availability detection and calculation engine."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sympy import Symbol, lambdify
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from dhis2_climate_indicator_manager.indicators.dependency_engine import DependencyEngine
from dhis2_climate_indicator_manager.indicators.formula_models import IndicatorDefinition
from dhis2_climate_indicator_manager.utils.pandas_utils import upload_frame_from_wide_data

FORMULA_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)
FORMULA_FUNCTIONS = {
    "arctan": "atan",
}


@dataclass(slots=True)
class CalculationOutcome:
    dataframe: pd.DataFrame
    upload_frame: pd.DataFrame
    calculated_indicators: list[IndicatorDefinition]
    warnings: list[str]


class IndicatorCalculator:
    def __init__(self, logger: logging.Logger) -> None:
        self.logger = logger
        self.dependency_engine = DependencyEngine()

    def determine_calculable_indicators(
        self,
        dataframe: pd.DataFrame,
        indicators: list[IndicatorDefinition],
    ) -> tuple[list[IndicatorDefinition], list[str]]:
        available_columns = set(dataframe.columns)
        warnings: list[str] = []
        selected: list[IndicatorDefinition] = []
        selected_ids: set[str] = set()

        for indicator in self.dependency_engine.resolve_order([item for item in indicators if item.enabled]):
            missing_inputs = [item for item in indicator.required_inputs if item not in available_columns]
            missing_dependencies = [item for item in indicator.depends_on if item not in selected_ids]
            if missing_inputs or missing_dependencies:
                warnings.append(
                    f"Skipped {indicator.name}: missing inputs={missing_inputs or '[]'}, dependencies={missing_dependencies or '[]'}"
                )
                continue
            selected.append(indicator)
            selected_ids.add(indicator.id)
            available_columns.add(indicator.id)

        return selected, warnings

    def calculate(
        self,
        dataframe: pd.DataFrame,
        indicators: list[IndicatorDefinition],
        indicator_id_to_data_element_id: dict[str, str] | None = None,
    ) -> CalculationOutcome:
        working = dataframe.copy()
        selected, warnings = self.determine_calculable_indicators(working, indicators)

        for indicator in selected:
            expression = parse_formula(indicator.expression, working.columns)
            symbols = sorted((str(symbol) for symbol in expression.free_symbols), key=str)
            function = lambdify(symbols, expression, modules=["numpy"])
            arguments = [working[column].to_numpy(dtype=float) for column in symbols]
            self.logger.info("Calculating indicator %s using columns %s", indicator.id, symbols)
            try:
                result = function(*arguments)
                working[indicator.id] = np.asarray(result, dtype=float)
            except Exception as exc:
                msg = f"Failed to calculate {indicator.name}: {exc}"
                self.logger.exception(msg)
                raise ValueError(msg) from exc

        upload_frame = pd.DataFrame(columns=["period", "org_unit", "indicator_key", "data_element_id", "value"])
        if indicator_id_to_data_element_id:
            upload_frame = upload_frame_from_wide_data(working, indicator_id_to_data_element_id)
        return CalculationOutcome(
            dataframe=working,
            upload_frame=upload_frame,
            calculated_indicators=selected,
            warnings=warnings,
        )


def _normalize_formula(expression: str) -> str:
    normalized = (
        expression.replace("\u2212", "-")
        .replace("\u00d7", "*")
        .replace("\u00f7", "/")
    )
    for source, target in FORMULA_FUNCTIONS.items():
        normalized = normalized.replace(f"{source}(", f"{target}(")
    return normalized


def parse_formula(expression: str, symbols: list[str] | set[str] | pd.Index | None = None):
    local_dict = {symbol: Symbol(symbol) for symbol in symbols} if symbols is not None else {}
    return parse_expr(
        _normalize_formula(expression),
        local_dict=local_dict,
        transformations=FORMULA_TRANSFORMATIONS,
    )
