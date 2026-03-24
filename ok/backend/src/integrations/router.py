"""FastAPI router for integration management."""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.dependencies import OrgContext, get_scoped_session
from src.integrations.dependencies import require_admin
from src.integrations.exceptions import (
    IntegrationAlreadyExistsError,
    IntegrationNotFoundError,
    OAuthFlowError,
    TokenRefreshError,
)
from src.integrations.schemas import (
    ConfluenceConnectResponse,
    EmailGoogleConnectResponse,
    EmailMicrosoftConnectResponse,
    GoogleDriveConnectResponse,
    IntegrationConfigUpdate,
    IntegrationListResponse,
    IntegrationResponse,
    ProblemDetail,
    SlackConnectResponse,
)
from src.integrations.service import IntegrationService

logger = structlog.get_logger()

router = APIRouter(prefix="/integrations", tags=["integrations"])


def _to_response(integration: object) -> IntegrationResponse:
    """Convert an Integration model to response — NEVER expose tokens."""
    int_type = integration.integration_type  # type: ignore[attr-defined]
    int_status = integration.status  # type: ignore[attr-defined]
    return IntegrationResponse(
        id=integration.id,  # type: ignore[attr-defined]
        integration_type=int_type.value if hasattr(int_type, "value") else str(int_type),
        status=int_status.value if hasattr(int_status, "value") else str(int_status),
        config=integration.config,  # type: ignore[attr-defined]
        created_at=integration.created_at,  # type: ignore[attr-defined]
        updated_at=integration.updated_at,  # type: ignore[attr-defined]
    )


