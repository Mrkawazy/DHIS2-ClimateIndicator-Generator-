"""Trigger analytics updates after upload."""

from __future__ import annotations

import logging

import requests

from dhis2_climate_indicator_manager.clients.dhis2_client import DHIS2Client


class AnalyticsService:
    def __init__(self, client: DHIS2Client, last_years: int = 1) -> None:
        self.client = client
        self.last_years = last_years

    def trigger(self) -> str | None:
        """Start an analytics refresh, unless DHIS2 is already running one.

        Data values and data-set completion are already committed before this
        optional request. A concurrent analytics job will include the uploaded
        values when it completes, so it is a warning rather than a workflow
        failure.
        """
        try:
            self.client.post(
                "/api/resourceTables/analytics",
                {},
                params={
                    "lastYears": self.last_years,
                    "skipResourceTables": "true",
                    "skipEvents": "true",
                    "skipEnrollment": "true",
                },
            )
        except requests.HTTPError as exc:
            response = exc.response
            detail = response.text.lower() if response is not None else ""
            if response is not None and response.status_code == 409 and "already running" in detail:
                message = "Analytics refresh was already running in DHIS2; the uploaded values remain saved."
                logging.getLogger(__name__).warning(message)
                return message
            raise
        return None
