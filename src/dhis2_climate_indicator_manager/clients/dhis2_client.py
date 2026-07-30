"""Low-level DHIS2 API client."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urljoin

import requests
from requests import Response
from requests.auth import HTTPBasicAuth

from dhis2_climate_indicator_manager.config.models import AppSettings
from dhis2_climate_indicator_manager.domain.models import LoginCredentials
from dhis2_climate_indicator_manager.utils.retry import retry_call


class DHIS2Client:
    """Thin wrapper around the DHIS2 REST API."""

    def __init__(self, settings: AppSettings, logger: logging.Logger) -> None:
        self.settings = settings
        self.logger = logger
        self.session = requests.Session()
        self.base_url: str | None = None

    def authenticate(self, credentials: LoginCredentials) -> dict[str, Any]:
        self.base_url = self._normalize_base_url(credentials.base_url)
        self.session.auth = HTTPBasicAuth(credentials.username, credentials.password)
        response = self._request("GET", "/api/me")
        profile = response.json()
        self.logger.info("Authenticated as %s against %s", profile.get("username"), self.base_url)
        return profile

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = self._request("GET", path, params=params)
        return response.json()

    def post(
        self,
        path: str,
        payload: dict[str, Any],
        params: dict[str, Any] | None = None,
        timeout: int | None = None,
    ) -> dict[str, Any]:
        response = self._request("POST", path, json=payload, params=params, timeout=timeout)
        if not response.content:
            return {}
        return response.json()

    def put(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        response = self._request("PUT", path, json=payload)
        if not response.content:
            return {}
        return response.json()

    def patch(
        self,
        path: str,
        payload: list[dict[str, Any]],
        content_type: str = "application/json-patch+json",
    ) -> dict[str, Any]:
        response = self._request(
            "PATCH",
            path,
            json=payload,
            headers={"Content-Type": content_type},
        )
        if not response.content:
            return {}
        return response.json()

    def delete(self, path: str, params: dict[str, Any] | None = None) -> None:
        self._request("DELETE", path, params=params)

    def _request(self, method: str, path: str, **kwargs: Any) -> Response:
        if self.base_url is None:
            msg = "DHIS2 client is not authenticated."
            raise RuntimeError(msg)

        timeout = kwargs.pop("timeout", None) or self.settings.application.request_timeout_seconds
        url = urljoin(f"{self.base_url}/", path.lstrip("/"))

        def perform() -> Response:
            response = self.session.request(method=method, url=url, timeout=timeout, **kwargs)
            try:
                response.raise_for_status()
            except requests.HTTPError as exc:
                detail = response.text.strip().replace("\n", " ")[:1000]
                if detail:
                    self.logger.error("DHIS2 rejected %s %s: %s", method, url, detail)
                    raise requests.HTTPError(
                        f"{exc} | DHIS2 response: {detail}", response=response
                    ) from exc
                raise
            return response

        return retry_call(
            func=perform,
            max_retries=self.settings.application.max_retries,
            backoff_seconds=self.settings.application.retry_backoff_seconds,
            logger=self.logger,
            retryable_exceptions=(requests.RequestException,),
        )

    @staticmethod
    def _normalize_base_url(base_url: str) -> str:
        return base_url.rstrip("/")
