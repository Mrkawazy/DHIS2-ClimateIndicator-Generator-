"""SQLite storage for lightweight application state."""

from __future__ import annotations

import sqlite3
from pathlib import Path


class DatabaseManager:
    """Manage database connections and schema initialization."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings_cache (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS metadata_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS run_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT NOT NULL,
                    dataset_name TEXT NOT NULL,
                    periods TEXT NOT NULL,
                    downloaded_records INTEGER NOT NULL,
                    indicators_calculated TEXT NOT NULL,
                    indicators_uploaded INTEGER NOT NULL,
                    created_data_elements TEXT NOT NULL,
                    warnings TEXT NOT NULL,
                    execution_seconds REAL NOT NULL
                );
                """
            )
