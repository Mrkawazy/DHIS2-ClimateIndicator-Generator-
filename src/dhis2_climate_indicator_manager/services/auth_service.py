"""Authentication-related business logic."""

from __future__ import annotations

from typing import Any

from dhis2_climate_indicator_manager.clients.dhis2_client import DHIS2Client
from dhis2_climate_indicator_manager.domain.models import LoginCredentials


class AuthService:
    def __init__(self, client: DHIS2Client) -> None:
        self.client = client

    def login(self, credentials: LoginCredentials) -> dict[str, Any]:
        return self.client.authenticate(credentials)