@router.post(
    "/slack/connect",
    response_model=SlackConnectResponse,
    responses={409: {"model": ProblemDetail}},
)
async def initiate_slack_connect(
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> SlackConnectResponse:
    """Initiate Slack OAuth 2.0 V2 flow. Returns redirect URL."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    redirect_url = await service.initiate_slack_oauth()
    return SlackConnectResponse(redirect_url=redirect_url)


@router.get(
    "/slack/callback",
    response_model=IntegrationResponse,
    responses={400: {"model": ProblemDetail}},
)
async def slack_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> IntegrationResponse:
    """Handle Slack OAuth callback — exchange code for tokens."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    integration = await service.complete_slack_oauth(code=code, state=state)
    return _to_response(integration)


@router.post(
    "/google-drive/connect",
    response_model=GoogleDriveConnectResponse,
    responses={409: {"model": ProblemDetail}},
)
async def initiate_google_drive_connect(
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> GoogleDriveConnectResponse:
    """Initiate Google Drive OAuth 2.0 flow. Returns redirect URL."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    redirect_url = await service.initiate_google_drive_oauth()
    return GoogleDriveConnectResponse(redirect_url=redirect_url)


@router.get(
    "/google-drive/callback",
    response_model=IntegrationResponse,
    responses={400: {"model": ProblemDetail}},
)
async def google_drive_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> IntegrationResponse:
    """Handle Google Drive OAuth callback — exchange code for tokens."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    integration = await service.complete_google_drive_oauth(code=code, state=state)
    return _to_response(integration)


@router.post(
    "/email-google/connect",
    response_model=EmailGoogleConnectResponse,
    responses={409: {"model": ProblemDetail}},
)
async def initiate_email_google_connect(
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> EmailGoogleConnectResponse:
    """Initiate Google email OAuth 2.0 flow. Returns redirect URL."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    redirect_url = await service.initiate_email_google_oauth()
    return EmailGoogleConnectResponse(redirect_url=redirect_url)


@router.get(
    "/email-google/callback",
    response_model=IntegrationResponse,
    responses={400: {"model": ProblemDetail}},
)
async def email_google_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> IntegrationResponse:
    """Handle Google email OAuth callback — exchange code for tokens."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    integration = await service.complete_email_google_oauth(code=code, state=state)
    return _to_response(integration)


@router.post(
    "/email-microsoft/connect",
    response_model=EmailMicrosoftConnectResponse,
    responses={409: {"model": ProblemDetail}},
)
async def initiate_email_microsoft_connect(
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> EmailMicrosoftConnectResponse:
    """Initiate Microsoft email OAuth 2.0 flow. Returns redirect URL."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    redirect_url = await service.initiate_email_microsoft_oauth()
    return EmailMicrosoftConnectResponse(redirect_url=redirect_url)


@router.get(
    "/email-microsoft/callback",
    response_model=IntegrationResponse,
    responses={400: {"model": ProblemDetail}},
)
async def email_microsoft_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> IntegrationResponse:
    """Handle Microsoft email OAuth callback — exchange code for tokens."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    integration = await service.complete_email_microsoft_oauth(code=code, state=state)
    return _to_response(integration)


@router.post(
    "/confluence/connect",
    response_model=ConfluenceConnectResponse,
    responses={409: {"model": ProblemDetail}},
)
async def initiate_confluence_connect(
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> ConfluenceConnectResponse:
    """Initiate Atlassian OAuth 2.0 (3LO) flow for Confluence. Returns redirect URL."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    redirect_url = await service.initiate_confluence_oauth()
    return ConfluenceConnectResponse(redirect_url=redirect_url)


@router.get(
    "/confluence/callback",
    response_model=IntegrationResponse,
    responses={400: {"model": ProblemDetail}},
)
async def confluence_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> IntegrationResponse:
    """Handle Atlassian OAuth callback — exchange code for tokens, discover cloud ID."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    integration = await service.complete_confluence_oauth(code=code, state=state)
    return _to_response(integration)


@router.get(
    "",
    response_model=IntegrationListResponse,
)
async def list_integrations(
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> IntegrationListResponse:
    """List all integrations for the organization."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    integrations = await service.list_integrations()
    return IntegrationListResponse(items=[_to_response(i) for i in integrations])


@router.get(
    "/{integration_id}",
    response_model=IntegrationResponse,
    responses={404: {"model": ProblemDetail}},
)
async def get_integration(
    integration_id: str,
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> IntegrationResponse:
    """Get a single integration by ID."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    integration = await service.get_integration(integration_id)
    return _to_response(integration)


@router.put(
    "/{integration_id}/config",
    response_model=IntegrationResponse,
    responses={404: {"model": ProblemDetail}},
)
async def update_integration_config(
    integration_id: str,
    body: IntegrationConfigUpdate,
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> IntegrationResponse:
    """Update scoped configuration for an integration (channels or folders)."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    if body.space_ids is not None:
        integration = await service.update_space_config(integration_id, body.space_ids)
    elif body.folder_ids is not None:
        integration = await service.update_folder_config(integration_id, body.folder_ids)
    else:
        integration = await service.update_config(integration_id, body.channel_ids or [])
    return _to_response(integration)


@router.delete(
    "/{integration_id}",
    status_code=204,
    responses={404: {"model": ProblemDetail}},
)
async def disconnect_integration(
    integration_id: str,
    org_context: OrgContext = Depends(require_admin),
    session: AsyncSession = Depends(get_scoped_session),
) -> None:
    """Disconnect an integration — removes tokens and stops ingestion."""
    service = IntegrationService(session=session, org_id=org_context.org_id)
    await service.disconnect(integration_id)


# --- Exception handlers ---


async def integration_not_found_handler(_request: Request, exc: IntegrationNotFoundError) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={
            "type": "integration_not_found",
            "title": "Integration Not Found",
            "status": 404,
            "detail": exc.detail,
        },
    )


async def integration_already_exists_handler(_request: Request, exc: IntegrationAlreadyExistsError) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={
            "type": "integration_already_exists",
            "title": "Integration Already Exists",
            "status": 409,
            "detail": exc.detail,
        },
    )


async def oauth_flow_error_handler(_request: Request, exc: OAuthFlowError) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "type": "oauth_flow_error",
            "title": "OAuth Flow Error",
            "status": 400,
            "detail": exc.detail,
        },
    )


async def token_refresh_error_handler(_request: Request, exc: TokenRefreshError) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "type": "token_refresh_error",
            "title": "Token Refresh Error",
            "status": 500,
            "detail": exc.detail,
        },
    )
