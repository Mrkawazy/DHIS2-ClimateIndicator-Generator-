"""DataFrame transformation utilities."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from dhis2_climate_indicator_manager.domain.models import DataElementSummary

RAW_DATA_COLUMNS = ["period", "org_unit", "data_element_id", "data_element_name", "value"]
PIVOT_INDEX_COLUMNS = ["period", "org_unit"]


def normalize_text(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
    return re.sub(r"\s+", " ", normalized)


def identify_variable(name: str, aliases: dict[str, list[str]]) -> str | None:
    normalized_name = normalize_text(name)
    matches: list[tuple[int, str]] = []
    for canonical_name, candidates in aliases.items():
        candidate_set = [canonical_name.replace("_", " "), *candidates]
        for candidate in map(normalize_text, candidate_set):
            if candidate and candidate in normalized_name:
                matches.append((len(candidate), canonical_name))
    if not matches:
        return None
    # Data-element names such as "Max air temperature" also contain the
    # generic phrase "air temperature". Prefer the most specific alias.
    return max(matches, key=lambda match: match[0])[1]


def data_values_to_frame(
    data_values: list[dict[str, Any]],
    data_elements: dict[str, DataElementSummary],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for item in data_values:
        data_element_id = item.get("dataElement")
        data_element = data_elements.get(data_element_id)
        rows.append(
            {
                "period": item.get("period"),
                "org_unit": item.get("orgUnit"),
                "data_element_id": data_element_id,
                "data_element_name": data_element.name if data_element else data_element_id,
                "value": pd.to_numeric(item.get("value"), errors="coerce"),
            }
        )
    return pd.DataFrame(rows, columns=RAW_DATA_COLUMNS)


def pivot_climate_data(
    dataframe: pd.DataFrame,
    aliases: dict[str, list[str]],
) -> tuple[pd.DataFrame, dict[str, str]]:
    if dataframe.empty:
        return pd.DataFrame(columns=PIVOT_INDEX_COLUMNS), {}

    missing_columns = [column for column in RAW_DATA_COLUMNS if column not in dataframe.columns]
    if missing_columns:
        msg = f"Cannot pivot climate data because required columns are missing: {missing_columns}"
        raise ValueError(msg)

    working = dataframe.copy()
    working["canonical_variable"] = working["data_element_name"].map(
        lambda value: identify_variable(str(value), aliases)
    )
    filtered = working.dropna(subset=["canonical_variable"]) 
    if filtered.empty:
        return pd.DataFrame(columns=PIVOT_INDEX_COLUMNS), {}

    mapping = (
        filtered[["canonical_variable", "data_element_name"]]
        .drop_duplicates()
        .set_index("canonical_variable")["data_element_name"]
        .to_dict()
    )
    pivot = (
        filtered.pivot_table(
            index=["period", "org_unit"],
            columns="canonical_variable",
            values="value",
            aggfunc="mean",
        )
        .reset_index()
        .sort_values(["period", "org_unit"])
    )
    pivot.columns.name = None
    return pivot, mapping


def upload_frame_from_wide_data(
    dataframe: pd.DataFrame,
    indicator_column_to_id: dict[str, str],
) -> pd.DataFrame:
    indicator_columns = [column for column in dataframe.columns if column in indicator_column_to_id]
    melted = dataframe.melt(
        id_vars=["period", "org_unit"],
        value_vars=indicator_columns,
        var_name="indicator_key",
        value_name="value",
    )
    filtered = melted.dropna(subset=["value"]).copy()
    filtered["data_element_id"] = filtered["indicator_key"].map(indicator_column_to_id)
    return filtered[["period", "org_unit", "indicator_key", "data_element_id", "value"]]
