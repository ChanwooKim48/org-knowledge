"""Background job definitions for the integrations module."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import structlog
from arq import Retry
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm.attributes import flag_modified

from src.core.config import settings
from src.core.worker import job_logger
from src.ingestion.models import IngestionSource, SourceType
from src.ingestion.tasks import enqueue_entity_extraction
from src.integrations.connectors.slack import SlackConnector
from src.integrations.encryption import decrypt_token, encrypt_token
from src.integrations.models import Integration, IntegrationStatus, IntegrationType

GOOGLE_OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"

logger = structlog.get_logger()

MAX_RETRIES = 3
RETRY_BASE_DEFER_SECONDS = 30


async def _get_session() -> AsyncSession:
    """Create a standalone async session for background jobs."""
    engine = create_async_engine(settings.database_url, pool_size=5, max_overflow=10)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return session_factory()


def _is_missing_table_error(exc: Exception) -> bool:
    """Check if an exception is caused by a missing database table."""
    return "does not exist" in str(exc) and "relation" in str(exc)


async def sync_slack_messages(ctx: dict[str, Any], org_id: str, integration_id: str) -> dict[str, Any]:
    """Fetch new messages from configured Slack channels and store as ingestion sources."""
    log = job_logger(ctx, org_id, "sync_slack_messages")
    log.info("job_started", integration_id=integration_id)

    session = await _get_session()
    try:
        # Load integration
        result = await session.execute(
            select(Integration).where(
                Integration.id == integration_id,
                Integration.org_id == org_id,
                Integration.status == IntegrationStatus.active,
            )
        )
        integration = result.scalar_one_or_none()
        if integration is None:
            log.warning("integration_not_found_or_inactive", integration_id=integration_id)
            return {"status": "skipped", "reason": "not_found_or_inactive"}

        # Fetch messages via connector
        connector = SlackConnector()
        records = await connector.fetch_content(integration)

        total_messages = 0
        for record in records:
            # Create ingestion source for each channel batch
            ingestion_source = IngestionSource(
                org_id=org_id,
                source_type=SourceType.slack,
                raw_content=record.content,
                processed=False,
                metadata_=record.metadata,
            )
            session.add(ingestion_source)
            await session.flush()

            # Enqueue entity extraction
            await enqueue_entity_extraction(org_id=org_id, ingestion_source_id=ingestion_source.id)
            total_messages += record.metadata.get("message_count", 0)

        # Save updated sync cursors in integration config
        flag_modified(integration, "config")
        await session.commit()

        log.info("job_completed", messages_ingested=total_messages, channel_batches=len(records))
        return {"status": "completed", "messages_ingested": total_messages, "batches": len(records)}

    except Exception:
        await session.rollback()
        job_try = ctx.get("job_try", 1)
        if job_try < MAX_RETRIES:
            log.warning("job_retrying", attempt=job_try)
            raise Retry(defer=job_try * RETRY_BASE_DEFER_SECONDS)
        log.error("job_failed_max_retries")
        raise
    finally:
        await session.close()


async def sync_google_drive_files(ctx: dict[str, Any], org_id: str, integration_id: str) -> dict[str, Any]:
    """Fetch new/modified documents from configured Google Drive folders and store as ingestion sources."""
    log = job_logger(ctx, org_id, "sync_google_drive_files")
    log.info("job_started", integration_id=integration_id)

    session = await _get_session()
    try:
        result = await session.execute(
            select(Integration).where(
                Integration.id == integration_id,
                Integration.org_id == org_id,
                Integration.status == IntegrationStatus.active,
                Integration.integration_type == IntegrationType.google_drive,
            )
        )
        integration = result.scalar_one_or_none()
        if integration is None:
            log.warning("integration_not_found_or_inactive", integration_id=integration_id)
            return {"status": "skipped", "reason": "not_found_or_inactive"}

        from src.integrations.connectors.google_drive import GoogleDriveConnector

        connector = GoogleDriveConnector()
        records = await connector.fetch_content(integration)

        total_files = 0
        for record in records:
            ingestion_source = IngestionSource(
                org_id=org_id,
                source_type=SourceType.google_drive,
                raw_content=record.content,
                processed=False,
                metadata_=record.metadata,
            )
            session.add(ingestion_source)
            await session.flush()

            await enqueue_entity_extraction(org_id=org_id, ingestion_source_id=ingestion_source.id)
            total_files += 1

        # Save updated sync cursors in integration config
        flag_modified(integration, "config")
        await session.commit()

        log.info("job_completed", files_ingested=total_files)
        return {"status": "completed", "files_ingested": total_files}

    except Exception:
        await session.rollback()
        job_try = ctx.get("job_try", 1)
        if job_try < MAX_RETRIES:
            log.warning("job_retrying", attempt=job_try)
            raise Retry(defer=job_try * RETRY_BASE_DEFER_SECONDS)
        log.error("job_failed_max_retries")
        raise
    finally:
        await session.close()


async def refresh_oauth_token(ctx: dict[str, Any], org_id: str, integration_id: str) -> dict[str, Any]:
    """Proactively refresh an OAuth token before it expires.

    Checks token_expires_at and refreshes if within 1 hour of expiry.
    On failure, sets integration status to 'error'.
    """
    log = job_logger(ctx, org_id, "refresh_oauth_token")
    log.info("job_started", integration_id=integration_id)

    session = await _get_session()
    try:
        result = await session.execute(
            select(Integration).where(
                Integration.id == integration_id,
                Integration.org_id == org_id,
                Integration.status == IntegrationStatus.active,
            )
        )
        integration = result.scalar_one_or_none()
        if integration is None:
            log.warning("integration_not_found_or_inactive")
            return {"status": "skipped", "reason": "not_found_or_inactive"}

        # Slack bot tokens (xoxb-) typically don't expire, but handle refresh if configured
        if not integration.token_expires_at:
            log.info("no_expiry_configured", msg="Slack bot tokens do not expire by default")
            return {"status": "skipped", "reason": "no_expiry"}

        if not integration.oauth_refresh_token:
            log.info("no_refresh_token")
            return {"status": "skipped", "reason": "no_refresh_token"}

        # Check if token is within 1 hour of expiry
        # token_expires_at is stored as ISO string
        try:
            expires_at = datetime.fromisoformat(integration.token_expires_at)
        except (ValueError, TypeError):
            log.warning("invalid_expiry_format")
            return {"status": "skipped", "reason": "invalid_expiry_format"}

        now = datetime.now(UTC)
        time_until_expiry = (expires_at - now).total_seconds()
        if time_until_expiry > 3600:  # More than 1 hour until expiry
            log.info("token_still_valid", hours_remaining=time_until_expiry / 3600)
            return {"status": "skipped", "reason": "not_near_expiry"}

        # Attempt token refresh based on integration type
        refresh_token = decrypt_token(integration.oauth_refresh_token)

        if integration.integration_type == IntegrationType.google_drive:
            data = await _refresh_google_token(refresh_token)
        elif integration.integration_type == IntegrationType.email_google:
            data = await _refresh_email_google_token(refresh_token)
        elif integration.integration_type == IntegrationType.email_microsoft:
            data = await _refresh_email_microsoft_token(refresh_token)
        elif integration.integration_type == IntegrationType.confluence:
            data = await _refresh_atlassian_token(refresh_token)
        else:
            data = await _refresh_slack_token(refresh_token)

        if data.get("_error"):
            error = data["_error"]
            log.error("token_refresh_failed", error=error)
            integration.status = IntegrationStatus.error
            await session.commit()
            return {"status": "error", "error": error}

        # Update tokens
        new_access_token = data.get("access_token", "")
        new_refresh_token = data.get("refresh_token")

        integration.oauth_access_token = encrypt_token(new_access_token)
        if new_refresh_token:
            integration.oauth_refresh_token = encrypt_token(new_refresh_token)

        expires_in = data.get("expires_in")
        if expires_in:
            new_expiry = datetime.now(UTC).timestamp() + int(expires_in)
            integration.token_expires_at = datetime.fromtimestamp(new_expiry, tz=UTC).isoformat()

        await session.commit()
        log.info("token_refreshed_successfully")
        return {"status": "refreshed"}

    except Exception:
        await session.rollback()
        # On any failure, mark integration as error
        try:
            result = await session.execute(
                select(Integration).where(Integration.id == integration_id)
            )
            integration = result.scalar_one_or_none()
            if integration:
                integration.status = IntegrationStatus.error
                await session.commit()
        except Exception:
            pass

        job_try = ctx.get("job_try", 1)
        if job_try < MAX_RETRIES:
            log.warning("job_retrying", attempt=job_try)
            raise Retry(defer=job_try * RETRY_BASE_DEFER_SECONDS)
        log.error("job_failed_max_retries")
        raise
    finally:
        await session.close()


async def sync_email_google(ctx: dict[str, Any], org_id: str, integration_id: str) -> dict[str, Any]:
    """Fetch new emails from connected Gmail account and store as ingestion sources."""
    log = job_logger(ctx, org_id, "sync_email_google")
    log.info("job_started", integration_id=integration_id)

    session = await _get_session()
    try:
        result = await session.execute(
            select(Integration).where(
                Integration.id == integration_id,
                Integration.org_id == org_id,
                Integration.status == IntegrationStatus.active,
                Integration.integration_type == IntegrationType.email_google,
            )
        )
        integration = result.scalar_one_or_none()
        if integration is None:
            log.warning("integration_not_found_or_inactive", integration_id=integration_id)
            return {"status": "skipped", "reason": "not_found_or_inactive"}

        from src.integrations.connectors.email_google import EmailGoogleConnector

        connector = EmailGoogleConnector()
        records = await connector.fetch_content(integration)

        from src.ingestion.extractors.email import EmailExtractor

        extractor = EmailExtractor()

        total_emails = 0
        for record in records:
            body_type = record.metadata.get("body_type", "text/plain")
            clean_text = extractor.extract_email(record.content, body_type)

            ingestion_source = IngestionSource(
                org_id=org_id,
                source_type=SourceType.email_google,
                raw_content=clean_text,
                processed=False,
                metadata_=record.metadata,
            )
            session.add(ingestion_source)
            await session.flush()

            await enqueue_entity_extraction(org_id=org_id, ingestion_source_id=ingestion_source.id)
            total_emails += 1

        flag_modified(integration, "config")
        await session.commit()

        log.info("job_completed", emails_ingested=total_emails)
        return {"status": "completed", "emails_ingested": total_emails}

    except Exception:
        await session.rollback()
        job_try = ctx.get("job_try", 1)
        if job_try < MAX_RETRIES:
            log.warning("job_retrying", attempt=job_try)
            raise Retry(defer=job_try * RETRY_BASE_DEFER_SECONDS)
        log.error("job_failed_max_retries")
        raise
    finally:
        await session.close()


async def sync_email_microsoft(ctx: dict[str, Any], org_id: str, integration_id: str) -> dict[str, Any]:
    """Fetch new emails from connected Microsoft account and store as ingestion sources."""
    log = job_logger(ctx, org_id, "sync_email_microsoft")
    log.info("job_started", integration_id=integration_id)

    session = await _get_session()
    try:
        result = await session.execute(
            select(Integration).where(
                Integration.id == integration_id,
                Integration.org_id == org_id,
                Integration.status == IntegrationStatus.active,
                Integration.integration_type == IntegrationType.email_microsoft,
            )
        )
        integration = result.scalar_one_or_none()
        if integration is None:
            log.warning("integration_not_found_or_inactive", integration_id=integration_id)
            return {"status": "skipped", "reason": "not_found_or_inactive"}

        from src.integrations.connectors.email_microsoft import EmailMicrosoftConnector

        connector = EmailMicrosoftConnector()
        records = await connector.fetch_content(integration)

        from src.ingestion.extractors.email import EmailExtractor

        extractor = EmailExtractor()

        total_emails = 0
        for record in records:
            body_type = record.metadata.get("body_content_type", "html")
            clean_text = extractor.extract_email(record.content, body_type)

            ingestion_source = IngestionSource(
                org_id=org_id,
                source_type=SourceType.email_microsoft,
                raw_content=clean_text,
                processed=False,
                metadata_=record.metadata,
            )
            session.add(ingestion_source)
            await session.flush()

            await enqueue_entity_extraction(org_id=org_id, ingestion_source_id=ingestion_source.id)
            total_emails += 1

        flag_modified(integration, "config")
        await session.commit()

        log.info("job_completed", emails_ingested=total_emails)
        return {"status": "completed", "emails_ingested": total_emails}

    except Exception:
        await session.rollback()
        job_try = ctx.get("job_try", 1)
        if job_try < MAX_RETRIES:
            log.warning("job_retrying", attempt=job_try)
            raise Retry(defer=job_try * RETRY_BASE_DEFER_SECONDS)
        log.error("job_failed_max_retries")
        raise
    finally:
        await session.close()


async def sync_all_email_integrations(ctx: dict[str, Any]) -> dict[str, Any]:
    """Cron job: find all active email integrations and enqueue sync jobs for each."""
    log = logger.bind(job_name="sync_all_email_integrations")
    log.info("cron_started")

    session = await _get_session()
    try:
        result = await session.execute(
            select(Integration).where(
                Integration.integration_type.in_([
                    IntegrationType.email_google,
                    IntegrationType.email_microsoft,
                ]),
                Integration.status == IntegrationStatus.active,
            )
        )
        integrations = result.scalars().all()

        from arq import ArqRedis

        from src.core.redis import get_redis

        redis = await get_redis()
        arq_redis = ArqRedis(redis.connection_pool)

        count = 0
        for integration in integrations:
            job_name = (
                "sync_email_google"
                if integration.integration_type == IntegrationType.email_google
                else "sync_email_microsoft"
            )
            await arq_redis.enqueue_job(
                job_name,
                integration.org_id,
                integration.id,
            )
            count += 1

        log.info("cron_completed", integrations_queued=count)
        return {"status": "completed", "integrations_queued": count}
    except Exception as exc:
        if _is_missing_table_error(exc):
            log.debug("skipped_missing_table")
            return {"status": "skipped"}
        raise
    finally:
        await session.close()


async def sync_all_slack_integrations(ctx: dict[str, Any]) -> dict[str, Any]:
    """Cron job: find all active Slack integrations and enqueue sync jobs for each."""
    log = logger.bind(job_name="sync_all_slack_integrations")
    log.info("cron_started")

    session = await _get_session()
    try:
        result = await session.execute(
            select(Integration).where(
                Integration.integration_type == IntegrationType.slack,
                Integration.status == IntegrationStatus.active,
            )
        )
        integrations = result.scalars().all()

        from arq import ArqRedis

        from src.core.redis import get_redis

        redis = await get_redis()
        arq_redis = ArqRedis(redis.connection_pool)

        count = 0
        for integration in integrations:
            await arq_redis.enqueue_job(
                "sync_slack_messages",
                integration.org_id,
                integration.id,
            )
            count += 1

        log.info("cron_completed", integrations_queued=count)
        return {"status": "completed", "integrations_queued": count}
    except Exception as exc:
        if _is_missing_table_error(exc):
            log.debug("skipped_missing_table")
            return {"status": "skipped"}
        raise
    finally:
        await session.close()


async def sync_all_google_drive_integrations(ctx: dict[str, Any]) -> dict[str, Any]:
    """Cron job: find all active Google Drive integrations and enqueue sync jobs for each."""
    log = logger.bind(job_name="sync_all_google_drive_integrations")
    log.info("cron_started")

    session = await _get_session()
    try:
        result = await session.execute(
            select(Integration).where(
                Integration.integration_type == IntegrationType.google_drive,
                Integration.status == IntegrationStatus.active,
            )
        )
        integrations = result.scalars().all()

        from arq import ArqRedis

        from src.core.redis import get_redis

        redis = await get_redis()
        arq_redis = ArqRedis(redis.connection_pool)

        count = 0
        for integration in integrations:
            await arq_redis.enqueue_job(
                "sync_google_drive_files",
                integration.org_id,
                integration.id,
            )
            count += 1

        log.info("cron_completed", integrations_queued=count)
        return {"status": "completed", "integrations_queued": count}
    except Exception as exc:
        if _is_missing_table_error(exc):
            log.debug("skipped_missing_table")
            return {"status": "skipped"}
        raise
    finally:
        await session.close()


async def refresh_expiring_tokens(ctx: dict[str, Any]) -> dict[str, Any]:
    """Cron job: find integrations with tokens nearing expiry and enqueue refresh jobs."""
    log = logger.bind(job_name="refresh_expiring_tokens")
    log.info("cron_started")

    session = await _get_session()
    try:
        result = await session.execute(
            select(Integration).where(
                Integration.status == IntegrationStatus.active,
                Integration.oauth_refresh_token.isnot(None),
                Integration.token_expires_at.isnot(None),
            )
        )
        integrations = result.scalars().all()

        from arq import ArqRedis

        from src.core.redis import get_redis

        redis = await get_redis()
        arq_redis = ArqRedis(redis.connection_pool)

        count = 0
        for integration in integrations:
            await arq_redis.enqueue_job(
                "refresh_oauth_token",
                integration.org_id,
                integration.id,
            )
            count += 1

        log.info("cron_completed", tokens_queued=count)
        return {"status": "completed", "tokens_queued": count}
    except Exception as exc:
        if _is_missing_table_error(exc):
            log.debug("skipped_missing_table")
            return {"status": "skipped"}
        raise
    finally:
        await session.close()


async def _refresh_google_token(refresh_token: str) -> dict[str, Any]:
    """Refresh a Google OAuth access token. Returns token data or dict with _error key."""
    import httpx

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            GOOGLE_OAUTH_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        data = resp.json()

    if "error" in data:
        return {"_error": data.get("error", "unknown")}
    return data


MICROSOFT_OAUTH_TOKEN_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/token"


async def _refresh_email_google_token(refresh_token: str) -> dict[str, Any]:
    """Refresh a Google email OAuth access token. Google refresh tokens do NOT rotate."""
    import httpx

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            GOOGLE_OAUTH_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        data = resp.json()

    if "error" in data:
        return {"_error": data.get("error", "unknown")}
    return data


async def _refresh_email_microsoft_token(refresh_token: str) -> dict[str, Any]:
    """Refresh a Microsoft email OAuth token.

    CRITICAL: Microsoft rotates refresh tokens on every refresh.
    The response includes a NEW refresh_token that MUST be persisted.
    """
    import httpx

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            MICROSOFT_OAUTH_TOKEN_URL,
            data={
                "client_id": settings.microsoft_client_id,
                "client_secret": settings.microsoft_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
                "scope": "Mail.Read offline_access",
            },
        )
        data = resp.json()

    if "error" in data:
        return {"_error": data.get("error", "unknown")}
    return data


async def _refresh_slack_token(refresh_token: str) -> dict[str, Any]:
    """Refresh a Slack OAuth token. Returns token data or dict with _error key."""
    import httpx

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            "https://slack.com/api/oauth.v2.access",
            data={
                "client_id": settings.slack_client_id,
                "client_secret": settings.slack_client_secret,
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
        )
        data = resp.json()

    if not data.get("ok"):
        return {"_error": data.get("error", "unknown")}
    return data


ATLASSIAN_OAUTH_TOKEN_URL = "https://auth.atlassian.com/oauth/token"


async def _refresh_atlassian_token(refresh_token: str) -> dict[str, Any]:
    """Refresh an Atlassian OAuth token.

    CRITICAL: Atlassian rotates refresh tokens on every refresh.
    The response includes a NEW refresh_token that MUST be persisted.
    NOTE: Atlassian requires JSON body, not form-encoded.
    """
    import httpx

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            ATLASSIAN_OAUTH_TOKEN_URL,
            json={
                "grant_type": "refresh_token",
                "client_id": settings.atlassian_client_id,
                "client_secret": settings.atlassian_client_secret,
                "refresh_token": refresh_token,
            },
        )
        data = resp.json()

    if "error" in data:
        return {"_error": data.get("error_description", data.get("error", "unknown"))}
    return data


async def sync_confluence_pages(ctx: dict[str, Any], org_id: str, integration_id: str) -> dict[str, Any]:
    """Fetch pages from configured Confluence spaces and store as ingestion sources."""
    log = job_logger(ctx, org_id, "sync_confluence_pages")
    log.info("job_started", integration_id=integration_id)

    session = await _get_session()
    try:
        result = await session.execute(
            select(Integration).where(
                Integration.id == integration_id,
                Integration.org_id == org_id,
                Integration.status == IntegrationStatus.active,
                Integration.integration_type == IntegrationType.confluence,
            )
        )
        integration = result.scalar_one_or_none()
        if integration is None:
            log.warning("integration_not_found_or_inactive", integration_id=integration_id)
            return {"status": "skipped", "reason": "not_found_or_inactive"}

        from src.integrations.connectors.confluence import ConfluenceConnector

        connector = ConfluenceConnector()
        records = await connector.fetch_content(integration)

        total_pages = 0
        for record in records:
            ingestion_source = IngestionSource(
                org_id=org_id,
                source_type=SourceType.confluence,
                raw_content=record.content,
                processed=False,
                metadata_=record.metadata,
            )
            session.add(ingestion_source)
            await session.flush()

            await enqueue_entity_extraction(org_id=org_id, ingestion_source_id=ingestion_source.id)
            total_pages += 1

        flag_modified(integration, "config")
        await session.commit()

        log.info("job_completed", pages_ingested=total_pages)
        return {"status": "completed", "pages_ingested": total_pages}

    except Exception:
        await session.rollback()
        job_try = ctx.get("job_try", 1)
        if job_try < MAX_RETRIES:
            log.warning("job_retrying", attempt=job_try)
            raise Retry(defer=job_try * RETRY_BASE_DEFER_SECONDS)
        log.error("job_failed_max_retries")
        raise
    finally:
        await session.close()


async def sync_all_confluence_integrations(ctx: dict[str, Any]) -> dict[str, Any]:
    """Cron job: find all active Confluence integrations and enqueue sync jobs for each."""
    log = logger.bind(job_name="sync_all_confluence_integrations")
    log.info("cron_started")

    session = await _get_session()
    try:
        result = await session.execute(
            select(Integration).where(
                Integration.integration_type == IntegrationType.confluence,
                Integration.status == IntegrationStatus.active,
            )
        )
        integrations = result.scalars().all()

        from arq import ArqRedis

        from src.core.redis import get_redis

        redis = await get_redis()
        arq_redis = ArqRedis(redis.connection_pool)

        count = 0
        for integration in integrations:
            await arq_redis.enqueue_job(
                "sync_confluence_pages",
                integration.org_id,
                integration.id,
            )
            count += 1

        log.info("cron_completed", integrations_queued=count)
        return {"status": "completed", "integrations_queued": count}
    except Exception as exc:
        if _is_missing_table_error(exc):
            log.debug("skipped_missing_table")
            return {"status": "skipped"}
        raise
    finally:
        await session.close()
