"""Metadata retrieval and creation in DHIS2."""

from __future__ import annotations

import logging
import random
import string
from calendar import month_name
from datetime import date
from typing import Any

from dhis2_climate_indicator_manager.clients.dhis2_client import DHIS2Client
from dhis2_climate_indicator_manager.domain.models import (
    DataElementSummary,
    DatasetSummary,
    MetadataCreationResult,
    OrganisationUnit,
    PeriodSummary,
)
from dhis2_climate_indicator_manager.indicators.formula_models import IndicatorDefinition


class MetadataService:
    def __init__(
        self,
        client: DHIS2Client,
        metadata_templates: dict[str, Any],
        logger: logging.Logger,
    ) -> None:
        self.client = client
        self.metadata_templates = metadata_templates
        self.logger = logger

    def get_datasets(self) -> list[DatasetSummary]:
        payload = self.client.get(
            "/api/dataSets",
            params={
                "fields": "id,name,displayName,periodType,formType,organisationUnits[id]",
                "paging": "false",
            },
        )
        datasets = payload.get("dataSets", [])
        return [
            DatasetSummary(
                id=item["id"],
                name=item.get("name", item["id"]),
                display_name=item.get("displayName", item.get("name", item["id"])),
                period_type=item.get("periodType", "Monthly"),
                form_type=item.get("formType"),
                organisation_unit_ids=[unit["id"] for unit in item.get("organisationUnits", [])],
            )
            for item in datasets
        ]

    def get_organisation_units(self) -> list[OrganisationUnit]:
        payload = self.client.get(
            "/api/organisationUnits",
            params={"fields": "id,name,path", "paging": "false"},
        )
        return [
            OrganisationUnit(id=item["id"], name=item.get("name", item["id"]), path=item.get("path"))
            for item in payload.get("organisationUnits", [])
        ]

    def get_periods(self, period_type: str, count: int = 60) -> list[PeriodSummary]:
        """Return recent ISO periods for a data set's period type.

        Periods are ISO strings rather than DHIS2 metadata objects.  Some DHIS2
        installations (including older deployments) do not expose an
        ``/api/periods`` collection, so requesting it produces a 404.  Monthly
        data sets use the standard ``YYYYMM`` period format and therefore do
        not require a server request to build the selectable period list.
        """
        if period_type != "Monthly":
            raise ValueError(
                f"Period type '{period_type}' is not yet supported by the period selector. "
                "Select a data set with a Monthly period type."
            )
        if count < 1:
            return []

        today = date.today()
        periods: list[PeriodSummary] = []
        year, month = today.year, today.month
        for _ in range(count):
            periods.append(
                PeriodSummary(
                    id=f"{year}{month:02d}",
                    name=f"{month_name[month]} {year}",
                )
            )
            month -= 1
            if month == 0:
                year -= 1
                month = 12
        return periods

    def get_dataset_data_elements(self, dataset_id: str) -> dict[str, DataElementSummary]:
        dataset = self.client.get(
            f"/api/dataSets/{dataset_id}",
            params={
                "fields": "id,name,dataSetElements[dataElement[id,name,shortName,code,valueType,aggregationType,domainType]]"
            },
        )
        summaries: dict[str, DataElementSummary] = {}
        for item in dataset.get("dataSetElements", []):
            data_element = item.get("dataElement", {})
            summaries[data_element["id"]] = DataElementSummary(
                id=data_element["id"],
                name=data_element.get("name", data_element["id"]),
                short_name=data_element.get("shortName"),
                code=data_element.get("code"),
                value_type=data_element.get("valueType"),
                aggregation_type=data_element.get("aggregationType"),
                domain_type=data_element.get("domainType"),
            )
        return summaries

    def get_default_option_combo_ids(self) -> tuple[str, str]:
        category_option_combo = self.client.get(
            "/api/categoryOptionCombos",
            params={
                "filter": "name:eq:default",
                "fields": "id,name",
                "paging": "false",
            },
        )
        attribute_option_combo = self.client.get(
            "/api/categoryOptionCombos",
            params={
                "filter": "name:eq:default",
                "fields": "id,name",
                "paging": "false",
            },
        )
        coc_id = category_option_combo["categoryOptionCombos"][0]["id"]
        aoc_id = attribute_option_combo["categoryOptionCombos"][0]["id"]
        return coc_id, aoc_id

    def ensure_indicator_data_elements(
        self,
        dataset_id: str,
        indicators: list[IndicatorDefinition],
        existing_data_elements: dict[str, DataElementSummary],
    ) -> tuple[dict[str, DataElementSummary], MetadataCreationResult]:
        result = MetadataCreationResult()
        data_elements_by_indicator: dict[str, DataElementSummary] = {}
        existing_by_code = {item.code: item for item in existing_data_elements.values() if item.code}
        existing_ids_in_dataset = set(existing_data_elements)

        for indicator in indicators:
            matched = existing_by_code.get(indicator.metadata.code)
            if matched is None:
                matched = self._find_data_element_by_code_or_name(indicator.metadata.code, indicator.name)
            if matched is None:
                matched = self._create_indicator_data_element(indicator)
                result.created_data_elements.append(matched)
            data_elements_by_indicator[indicator.id] = matched
            if matched.id not in existing_ids_in_dataset:
                self._link_data_element_to_dataset(dataset_id, matched.id)
                result.dataset_links_created.append(matched.id)
                existing_ids_in_dataset.add(matched.id)
        return data_elements_by_indicator, result

    def _find_data_element_by_code_or_name(self, code: str, name: str) -> DataElementSummary | None:
        by_code = self.client.get(
            "/api/dataElements",
            params={
                "filter": f"code:eq:{code}",
                "fields": "id,name,shortName,code,valueType,aggregationType,domainType",
                "paging": "false",
            },
        )
        matches = by_code.get("dataElements", [])
        if not matches:
            by_name = self.client.get(
                "/api/dataElements",
                params={
                    "filter": f"name:eq:{name}",
                    "fields": "id,name,shortName,code,valueType,aggregationType,domainType",
                    "paging": "false",
                },
            )
            matches = by_name.get("dataElements", [])
        if not matches:
            return None
        item = matches[0]
        return DataElementSummary(
            id=item["id"],
            name=item.get("name", item["id"]),
            short_name=item.get("shortName"),
            code=item.get("code"),
            value_type=item.get("valueType"),
            aggregation_type=item.get("aggregationType"),
            domain_type=item.get("domainType"),
        )

    def _create_indicator_data_element(self, indicator: IndicatorDefinition) -> DataElementSummary:
        payload = {
            "id": self._generate_uid(),
            "name": indicator.name,
            "shortName": indicator.short_name,
            "code": indicator.metadata.code,
            "description": f"{self.metadata_templates['data_element']['description_prefix']} {indicator.metadata.description}",
            "valueType": indicator.value_type,
            "aggregationType": indicator.aggregation_type,
            "domainType": indicator.domain_type,
            "zeroIsSignificant": self.metadata_templates["data_element"].get("zeroIsSignificant", False),
            "publicAccess": self.metadata_templates["data_element"].get("publicAccess", "rw------"),
        }
        self.client.post("/api/dataElements", payload)
        self.logger.info("Created data element %s (%s)", indicator.name, payload["id"])
        return DataElementSummary(
            id=payload["id"],
            name=indicator.name,
            short_name=indicator.short_name,
            code=indicator.metadata.code,
            value_type=indicator.value_type,
            aggregation_type=indicator.aggregation_type,
            domain_type=indicator.domain_type,
        )

    def _link_data_element_to_dataset(self, dataset_id: str, data_element_id: str) -> None:
        """Attach an existing data element without replacing other elements.

        The top-level ``dataSetElements`` resource is unavailable on the NHIS
        server. A JSON Patch updates the owning data set directly and appends
        one data-set-element association to its existing collection.
        """
        patch = [
            {
                "op": "add",
                "path": "/dataSetElements/-",
                "value": {
                    "dataElement": {"id": data_element_id},
                    "compulsory": self.metadata_templates["dataset_element"].get("compulsory", False),
                },
            }
        ]
        self.client.patch(f"/api/dataSets/{dataset_id}", patch)
        self.logger.info("Linked data element %s to dataset %s", data_element_id, dataset_id)

    @staticmethod
    def _generate_uid() -> str:
        alphabet = string.ascii_letters + string.digits
        first_character = random.choice(string.ascii_letters)
        remaining = "".join(random.choice(alphabet) for _ in range(10))
        return f"{first_character}{remaining}"
