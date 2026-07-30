"""High-level orchestration of the DHIS2 climate workflow."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable

from dhis2_climate_indicator_manager.domain.models import (
    ExecutionStats,
    MetadataCreationResult,
    SelectionContext,
    UploadReport,
    WorkflowResult,
)
from dhis2_climate_indicator_manager.indicators.calculator import IndicatorCalculator
from dhis2_climate_indicator_manager.indicators.formula_repository import FormulaRepository
from dhis2_climate_indicator_manager.infrastructure.repositories.run_history_repository import (
    RunHistoryRepository,
)
from dhis2_climate_indicator_manager.services.analytics_service import AnalyticsService
from dhis2_climate_indicator_manager.services.completion_service import CompletionService
from dhis2_climate_indicator_manager.services.data_download_service import DataDownloadService
from dhis2_climate_indicator_manager.services.metadata_service import MetadataService
from dhis2_climate_indicator_manager.services.upload_service import UploadService


class WorkflowOrchestrator:
    def __init__(
        self,
        formula_repository: FormulaRepository,
        formula_path: Path,
        metadata_service: MetadataService,
        download_service: DataDownloadService,
        calculator: IndicatorCalculator,
        upload_service: UploadService,
        completion_service: CompletionService,
        analytics_service: AnalyticsService,
        run_history_repository: RunHistoryRepository,
        logger: logging.Logger,
        trigger_analytics: bool,
    ) -> None:
        self.formula_repository = formula_repository
        self.formula_path = formula_path
        self.metadata_service = metadata_service
        self.download_service = download_service
        self.calculator = calculator
        self.upload_service = upload_service
        self.completion_service = completion_service
        self.analytics_service = analytics_service
        self.run_history_repository = run_history_repository
        self.logger = logger
        self.trigger_analytics = trigger_analytics

    def run(
        self,
        selection: SelectionContext,
        progress: Callable[[str, int, str], None] | None = None,
        publish: bool = True,
    ) -> WorkflowResult:
        started_at = datetime.now(UTC)

        self._emit(progress, "Loading dataset metadata", 5, "metadata")
        dataset_data_elements = self.metadata_service.get_dataset_data_elements(selection.dataset.id)

        self._emit(progress, "Downloading climate data", 20, "download")
        raw_dataframe, pivot_dataframe, mapping = self.download_service.download_dataset_values(
            selection,
            dataset_data_elements,
        )
        warnings: list[str] = []
        if raw_dataframe.empty:
            warnings.append(
                "No DHIS2 data values were found for the selected dataset, facilities, and periods."
            )
        elif not mapping:
            warnings.append(
                "DHIS2 data values were found, but none matched the configured climate variable aliases."
            )

        self._emit(progress, "Loading formula catalog", 35, "formula")
        indicators = self.formula_repository.load(self.formula_path)
        indicator_by_id = {indicator.id: indicator for indicator in indicators}
        indicator_by_id.update({indicator.id: indicator for indicator in selection.custom_indicators})
        indicators = list(indicator_by_id.values())
        if selection.indicator_ids is not None:
            indicators = [indicator for indicator in indicators if indicator.id in selection.indicator_ids]

        calculable_indicators, calculator_warnings = self.calculator.determine_calculable_indicators(
            pivot_dataframe,
            indicators,
        )
        warnings.extend(calculator_warnings)
        indicator_data_elements = {}
        metadata_result = MetadataCreationResult()
        if publish:
            self._emit(progress, "Ensuring indicator metadata", 50, "metadata")
            indicator_data_elements, metadata_result = self.metadata_service.ensure_indicator_data_elements(
                selection.dataset.id,
                calculable_indicators,
                dataset_data_elements,
            )
        self._emit(progress, "Calculating indicators", 65, "calculation")
        calculation = self.calculator.calculate(
            pivot_dataframe,
            indicators,
            {key: value.id for key, value in indicator_data_elements.items()},
        )
        warnings.extend(calculation.warnings)

        upload_report = UploadReport(uploaded=0, failed=0, chunk_count=0, rolled_back=False)
        if publish:
            coc_id, aoc_id = self.metadata_service.get_default_option_combo_ids()
            self._emit(progress, "Uploading indicator values", 80, "upload")
            upload_report = self.upload_service.upload_data_values(
                calculation.upload_frame,
                coc_id,
                aoc_id,
                progress_callback=(lambda message, pct: self._emit(progress, message, 80 + int(pct * 0.15), "upload")),
            )

            if upload_report.failed:
                msg = "; ".join(upload_report.failures) or "Upload failed."
                raise RuntimeError(msg)

            self._emit(progress, "Completing dataset", 96, "completion")
            self.completion_service.complete_dataset(selection, aoc_id)

            if self.trigger_analytics:
                self._emit(progress, "Triggering analytics refresh", 98, "analytics")
                analytics_warning = self.analytics_service.trigger()
                if analytics_warning:
                    warnings.append(analytics_warning)

        finished_at = datetime.now(UTC)
        stats = ExecutionStats(
            dataset_name=selection.dataset.display_name,
            periods=[item.id for item in selection.periods],
            downloaded_records=len(raw_dataframe),
            indicators_calculated=[item.name for item in calculation.calculated_indicators],
            indicators_uploaded=upload_report.uploaded,
            created_data_elements=[item.name for item in metadata_result.created_data_elements],
            warnings=warnings,
            started_at=started_at,
            finished_at=finished_at,
            execution_seconds=(finished_at - started_at).total_seconds(),
        )
        self.run_history_repository.save(stats)
        self._emit(progress, "Workflow completed", 100, "done")
        return WorkflowResult(
            stats=stats,
            raw_dataframe=raw_dataframe,
            calculated_dataframe=calculation.dataframe,
            metadata_result=metadata_result,
            upload_report=upload_report,
        )

    @staticmethod
    def _emit(
        callback: Callable[[str, int, str], None] | None,
        message: str,
        percent: int,
        phase: str,
    ) -> None:
        if callback is not None:
            callback(message, min(percent, 100), phase)
