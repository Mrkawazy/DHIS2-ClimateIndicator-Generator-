"""Persistence helpers for cached UI settings."""

from __future__ import annotations

import json
from datetime import datetime, UTC

from dhis2_climate_indicator_manager.infrastructure.database import DatabaseManager


class SettingsRepository:
    def __init__(self, database_manager: DatabaseManager) -> None:
        self.database_manager = database_manager

    def save(self, key: str, value: dict[str, str]) -> None:
        payload = json.dumps(value)
        with self.database_manager.connect() as connection:
            connection.execute(
                """
                INSERT INTO settings_cache (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, payload, datetime.now(UTC).isoformat()),
            )

    def load(self, key: str) -> dict[str, str]:
        with self.database_manager.connect() as connection:
            row = connection.execute(
                "SELECT value FROM settings_cache WHERE key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return {}
        return json.loads(str(row["value"]))
