from __future__ import annotations

from dhis2_climate_indicator_manager.domain.models import DataElementSummary
from dhis2_climate_indicator_manager.utils.pandas_utils import data_values_to_frame, pivot_climate_data


def test_pivot_climate_data_maps_aliases() -> None:
    data_values = [
        {"period": "202501", "orgUnit": "OU_001", "dataElement": "DE1", "value": "30.2"},
        {"period": "202501", "orgUnit": "OU_001", "dataElement": "DE2", "value": "71.5"},
    ]
    data_elements = {
        "DE1": DataElementSummary(id="DE1", name="Temperature Mean"),
        "DE2": DataElementSummary(id="DE2", name="Relative Humidity"),
    }
    aliases = {
        "temperature_mean": ["temperature mean"],
        "relative_humidity": ["relative humidity"],
    }

    raw_frame = data_values_to_frame(data_values, data_elements)
    pivot_frame, mapping = pivot_climate_data(raw_frame, aliases)

    assert raw_frame.shape[0] == 2
    assert pivot_frame.loc[0, "temperature_mean"] == 30.2
    assert pivot_frame.loc[0, "relative_humidity"] == 71.5
    assert mapping["temperature_mean"] == "Temperature Mean"


def test_empty_data_values_keep_expected_columns() -> None:
    raw_frame = data_values_to_frame([], {})
    pivot_frame, mapping = pivot_climate_data(raw_frame, {"temperature_mean": ["temperature mean"]})

    assert list(raw_frame.columns) == ["period", "org_unit", "data_element_id", "data_element_name", "value"]
    assert list(pivot_frame.columns) == ["period", "org_unit"]
    assert mapping == {}


def test_pivot_climate_data_handles_unmatched_data_elements() -> None:
    data_values = [
        {"period": "202501", "orgUnit": "OU_001", "dataElement": "DE1", "value": "30.2"},
    ]
    data_elements = {"DE1": DataElementSummary(id="DE1", name="Unmapped Element")}

    raw_frame = data_values_to_frame(data_values, data_elements)
    pivot_frame, mapping = pivot_climate_data(raw_frame, {"temperature_mean": ["temperature mean"]})

    assert list(pivot_frame.columns) == ["period", "org_unit"]
    assert mapping == {}
