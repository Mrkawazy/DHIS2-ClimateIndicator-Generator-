from __future__ import annotations

import json
from pathlib import Path

from dhis2_climate_indicator_manager.utils.pandas_utils import identify_variable


def test_era5_land_temperature_aliases_choose_the_specific_measurement() -> None:
    settings = json.loads(Path("settings.json").read_text(encoding="utf-8"))
    aliases = settings["variable_aliases"]

    assert identify_variable("Air temperature (ERA5-Land)", aliases) == "temperature_mean"
    assert identify_variable("Max air temperature (ERA5-Land)", aliases) == "temperature_max"
    assert identify_variable("Min temperature (ERA5-Land)", aliases) == "temperature_min"
    assert identify_variable("Relative humidity (ERA5-Land)", aliases) == "relative_humidity"
