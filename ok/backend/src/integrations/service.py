"""Business logic for the integrations module."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from urllib.parse import urlencode

import httpx
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.redis import get_redis
from src.integrations.encryption import encrypt_token
from src.integrations.exceptions import (
    IntegrationAlreadyExistsError,
    IntegrationNotFoundError,
    OAuthFlowError,
)
from src.integrations.models import Integration, IntegrationStatus, IntegrationType

logger = structlog.get_logger()

SLACK_OAUTH_AUTHORIZE_URL = "https://slack.com/oauth/v2/authorize"
SLACK_OAUTH_ACCESS_URL = "https://slack.com/api/oauth.v2.access"
SLACK_BOT_SCOPES = "channels:history,channels:read,users:read"
GOOGLE_OAUTH_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
GOOGLE_DRIVE_API_BASE = "https://www.googleapis.com/drive/v3"
GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
MICROSOFT_OAUTH_AUTHORIZE_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
MICROSOFT_OAUTH_TOKEN_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
MICROSOFT_MAIL_SCOPES = "Mail.Read offline_access"
ATLASSIAN_OAUTH_AUTHORIZE_URL = "https://auth.atlassian.com/authorize"
ATLASSIAN_OAUTH_TOKEN_URL = "https://auth.atlassian.com/oauth/token"
ATLASSIAN_ACCESSIBLE_RESOURCES_URL = "https://api.atlassian.com/oauth/token/accessible-resources"
CONFLUENCE_SCOPES = "read:confluence-space.summary read:confluence-content.all offline_access"
CONFLUENCE_API_V2_BASE = "https://api.atlassian.com/ex/confluence/{cloud_id}/wiki/api/v2"
OAUTH_STATE_TTL_SECONDS = 600  # 10 minutes


class IntegrationService:
    """Service for managing OAuth integrations."""

    def __init__(self, session: AsyncSession, org_id: str) -> None:
        self.session = session
        self.org_id = org_id

    async def initiate_slack_oauth(self) -> str:
        """Generate Slack OAuth V2 authorization URL with CSRF state token.

        Returns the full redirect URL for the admin to authorize.
        """
        # Check for existing active Slack integration
        existing = await self._get_by_type(IntegrationType.slack)
        if existing and existing.status != IntegrationStatus.disconnected:
            raise IntegrationAlreadyExistsError("Slack")

        # Generate CSRF state token and store in Redis
        state = secrets.token_urlsafe(32)
        redis = await get_redis()
        await redis.set(f"oauth_state:{state}", self.org_id, ex=OAUTH_STATE_TTL_SECONDS)

        params = urlencode({
            "client_id": settings.slack_client_id,
            "scope": SLACK_BOT_SCOPES,
            "redirect_uri": settings.slack_redirect_uri,
            "state": state,
        })
        return f"{SLACK_OAUTH_AUTHORIZE_URL}?{params}"

    async def complete_slack_oauth(self, code: str, state: str) -> Integration:
        """Exchange OAuth code for tokens, create integration record.

        Validates state token, exchanges code, encrypts tokens, fetches channels.
        """
        # Validate state token
        redis = await get_redis()
        stored_org_id = await redis.get(f"oauth_state:{state}")
        if stored_org_id is None:
            raise OAuthFlowError("Invalid or expired OAuth state token")

        stored_org_id_str = stored_org_id.decode("utf-8") if isinstance(stored_org_id, bytes) else stored_org_id
        if stored_org_id_str != self.org_id:
            raise OAuthFlowError("OAuth state token does not match organization")

        # Delete state token (one-time use)
        await redis.delete(f"oauth_state:{state}")

        # Exchange code for access token
        token_data = await self._exchange_slack_code(code)

        access_token = token_data.get("access_token", "")
        if not access_token:
            raise OAuthFlowError("No access token received from Slack")

        team_info = token_data.get("team", {})

        # Fetch available channels
        channels = await self._fetch_slack_channels(access_token)

        # Build config with available channels (none selected by default)
        config = {
            "team_id": team_info.get("id", ""),
            "team_name": team_info.get("name", ""),
            "channels": [
                {"id": ch["id"], "name": ch.get("name", ""), "selected": False, "last_sync_ts": None}
                for ch in channels
            ],
            "available_channels_count": len(channels),
            "last_channel_refresh": datetime.now(UTC).isoformat(),
        }

        # Remove existing disconnected integration if any
        existing = await self._get_by_type(IntegrationType.slack)
        if existing:
            await self.session.delete(existing)
            await self.session.flush()

        # Create integration record with encrypted tokens
        integration = Integration(
            org_id=self.org_id,
            integration_type=IntegrationType.slack,
            status=IntegrationStatus.active,
            config=config,
            oauth_access_token=encrypt_token(access_token),
            oauth_refresh_token=(
                encrypt_token(token_data["refresh_token"]) if token_data.get("refresh_token") else None
            ),
            token_expires_at=None,  # Slack bot tokens don't expire by default
        )
        self.session.add(integration)
        await self.session.flush()

        logger.info(
            "slack_integration_created",
            integration_id=integration.id,
            team_id=team_info.get("id"),
            channels_available=len(channels),
        )

        await self.session.commit()
        return integration

    async def get_integration(self, integration_id: str) -> Integration:
        """Get a single integration by ID within the org."""
        result = await self.session.execute(
            select(Integration).where(
                Integration.id == integration_id,
                Integration.org_id == self.org_id,
            )
        )
        integration = result.scalar_one_or_none()
        if integration is None:
            raise IntegrationNotFoundError(integration_id)
        return integration

    async def list_integrations(self) -> list[Integration]:
        """List all integrations for the org."""
        result = await self.session.execute(
            select(Integration).where(Integration.org_id == self.org_id)
        )
        return list(result.scalars().all())

    async def initiate_google_drive_oauth(self) -> str:
        """Generate Google OAuth 2.0 authorization URL with CSRF state token.

        Returns the full redirect URL for the admin to authorize.
        """
        existing = await self._get_by_type(IntegrationType.google_drive)
        if existing and existing.status != IntegrationStatus.disconnected:
            raise IntegrationAlreadyExistsError("Google Drive")

        state = secrets.token_urlsafe(32)
        redis = await get_redis()
        await redis.set(f"oauth_state:{state}", self.org_id, ex=OAUTH_STATE_TTL_SECONDS)

        params = urlencode({
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": GOOGLE_DRIVE_SCOPE,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        })
        return f"{GOOGLE_OAUTH_AUTHORIZE_URL}?{params}"

    async def complete_google_drive_oauth(self, code: str, state: str) -> Integration:
        """Exchange Google OAuth code for tokens, create integration record.

        Validates state token, exchanges code, encrypts tokens, fetches folders.
        """
        redis = await get_redis()
        stored_org_id = await redis.get(f"oauth_state:{state}")
        if stored_org_id is None:
            raise OAuthFlowError("Invalid or expired OAuth state token")

        stored_org_id_str = stored_org_id.decode("utf-8") if isinstance(stored_org_id, bytes) else stored_org_id
        if stored_org_id_str != self.org_id:
            raise OAuthFlowError("OAuth state token does not match organization")

        await redis.delete(f"oauth_state:{state}")

        token_data = await self._exchange_google_code(code)

        access_token = token_data.get("access_token", "")
        if not access_token:
            raise OAuthFlowError("No access token received from Google")

        refresh_token = token_data.get("refresh_token")
        if not refresh_token:
            raise OAuthFlowError(
                "No refresh token received from Google — ensure prompt=consent and access_type=offline"
            )

        expires_in = token_data.get("expires_in", 3600)
        token_expires_at = datetime.now(UTC).timestamp() + int(expires_in)

        # Fetch available folders
        folders = await self._fetch_google_drive_folders(access_token)

        config = {
            "folders": [
                {"id": f["id"], "name": f.get("name", ""), "selected": False, "last_sync_cursor": None}
                for f in folders
            ],
            "available_folders_count": len(folders),
            "last_folder_refresh": datetime.now(UTC).isoformat(),
        }

        # Remove existing disconnected integration if any
        existing = await self._get_by_type(IntegrationType.google_drive)
        if existing:
            await self.session.delete(existing)
            await self.session.flush()

        integration = Integration(
            org_id=self.org_id,
            integration_type=IntegrationType.google_drive,
            status=IntegrationStatus.active,
            config=config,
            oauth_access_token=encrypt_token(access_token),
            oauth_refresh_token=encrypt_token(refresh_token),
            token_expires_at=datetime.fromtimestamp(token_expires_at, tz=UTC).isoformat(),
        )
        self.session.add(integration)
        await self.session.flush()

        logger.info(
            "google_drive_integration_created",
            integration_id=integration.id,
            folders_available=len(folders),
        )

        await self.session.commit()
        return integration

    async def update_folder_config(self, integration_id: str, folder_ids: list[str]) -> Integration:
        """Update scoped folder configuration for a Google Drive integration."""
        integration = await self.get_integration(integration_id)

        config = integration.config or {}
        folders = config.get("folders", [])

        for folder in folders:
            folder["selected"] = folder["id"] in folder_ids

        config["folders"] = folders
        integration.config = config

        from sqlalchemy.orm.attributes import flag_modified

        flag_modified(integration, "config")

        await self.session.flush()
        await self.session.commit()

        logger.info(
            "integration_folder_config_updated",
            integration_id=integration_id,
            selected_folders=len(folder_ids),
        )
        return integration

    async def update_config(self, integration_id: str, channel_ids: list[str]) -> Integration:
        """Update scoped channel configuration for an integration."""
        integration = await self.get_integration(integration_id)

        config = integration.config or {}
        channels = config.get("channels", [])

        # Update selected status for each channel
        for channel in channels:
            channel["selected"] = channel["id"] in channel_ids

        config["channels"] = channels
        integration.config = config

        # Force SQLAlchemy to detect JSONB mutation
        from sqlalchemy.orm.attributes import flag_modified

        flag_modified(integration, "config")

        await self.session.flush()
        await self.session.commit()

        logger.info(
            "integration_config_updated",
            integration_id=integration_id,
            selected_channels=len(channel_ids),
        )
        return integration

    async def disconnect(self, integration_id: str) -> None:
        """Disconnect an integration — clear tokens and set status to disconnected."""
        integration = await self.get_integration(integration_id)

        integration.oauth_access_token = None
        integration.oauth_refresh_token = None
        integration.token_expires_at = None
        integration.status = IntegrationStatus.disconnected

        await self.session.flush()
        await self.session.commit()

        logger.info("integration_disconnected", integration_id=integration_id)

    async def initiate_email_google_oauth(self) -> str:
        """Generate Google OAuth 2.0 authorization URL for Gmail read-only access."""
        existing = await self._get_by_type(IntegrationType.email_google)
        if existing and existing.status != IntegrationStatus.disconnected:
            raise IntegrationAlreadyExistsError("Google email")

        state = secrets.token_urlsafe(32)
        redis = await get_redis()
        await redis.set(f"oauth_state:{state}", self.org_id, ex=OAUTH_STATE_TTL_SECONDS)

        params = urlencode({
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_email_redirect_uri,
            "response_type": "code",
            "scope": GMAIL_SCOPE,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        })
        return f"{GOOGLE_OAUTH_AUTHORIZE_URL}?{params}"

    async def complete_email_google_oauth(self, code: str, state: str) -> Integration:
        """Exchange Google email OAuth code for tokens, create integration record."""
        redis = await get_redis()
        stored_org_id = await redis.get(f"oauth_state:{state}")
        if stored_org_id is None:
            raise OAuthFlowError("Invalid or expired OAuth state token")

        stored_org_id_str = stored_org_id.decode("utf-8") if isinstance(stored_org_id, bytes) else stored_org_id
        if stored_org_id_str != self.org_id:
            raise OAuthFlowError("OAuth state token does not match organization")

        await redis.delete(f"oauth_state:{state}")

        token_data = await self._exchange_google_email_code(code)

        access_token = token_data.get("access_token", "")
        if not access_token:
            raise OAuthFlowError("No access token received from Google")

        refresh_token = token_data.get("refresh_token")
        if not refresh_token:
            raise OAuthFlowError(
                "No refresh token received from Google — ensure prompt=consent and access_type=offline"
            )

        expires_in = token_data.get("expires_in", 3600)
        token_expires_at = datetime.now(UTC).timestamp() + int(expires_in)

        config = {
            "email_address": "",
            "last_sync_cursor": None,
            "last_sync_timestamp": None,
        }

        # Remove existing disconnected integration if any
        existing = await self._get_by_type(IntegrationType.email_google)
        if existing:
            await self.session.delete(existing)
            await self.session.flush()

        integration = Integration(
            org_id=self.org_id,
            integration_type=IntegrationType.email_google,
            status=IntegrationStatus.active,
            config=config,
            oauth_access_token=encrypt_token(access_token),
            oauth_refresh_token=encrypt_token(refresh_token),
            token_expires_at=datetime.fromtimestamp(token_expires_at, tz=UTC).isoformat(),
        )
        self.session.add(integration)
        await self.session.flush()

        logger.info("email_google_integration_created", integration_id=integration.id)

        await self.session.commit()
        return integration

    async def initiate_email_microsoft_oauth(self) -> str:
        """Generate Microsoft OAuth 2.0 authorization URL for Mail.Read access."""
        existing = await self._get_by_type(IntegrationType.email_microsoft)
        if existing and existing.status != IntegrationStatus.disconnected:
            raise IntegrationAlreadyExistsError("Microsoft email")

        state = secrets.token_urlsafe(32)
        redis = await get_redis()
        await redis.set(f"oauth_state:{state}", self.org_id, ex=OAUTH_STATE_TTL_SECONDS)

        params = urlencode({
            "client_id": settings.microsoft_client_id,
            "redirect_uri": settings.microsoft_redirect_uri,
            "response_type": "code",
            "scope": MICROSOFT_MAIL_SCOPES,
            "state": state,
        })
        return f"{MICROSOFT_OAUTH_AUTHORIZE_URL}?{params}"

    async def complete_email_microsoft_oauth(self, code: str, state: str) -> Integration:
        """Exchange Microsoft email OAuth code for tokens, create integration record."""
        redis = await get_redis()
        stored_org_id = await redis.get(f"oauth_state:{state}")
        if stored_org_id is None:
            raise OAuthFlowError("Invalid or expired OAuth state token")

        stored_org_id_str = stored_org_id.decode("utf-8") if isinstance(stored_org_id, bytes) else stored_org_id
        if stored_org_id_str != self.org_id:
            raise OAuthFlowError("OAuth state token does not match organization")

        await redis.delete(f"oauth_state:{state}")

        token_data = await self._exchange_microsoft_code(code)

        access_token = token_data.get("access_token", "")
        if not access_token:
            raise OAuthFlowError("No access token received from Microsoft")

        refresh_token = token_data.get("refresh_token")
        if not refresh_token:
            raise OAuthFlowError("No refresh token received from Microsoft — ensure offline_access scope")

        expires_in = token_data.get("expires_in", 3600)
        token_expires_at = datetime.now(UTC).timestamp() + int(expires_in)

        config = {
            "email_address": "",
            "last_sync_cursor": None,
            "last_sync_timestamp": None,
        }

        # Remove existing disconnected integration if any
        existing = await self._get_by_type(IntegrationType.email_microsoft)
        if existing:
            await self.session.delete(existing)
            await self.session.flush()

        integration = Integration(
            org_id=self.org_id,
            integration_type=IntegrationType.email_microsoft,
            status=IntegrationStatus.active,
            config=config,
            oauth_access_token=encrypt_token(access_token),
            oauth_refresh_token=encrypt_token(refresh_token),
            token_expires_at=datetime.fromtimestamp(token_expires_at, tz=UTC).isoformat(),
        )
        self.session.add(integration)
        await self.session.flush()

        logger.info("email_microsoft_integration_created", integration_id=integration.id)

        await self.session.commit()
        return integration

    async def initiate_confluence_oauth(self) -> str:
        """Generate Atlassian OAuth 2.0 (3LO) authorization URL with CSRF state token."""
        existing = await self._get_by_type(IntegrationType.confluence)
        if existing and existing.status != IntegrationStatus.disconnected:
            raise IntegrationAlreadyExistsError("Confluence")

        state = secrets.token_urlsafe(32)
        redis = await get_redis()
        await redis.set(f"oauth_state:{state}", self.org_id, ex=OAUTH_STATE_TTL_SECONDS)

        params = urlencode({
            "audience": "api.atlassian.com",
            "client_id": settings.atlassian_client_id,
            "scope": CONFLUENCE_SCOPES,
            "redirect_uri": settings.atlassian_redirect_uri,
            "state": state,
            "response_type": "code",
            "prompt": "consent",
        })
        return f"{ATLASSIAN_OAUTH_AUTHORIZE_URL}?{params}"

    async def complete_confluence_oauth(self, code: str, state: str) -> Integration:
        """Exchange Atlassian OAuth code for tokens, discover cloud ID, fetch spaces."""
        redis = await get_redis()
        stored_org_id = await redis.get(f"oauth_state:{state}")
        if stored_org_id is None:
            raise OAuthFlowError("Invalid or expired OAuth state token")

        stored_org_id_str = stored_org_id.decode("utf-8") if isinstance(stored_org_id, bytes) else stored_org_id
        if stored_org_id_str != self.org_id:
            raise OAuthFlowError("OAuth state token does not match organization")

        await redis.delete(f"oauth_state:{state}")

        token_data = await self._exchange_atlassian_code(code)

        access_token = token_data.get("access_token", "")
        if not access_token:
            raise OAuthFlowError("No access token received from Atlassian")

        refresh_token = token_data.get("refresh_token")
        if not refresh_token:
            raise OAuthFlowError("No refresh token received from Atlassian — ensure offline_access scope")

        expires_in = token_data.get("expires_in", 3600)
        token_expires_at = datetime.now(UTC).timestamp() + int(expires_in)

        # Discover cloud ID via accessible-resources
        cloud_id, site_name, site_url = await self._fetch_atlassian_cloud_id(access_token)

        # Fetch available Confluence spaces
        spaces = await self._fetch_confluence_spaces(access_token, cloud_id)

        config = {
            "cloud_id": cloud_id,
            "site_name": site_name,
            "site_url": site_url,
            "spaces": [
                {
                    "id": s["id"],
                    "key": s.get("key", ""),
                    "name": s.get("name", ""),
                    "selected": False,
                    "last_sync_cursor": None,
                }
                for s in spaces
            ],
            "available_spaces_count": len(spaces),
            "last_space_refresh": datetime.now(UTC).isoformat(),
        }

        # Remove existing disconnected integration if any
        existing = await self._get_by_type(IntegrationType.confluence)
        if existing:
            await self.session.delete(existing)
            await self.session.flush()

        integration = Integration(
            org_id=self.org_id,
            integration_type=IntegrationType.confluence,
            status=IntegrationStatus.active,
            config=config,
            oauth_access_token=encrypt_token(access_token),
            oauth_refresh_token=encrypt_token(refresh_token),
            token_expires_at=datetime.fromtimestamp(token_expires_at, tz=UTC).isoformat(),
        )
        self.session.add(integration)
        await self.session.flush()

        logger.info(
            "confluence_integration_created",
            integration_id=integration.id,
            cloud_id=cloud_id,
            spaces_available=len(spaces),
        )

        await self.session.commit()
        return integration

    async def update_space_config(self, integration_id: str, space_ids: list[str]) -> Integration:
        """Update scoped space configuration for a Confluence integration."""
        integration = await self.get_integration(integration_id)

        config = integration.config or {}
        spaces = config.get("spaces", [])

        for space in spaces:
            space["selected"] = space["id"] in space_ids

        config["spaces"] = spaces
        integration.config = config

        from sqlalchemy.orm.attributes import flag_modified

        flag_modified(integration, "config")

        await self.session.flush()
        await self.session.commit()

        logger.info(
            "integration_space_config_updated",
            integration_id=integration_id,
            selected_spaces=len(space_ids),
        )
        return integration

    # --- Private helpers ---

    async def _get_by_type(self, integration_type: IntegrationType) -> Integration | None:
        """Find an existing integration by type within the org."""
        result = await self.session.execute(
            select(Integration).where(
                Integration.org_id == self.org_id,
                Integration.integration_type == integration_type,
            )
        )
        return result.scalar_one_or_none()

    async def _exchange_google_code(self, code: str) -> dict:
        """Exchange a Google OAuth authorization code for access/refresh tokens."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                GOOGLE_OAUTH_TOKEN_URL,
                data={
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "code": code,
                    "redirect_uri": settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            data = resp.json()
            if "error" in data:
                error = data.get("error", "unknown_error")
                error_desc = data.get("error_description", "")
                raise OAuthFlowError(f"Google OAuth failed: {error} — {error_desc}")
            return data

    async def _fetch_google_drive_folders(self, access_token: str) -> list[dict]:
        """Fetch available folders from Google Drive."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            folders: list[dict] = []
            page_token = None
            while True:
                params: dict = {
                    "q": "mimeType='application/vnd.google-apps.folder' and trashed=false",
                    "fields": "nextPageToken,files(id,name,parents)",
                    "pageSize": "100",
                }
                if page_token:
                    params["pageToken"] = page_token
                resp = await client.get(
                    f"{GOOGLE_DRIVE_API_BASE}/files",
                    params=params,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                resp.raise_for_status()
                data = resp.json()
                folders.extend(data.get("files", []))
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
            return folders

    async def _exchange_google_email_code(self, code: str) -> dict:
        """Exchange a Google OAuth authorization code for Gmail tokens."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                GOOGLE_OAUTH_TOKEN_URL,
                data={
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "code": code,
                    "redirect_uri": settings.google_email_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            data = resp.json()
            if "error" in data:
                error = data.get("error", "unknown_error")
                error_desc = data.get("error_description", "")
                raise OAuthFlowError(f"Google email OAuth failed: {error} — {error_desc}")
            return data

    async def _exchange_microsoft_code(self, code: str) -> dict:
        """Exchange a Microsoft OAuth authorization code for Mail tokens."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                MICROSOFT_OAUTH_TOKEN_URL,
                data={
                    "client_id": settings.microsoft_client_id,
                    "client_secret": settings.microsoft_client_secret,
                    "code": code,
                    "redirect_uri": settings.microsoft_redirect_uri,
                    "grant_type": "authorization_code",
                    "scope": MICROSOFT_MAIL_SCOPES,
                },
            )
            data = resp.json()
            if "error" in data:
                error = data.get("error", "unknown_error")
                error_desc = data.get("error_description", "")
                raise OAuthFlowError(f"Microsoft email OAuth failed: {error} — {error_desc}")
            return data

    async def _exchange_slack_code(self, code: str) -> dict:
        """Exchange an OAuth code for Slack access tokens."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                SLACK_OAUTH_ACCESS_URL,
                data={
                    "client_id": settings.slack_client_id,
                    "client_secret": settings.slack_client_secret,
                    "code": code,
                    "redirect_uri": settings.slack_redirect_uri,
                },
            )
            data = resp.json()
            if not data.get("ok"):
                error = data.get("error", "unknown_error")
                raise OAuthFlowError(f"Slack OAuth failed: {error}")
            return data

    async def _fetch_slack_channels(self, bot_token: str) -> list[dict]:
        """Fetch available public channels from Slack workspace."""
        from slack_sdk.web.async_client import AsyncWebClient

        client = AsyncWebClient(token=bot_token)
        channels: list[dict] = []
        cursor = None

        while True:
            result = await client.conversations_list(
                types="public_channel",
                limit=200,
                cursor=cursor,
            )
            channels.extend(result.get("channels", []))  # type: ignore[union-attr]

            response_metadata = result.get("response_metadata", {})  # type: ignore[union-attr]
            next_cursor = response_metadata.get("next_cursor", "")
            if not next_cursor:
                break
            cursor = next_cursor

        return channels

    async def _exchange_atlassian_code(self, code: str) -> dict:
        """Exchange an Atlassian OAuth authorization code for access/refresh tokens.

        NOTE: Atlassian requires JSON body (not form-encoded).
        """
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                ATLASSIAN_OAUTH_TOKEN_URL,
                json={
                    "grant_type": "authorization_code",
                    "client_id": settings.atlassian_client_id,
                    "client_secret": settings.atlassian_client_secret,
                    "code": code,
                    "redirect_uri": settings.atlassian_redirect_uri,
                },
            )
            data = resp.json()
            if "error" in data:
                error = data.get("error", "unknown_error")
                error_desc = data.get("error_description", "")
                raise OAuthFlowError(f"Atlassian OAuth failed: {error} — {error_desc}")
            return data

    async def _fetch_atlassian_cloud_id(self, access_token: str) -> tuple[str, str, str]:
        """Discover Atlassian cloud ID via accessible-resources endpoint.

        Returns (cloud_id, site_name, site_url).
        """
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                ATLASSIAN_ACCESSIBLE_RESOURCES_URL,
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
            )
            resp.raise_for_status()
            resources = resp.json()

        if not resources:
            raise OAuthFlowError("No accessible Atlassian resources found for this account")

        # Use the first accessible resource (most common case: single Confluence instance)
        resource = resources[0]
        cloud_id = resource.get("id", "")
        site_name = resource.get("name", "")
        site_url = resource.get("url", "")

        if not cloud_id:
            raise OAuthFlowError("Could not determine Atlassian cloud ID from accessible resources")

        return cloud_id, site_name, site_url

    async def _fetch_confluence_spaces(self, access_token: str, cloud_id: str) -> list[dict]:
        """Fetch available Confluence spaces via REST API v2."""
        base_url = CONFLUENCE_API_V2_BASE.format(cloud_id=cloud_id)
        headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}

        async with httpx.AsyncClient(timeout=15.0) as client:
            spaces: list[dict] = []
            url = f"{base_url}/spaces"
            params: dict[str, str] = {"limit": "250", "status": "current", "type": "global"}

            while True:
                resp = await client.get(url, params=params, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                spaces.extend(data.get("results", []))

                next_link = data.get("_links", {}).get("next")
                if not next_link:
                    break
                # next_link is relative — prepend base URL
                url = f"https://api.atlassian.com/ex/confluence/{cloud_id}{next_link}"
                params = {}  # cursor is already in the URL

            return spaces
