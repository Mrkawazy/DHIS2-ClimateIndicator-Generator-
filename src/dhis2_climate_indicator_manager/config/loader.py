"""Load application configuration and reference assets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from dhis2_climate_indicator_manager.config.models import AppSettings


class ConfigLoader:
    """Centralized loader for JSON and YAML configuration."""

    def __init__(self, settings_path: Path) -> None:
        self.settings_path = settings_path.resolve()
        self.base_path = self.settings_path.parent

    def load_settings(self) -> AppSettings:
        with self.settings_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return AppSettings.model_validate({**payload, "base_path": self.base_path})

    def load_json(self, path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def load_yaml(self, path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as handle:
            payload = yaml.safe_load(handle) or {}
        if not isinstance(payload, dict):
            msg = f"Expected mapping payload in {path}"
            raise ValueError(msg)
        return payload
