from __future__ import annotations

import logging

import pandas as pd

from dhis2_climate_indicator_manager.indicators.calculator import IndicatorCalculator
from dhis2_climate_indicator_manager.indicators.formula_models import IndicatorDefinition, IndicatorMetadata


def build_indicator(
    indicator_id: str,
    expression: str,
    required_inputs: list[str],
    depends_on: list[str] | None = None,
) -> IndicatorDefinition:
    return IndicatorDefinition(
        id=indicator_id,
        name=indicator_id.replace("_", " ").title(),
        short_name=indicator_id.upper(),
        description="test",
        expression=expression,
        required_inputs=required_inputs,
        depends_on=depends_on or [],
        metadata=IndicatorMetadata(code=f"CODE_{indicator_id.upper()}", description="test"),
    )


def test_calculator_generates_indicator_columns() -> None:
    dataframe = pd.DataFrame(
        {
            "period": ["202501"],
            "org_unit": ["OU_001"],
            "temperature_mean": [30.0],
            "relative_humidity": [70.0],
            "dew_point": [24.0],
        }
    )
    indicators = [
        build_indicator(
            "thi",
            "temperature_mean - ((0.55 - 0.0055*relative_humidity) * (temperature_mean - 14.5))",
            ["temperature_mean", "relative_humidity"],
        ),
        build_indicator("dew_point_depression", "temperature_mean - dew_point", ["temperature_mean", "dew_point"]),
    ]
    calculator = IndicatorCalculator(logging.getLogger("test"))

    result = calculator.calculate(dataframe, indicators)

    assert "thi" in result.dataframe.columns
    assert "dew_point_depression" in result.dataframe.columns
    assert result.warnings == []


def test_calculator_skips_missing_inputs() -> None:
    dataframe = pd.DataFrame(
        {
            "period": ["202501"],
            "org_unit": ["OU_001"],
            "temperature_mean": [30.0],
        }
    )
    indicators = [
        build_indicator("thi", "temperature_mean + relative_humidity", ["temperature_mean", "relative_humidity"])
    ]
    calculator = IndicatorCalculator(logging.getLogger("test"))

    result = calculator.calculate(dataframe, indicators)

    assert "thi" not in result.dataframe.columns
    assert result.warnings
