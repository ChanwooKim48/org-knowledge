"""Domain-specific exceptions for the integrations module."""

from __future__ import annotations


class IntegrationNotFoundError(Exception):
    """Raised when an integration is not found."""

    def __init__(self, integration_id: str) -> None:
        self.integration_id = integration_id
        self.detail = f"Integration with ID '{integration_id}' not found"
        super().__init__(self.detail)


class IntegrationAlreadyExistsError(Exception):
    """Raised when a duplicate integration is created for the same org."""

    def __init__(self, integration_type: str) -> None:
        self.integration_type = integration_type
        self.detail = f"A {integration_type} integration already exists for this organization"
        super().__init__(self.detail)


class OAuthFlowError(Exception):
    """Raised when the OAuth flow fails."""

    def __init__(self, detail: str = "OAuth flow failed") -> None:
        self.detail = detail
        super().__init__(detail)


class TokenRefreshError(Exception):
    """Raised when an OAuth token refresh fails."""

    def __init__(self, detail: str = "Token refresh failed") -> None:
        self.detail = detail
        super().__init__(detail)


class IntegrationDisconnectedError(Exception):
    """Raised when operating on a disconnected integration."""

    def __init__(self, integration_id: str) -> None:
        self.integration_id = integration_id
        self.detail = f"Integration '{integration_id}' is disconnected"
        super().__init__(self.detail)
