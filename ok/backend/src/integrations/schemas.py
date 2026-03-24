"""Pydantic request/response models for the integrations module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class IntegrationResponse(BaseModel):
    """Integration details — NEVER includes OAuth tokens."""

    id: str
    integration_type: str
    status: str
    config: dict | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class IntegrationListResponse(BaseModel):
    """List of integrations for an organization."""

    items: list[IntegrationResponse]


class SlackConnectResponse(BaseModel):
    """Response for initiating Slack OAuth flow."""

    redirect_url: str = Field(description="Slack OAuth 2.0 V2 authorization URL")


class SlackCallbackRequest(BaseModel):
    """Query parameters from Slack OAuth callback."""

    code: str
    state: str


class IntegrationConfigUpdate(BaseModel):
    """Request to update integration scoped configuration.

    Accepts channel_ids (Slack), folder_ids (Google Drive), or space_ids (Confluence).
    """

    channel_ids: list[str] | None = Field(default=None, description="List of Slack channel IDs to ingest")
    folder_ids: list[str] | None = Field(default=None, description="List of Google Drive folder IDs to ingest")
    space_ids: list[str] | None = Field(default=None, description="List of Confluence space IDs to ingest")


class GoogleDriveConnectResponse(BaseModel):
    """Response for initiating Google Drive OAuth flow."""

    redirect_url: str = Field(description="Google OAuth 2.0 authorization URL")


class GoogleDriveFolderInfo(BaseModel):
    """Information about a Google Drive folder."""

    id: str
    name: str


class EmailGoogleConnectResponse(BaseModel):
    """Response for initiating Google email OAuth flow."""

    redirect_url: str = Field(description="Google OAuth 2.0 authorization URL for Gmail")


class EmailMicrosoftConnectResponse(BaseModel):
    """Response for initiating Microsoft email OAuth flow."""

    redirect_url: str = Field(description="Microsoft OAuth 2.0 authorization URL for Mail")


class EmailGoogleCallbackRequest(BaseModel):
    """Query parameters from Google email OAuth callback."""

    code: str
    state: str


class EmailMicrosoftCallbackRequest(BaseModel):
    """Query parameters from Microsoft email OAuth callback."""

    code: str
    state: str


class ConfluenceConnectResponse(BaseModel):
    """Response for initiating Confluence OAuth flow."""

    redirect_url: str = Field(description="Atlassian OAuth 2.0 (3LO) authorization URL")


class ProblemDetail(BaseModel):
    """RFC 7807 Problem Details error response."""

    type: str
    title: str
    status: int
    detail: str
