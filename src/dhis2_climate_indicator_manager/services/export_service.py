"""Excel export of workflow results."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd

from dhis2_climate_indicator_manager.domain.models import WorkflowResult


class ExportService:
    def export_run(self, export_path: Path, result: WorkflowResult) -> Path:
        export_path.parent.mkdir(parents=True, exist_ok=True)
        with pd.ExcelWriter(export_path, engine="openpyxl") as writer:
            self._write_workbook(writer, result)
        return export_path

    def export_run_bytes(self, result: WorkflowResult) -> bytes:
        buffer = BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            self._write_workbook(writer, result)
        buffer.seek(0)
        return buffer.getvalue()

    @staticmethod
    def _write_workbook(writer: pd.ExcelWriter, result: WorkflowResult) -> None:
        result.raw_dataframe.to_excel(writer, index=False, sheet_name="Raw Data")
        result.calculated_dataframe.to_excel(writer, index=False, sheet_name="Calculated Data")
        pd.DataFrame(
            [
                {
                    "dataset": result.stats.dataset_name,
                    "periods": ", ".join(result.stats.periods),
                    "downloaded_records": result.stats.downloaded_records,
                    "indicators_calculated": ", ".join(result.stats.indicators_calculated),
                    "indicators_uploaded": result.stats.indicators_uploaded,
                    "created_data_elements": ", ".join(result.stats.created_data_elements),
                    "execution_seconds": result.stats.execution_seconds,
                }
            ]
        ).to_excel(writer, index=False, sheet_name="Summary")
