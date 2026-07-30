"""Pydantic configuration models."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field, field_validator


class ApplicationConfig(BaseModel):
    name: str
    log_level: str = "INFO"
    database_path: str
    log_path: str
    formula_path: str
    metadata_template_path: str
    max_workers: int = Field(default=4, ge=1, le=16)
    chunk_size: int = Field(default=1000, ge=1)
    request_timeout_seconds: int = Field(default=60, ge=5)
    max_retries: int = Field(default=3, ge=0, le=10)
    retry_backoff_seconds: float = Field(default=2.0, ge=0.1)
    trigger_analytics_after_upload: bool = True
    analytics_last_years: int = Field(default=1, ge=1, le=10)
    export_directory: str = "exports"

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        return value.upper()


class DHIS2Config(BaseModel):
    page_size: int = Field(default=200, ge=1)
    data_value_query_org_unit_chunk_size: int = Field(default=50, ge=1)
    default_category_combo_name: str = "default"
    default_category_option_combo_name: str = "default"
    default_attribute_option_combo_name: str = "default"


class AppSettings(BaseModel):
    application: ApplicationConfig
    dhis2: DHIS2Config
    variable_aliases: dict[str, list[str]]
    base_path: Path = Field(default_factory=Path.cwd, exclude=True)

    def resolve_path(self, value: str) -> Path:
        return (self.base_path / value).resolve()

    @property
    def database_path(self) -> Path:
        return self.resolve_path(self.application.database_path)

    @property
    def log_path(self) -> Path:
        return self.resolve_path(self.application.log_path)

    @property
    def formula_path(self) -> Path:
        return self.resolve_path(self.application.formula_path)

    @property
    def metadata_template_path(self) -> Path:
        return self.resolve_path(self.application.metadata_template_path)

    @property
    def export_directory(self) -> Path:
        return self.resolve_path(self.application.export_directory)
