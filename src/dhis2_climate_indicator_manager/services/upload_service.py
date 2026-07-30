"""Upload calculated values back into DHIS2."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable

import pandas as pd

from dhis2_climate_indicator_manager.clients.dhis2_client import DHIS2Client
from dhis2_climate_indicator_manager.config.models import AppSettings
from dhis2_climate_indicator_manager.domain.models import UploadReport
from dhis2_climate_indicator_manager.utils.chunking import chunked


class UploadService:
    def __init__(self, client: DHIS2Client, settings: AppSettings, logger: logging.Logger) -> None:
        self.client = client
        self.settings = settings
        self.logger = logger

    def upload_data_values(
        self,
        upload_frame: pd.DataFrame,
        category_option_combo_id: str,
        attribute_option_combo_id: str,
        progress_callback: Callable[[str, int], None] | None = None,
    ) -> UploadReport:
        if upload_frame.empty:
            return UploadReport(uploaded=0, failed=0, chunk_count=0, rolled_back=False)

        records = [
            {
                "dataElement": row["data_element_id"],
                "period": row["period"],
                "orgUnit": row["org_unit"],
                "categoryOptionCombo": category_option_combo_id,
                "attributeOptionCombo": attribute_option_combo_id,
                "value": round(float(row["value"]), 4),
            }
            for row in upload_frame.to_dict(orient="records")
        ]
        chunks = chunked(records, self.settings.application.chunk_size)
        successful_records: list[dict[str, str | float]] = []
        failures: list[str] = []
        completed_chunks = 0

        def upload_chunk(chunk: list[dict[str, str | float]]) -> int:
            self.client.post("/api/dataValueSets", {"dataValues": chunk})
            return len(chunk)

        try:
            with ThreadPoolExecutor(max_workers=self.settings.application.max_workers) as executor:
                future_map = {executor.submit(upload_chunk, chunk): chunk for chunk in chunks}
                for future in as_completed(future_map):
                    chunk = future_map[future]
                    uploaded_count = future.result()
                    successful_records.extend(chunk)
                    completed_chunks += 1
                    if progress_callback is not None:
                        progress_callback(
                            f"Uploaded chunk {completed_chunks}/{len(chunks)}",
                            int((completed_chunks / len(chunks)) * 100),
                        )
                    self.logger.info("Uploaded chunk with %s records", uploaded_count)
        except Exception as exc:
            failures.append(str(exc))
            self.logger.exception("Upload failed. Starting rollback.")
            rolled_back = self._rollback(successful_records)
            return UploadReport(
                uploaded=len(successful_records),
                failed=len(records) - len(successful_records),
                chunk_count=len(chunks),
                rolled_back=rolled_back,
                failures=failures,
            )

        return UploadReport(
            uploaded=len(records),
            failed=0,
            chunk_count=len(chunks),
            rolled_back=False,
        )

    def _rollback(self, records: list[dict[str, str | float]]) -> bool:
        try:
            for record in records:
                self.client.delete(
                    "/api/dataValues",
                    params={
                        "de": record["dataElement"],
                        "pe": record["period"],
                        "ou": record["orgUnit"],
                        "co": record["categoryOptionCombo"],
                        "ao": record["attributeOptionCombo"],
                    },
                )
            return True
        except Exception:
            self.logger.exception("Rollback failed.")
            return False
