from __future__ import annotations

from requests import HTTPError, Response

from dhis2_climate_indicator_manager.services.analytics_service import AnalyticsService


def test_running_analytics_job_is_reported_as_a_warning() -> None:
    class FakeClient:
        def post(
            self,
            path: str,
            payload: dict[str, object],
            params: dict[str, object],
        ) -> None:
            response = Response()
            response.status_code = 409
            response._content = b'{"message":"Job of type ANALYTICS_TABLE is already running"}'
            raise HTTPError("Conflict", response=response)

    warning = AnalyticsService(FakeClient(), last_years=1).trigger()

    assert warning == "Analytics refresh was already running in DHIS2; the uploaded values remain saved."
