"""Persistence of completed workflow summaries."""

from __future__ import annotations

import json

from dhis2_climate_indicator_manager.domain.models import ExecutionStats
from dhis2_climate_indicator_manager.infrastructure.database import DatabaseManager


class RunHistoryRepository:
    def __init__(self, database_manager: DatabaseManager) -> None:
        self.database_manager = database_manager

    def save(self, stats: ExecutionStats) -> None:
        with self.database_manager.connect() as connection:
            connection.execute(
                """
                INSERT INTO run_history (
                    started_at,
                    finished_at,
                    dataset_name,
                    periods,
                    downloaded_records,
                    indicators_calculated,
                    indicators_uploaded,
                    created_data_elements,
                    warnings,
                    execution_seconds
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    stats.started_at.isoformat(),
                    stats.finished_at.isoformat(),
                    stats.dataset_name,
                    json.dumps(stats.periods),
                    stats.downloaded_records,
                    json.dumps(stats.indicators_calculated),
                    stats.indicators_uploaded,
                    json.dumps(stats.created_data_elements),
                    json.dumps(stats.warnings),
                    stats.execution_seconds,
                ),
            )
