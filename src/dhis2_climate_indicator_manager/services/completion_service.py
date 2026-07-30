"""Dataset completion operations."""

from __future__ import annotations

from dhis2_climate_indicator_manager.clients.dhis2_client import DHIS2Client
from dhis2_climate_indicator_manager.domain.models import SelectionContext


class CompletionService:
    def __init__(self, client: DHIS2Client) -> None:
        self.client = client

    def complete_dataset(
        self,
        selection: SelectionContext,
        attribute_option_combo_id: str,
    ) -> None:
        registrations = []
        for org_unit in selection.organisation_units:
            for period in selection.periods:
                registrations.append(
                    {
                        "dataSet": selection.dataset.id,
                        "period": period.id,
                        "organisationUnit": org_unit.id,
                        "attributeOptionCombo": attribute_option_combo_id,
                    }
                )
        self.client.post(
            "/api/completeDataSetRegistrations",
            {"completeDataSetRegistrations": registrations},
            timeout=180,
        )
