"""Pydantic models for JSON-driven indicator formulas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class IndicatorMetadata(BaseModel):
    code: str
    description: str


class IndicatorDefinition(BaseModel):
    id: str
    name: str
    short_name: str
    description: str
    value_type: str = "NUMBER"
    aggregation_type: str = "AVERAGE"
    domain_type: str = "AGGREGATE"
    expression: str
    required_inputs: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)
    enabled: bool = True
    metadata: IndicatorMetadata


class IndicatorCatalog(BaseModel):
    indicators: list[IndicatorDefinition]
