"""Typed domain models used across the application."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pandas as pd

from dhis2_climate_indicator_manager.indicators.formula_models import IndicatorDefinition


@dataclass(slots=True)
class LoginCredentials:
    base_url: str
    username: str
    password: str


@dataclass(slots=True)
class DatasetSummary:
    id: str
    name: str
    display_name: str
    period_type: str
    form_type: str | None = None
    organisation_unit_ids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class OrganisationUnit:
    id: str
    name: str
    path: str | None = None


@dataclass(slots=True)
class PeriodSummary:
    id: str
    name: str


@dataclass(slots=True)
class DataElementSummary:
    id: str
    name: str
    short_name: str | None = None
    code: str | None = None
    value_type: str | None = None
    aggregation_type: str | None = None
    domain_type: str | None = None


@dataclass(slots=True)
class SelectionContext:
    dataset: DatasetSummary
    organisation_units: list[OrganisationUnit]
    periods: list[PeriodSummary]
    indicator_ids: list[str] | None = None
    custom_indicators: list[IndicatorDefinition] = field(default_factory=list)


@dataclass(slots=True)
class MetadataCreationResult:
    created_data_elements: list[DataElementSummary] = field(default_factory=list)
    dataset_links_created: list[str] = field(default_factory=list)


@dataclass(slots=True)
class CalculationReport:
    indicators: list[str]
    record_count: int
    dataframe: pd.DataFrame
    upload_frame: pd.DataFrame
    mapping: dict[str, str]


@dataclass(slots=True)
class UploadReport:
    uploaded: int
    failed: int
    chunk_count: int
    rolled_back: bool
    failures: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ExecutionStats:
    dataset_name: str
    periods: list[str]
    downloaded_records: int
    indicators_calculated: list[str]
    indicators_uploaded: int
    created_data_elements: list[str]
    warnings: list[str]
    started_at: datetime
    finished_at: datetime
    execution_seconds: float


@dataclass(slots=True)
class WorkflowResult:
    stats: ExecutionStats
    raw_dataframe: pd.DataFrame
    calculated_dataframe: pd.DataFrame
    metadata_result: MetadataCreationResult
    upload_report: UploadReport


@dataclass(slots=True)
class ProgressUpdate:
    message: str
    percent: int
    phase: str
    payload: dict[str, Any] = field(default_factory=dict)
