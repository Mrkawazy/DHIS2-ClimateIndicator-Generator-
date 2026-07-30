"""Application bootstrap and dependency wiring."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path

from dhis2_climate_indicator_manager.clients.dhis2_client import DHIS2Client
from dhis2_climate_indicator_manager.config.loader import ConfigLoader
from dhis2_climate_indicator_manager.config.models import AppSettings
from dhis2_climate_indicator_manager.indicators.calculator import IndicatorCalculator
from dhis2_climate_indicator_manager.indicators.formula_repository import FormulaRepository
from dhis2_climate_indicator_manager.infrastructure.database import DatabaseManager
from dhis2_climate_indicator_manager.infrastructure.logging import configure_logging
from dhis2_climate_indicator_manager.infrastructure.repositories.run_history_repository import (
    RunHistoryRepository,
)
from dhis2_climate_indicator_manager.infrastructure.repositories.settings_repository import (
    SettingsRepository,
)
from dhis2_climate_indicator_manager.services.analytics_service import AnalyticsService
from dhis2_climate_indicator_manager.services.auth_service import AuthService
from dhis2_climate_indicator_manager.services.completion_service import CompletionService
from dhis2_climate_indicator_manager.services.data_download_service import DataDownloadService
from dhis2_climate_indicator_manager.services.export_service import ExportService
from dhis2_climate_indicator_manager.services.metadata_service import MetadataService
from dhis2_climate_indicator_manager.services.orchestration_service import WorkflowOrchestrator
from dhis2_climate_indicator_manager.services.upload_service import UploadService


@dataclass(slots=True)
class ApplicationContext:
    project_root: Path
    settings: AppSettings
    logger: logging.Logger
    loader: ConfigLoader
    settings_repository: SettingsRepository
    run_history_repository: RunHistoryRepository
    auth_service: AuthService
    metadata_service: MetadataService
    workflow_orchestrator: WorkflowOrchestrator
    export_service: ExportService
    formula_repository: FormulaRepository


def build_application_context() -> ApplicationContext:
    project_root = Path(__file__).resolve().parents[2]
    loader = ConfigLoader(project_root / "settings.json")
    settings = loader.load_settings()

    logger = configure_logging(settings.log_path, settings.application.log_level)
    database_manager = DatabaseManager(settings.database_path)
    settings_repository = SettingsRepository(database_manager)
    run_history_repository = RunHistoryRepository(database_manager)

    client = DHIS2Client(settings, logger)
    metadata_templates = loader.load_yaml(settings.metadata_template_path)

    auth_service = AuthService(client)
    metadata_service = MetadataService(client, metadata_templates, logger)
    download_service = DataDownloadService(client, settings, logger)
    calculator = IndicatorCalculator(logger)
    upload_service = UploadService(client, settings, logger)
    completion_service = CompletionService(client)
    analytics_service = AnalyticsService(client, settings.application.analytics_last_years)
    export_service = ExportService()
    formula_repository = FormulaRepository(loader)

    orchestrator = WorkflowOrchestrator(
        formula_repository=formula_repository,
        formula_path=settings.formula_path,
        metadata_service=metadata_service,
        download_service=download_service,
        calculator=calculator,
        upload_service=upload_service,
        completion_service=completion_service,
        analytics_service=analytics_service,
        run_history_repository=run_history_repository,
        logger=logger,
        trigger_analytics=settings.application.trigger_analytics_after_upload,
    )

    return ApplicationContext(
        project_root=project_root,
        settings=settings,
        logger=logger,
        loader=loader,
        settings_repository=settings_repository,
        run_history_repository=run_history_repository,
        auth_service=auth_service,
        metadata_service=metadata_service,
        workflow_orchestrator=orchestrator,
        export_service=export_service,
        formula_repository=formula_repository,
    )


def main() -> ApplicationContext:
    return build_application_context()
