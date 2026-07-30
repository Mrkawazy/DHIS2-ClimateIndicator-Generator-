from __future__ import annotations

import logging
from datetime import date

import pytest

from dhis2_climate_indicator_manager.services.metadata_service import MetadataService


def test_monthly_periods_are_generated_without_a_dhis2_request() -> None:
    service = MetadataService(client=None, metadata_templates={}, logger=logging.getLogger("test"))

    periods = service.get_periods("Monthly", count=3)

    assert len(periods) == 3
    assert periods[0].id == date.today().strftime("%Y%m")
    assert periods[0].name == date.today().strftime("%B %Y")
    assert periods[1].id < periods[0].id


def test_unsupported_period_type_explains_the_limitation() -> None:
    service = MetadataService(client=None, metadata_templates={}, logger=logging.getLogger("test"))

    with pytest.raises(ValueError, match="Quarterly"):
        service.get_periods("Quarterly")


def test_link_data_element_uses_the_dataset_collection_endpoint() -> None:
    class FakeClient:
        def __init__(self) -> None:
            self.calls: list[tuple[str, list[dict[str, object]]]] = []

        def patch(self, path: str, payload: list[dict[str, object]]) -> None:
            self.calls.append((path, payload))

    client = FakeClient()
    service = MetadataService(
        client=client,
        metadata_templates={"dataset_element": {"compulsory": False}},
        logger=logging.getLogger("test"),
    )

    service._link_data_element_to_dataset("DATASET01", "ELEMENT01")

    assert client.calls == [
        (
            "/api/dataSets/DATASET01",
            [
                {
                    "op": "add",
                    "path": "/dataSetElements/-",
                    "value": {"dataElement": {"id": "ELEMENT01"}, "compulsory": False},
                }
            ],
        ),
    ]
