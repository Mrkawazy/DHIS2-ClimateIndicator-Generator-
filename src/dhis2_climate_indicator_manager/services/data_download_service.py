"""Download and transform DHIS2 data values."""

from __future__ import annotations

import logging

import pandas as pd

from dhis2_climate_indicator_manager.clients.dhis2_client import DHIS2Client
from dhis2_climate_indicator_manager.config.models import AppSettings
from dhis2_climate_indicator_manager.domain.models import DataElementSummary, SelectionContext
from dhis2_climate_indicator_manager.utils.chunking import chunked
from dhis2_climate_indicator_manager.utils.pandas_utils import data_values_to_frame, pivot_climate_data


class DataDownloadService:
    def __init__(self, client: DHIS2Client, settings: AppSettings, logger: logging.Logger) -> None:
        self.client = client
        self.settings = settings
        self.logger = logger

    def download_dataset_values(
        self,
        selection: SelectionContext,
        data_elements: dict[str, DataElementSummary],
    ) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, str]]:
        org_unit_ids = [item.id for item in selection.organisation_units]
        period_ids = [item.id for item in selection.periods]
        chunk_size = self.settings.dhis2.data_value_query_org_unit_chunk_size
        org_unit_chunks = chunked(org_unit_ids, chunk_size)

        aggregated_data_values: list[dict] = []
        total_chunks = len(org_unit_chunks)
        for index, org_unit_chunk in enumerate(org_unit_chunks, start=1):
            params: dict[str, str | list[str]] = {
                "dataSet": selection.dataset.id,
                "orgUnit": org_unit_chunk,
                "period": period_ids,
            }
            payload = self.client.get("/api/dataValueSets", params=params)
            chunk_values = payload.get("dataValues", [])
            aggregated_data_values.extend(chunk_values)
            self.logger.info(
                "Downloaded chunk %s/%s: %s data values from %s org units",
                index,
                total_chunks,
                len(chunk_values),
                len(org_unit_chunk),
            )

        raw = data_values_to_frame(aggregated_data_values, data_elements)
        pivot, mapping = pivot_climate_data(raw, self.settings.variable_aliases)
        self.logger.info(
            "Downloaded %s raw records across %s chunks and identified %s climate variables",
            len(raw),
            total_chunks,
            len(mapping),
        )
        return raw, pivot, mapping