"""ARQ worker entry point.

Start with: arq worker.WorkerSettings
"""

from arq.connections import RedisSettings
from arq.cron import cron
from src.core.config import settings

# Import all models so SQLAlchemy metadata (FK references) are fully resolved
import src.auth.models  # noqa: F401
import src.graph.models  # noqa: F401
import src.ingestion.models  # noqa: F401
import src.integrations.models  # noqa: F401
from src.core.worker import QUEUE_BULK, QUEUE_DEFAULT, QUEUE_PRIORITY
from src.graph.tasks import extract_entities, resolve_entities
from src.ingestion.tasks import process_ingestion
from src.integrations.tasks import (
    refresh_expiring_tokens,
    refresh_oauth_token,
    sync_all_confluence_integrations,
    sync_all_email_integrations,
    sync_all_google_drive_integrations,
    sync_all_slack_integrations,
    sync_confluence_pages,
    sync_email_google,
    sync_email_microsoft,
    sync_google_drive_files,
    sync_slack_messages,
)


class WorkerSettings:
    """ARQ worker settings."""

    functions = [
        extract_entities,
        resolve_entities,
        process_ingestion,
        sync_slack_messages,
        sync_google_drive_files,
        sync_email_google,
        sync_email_microsoft,
        sync_confluence_pages,
        refresh_oauth_token,
    ]

    cron_jobs = [
        # Sync Slack messages every 5 minutes
        cron(sync_all_slack_integrations, minute={0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55}),
        # Sync Google Drive documents every 15 minutes
        cron(sync_all_google_drive_integrations, minute={0, 15, 30, 45}),
        # Sync email integrations every 10 minutes
        cron(sync_all_email_integrations, minute={0, 10, 20, 30, 40, 50}),
        # Sync Confluence pages every 15 minutes
        cron(sync_all_confluence_integrations, minute={0, 15, 30, 45}),
        # Check for expiring tokens every 30 minutes
        cron(refresh_expiring_tokens, minute={0, 30}),
    ]

    redis_settings = RedisSettings.from_dsn(settings.redis_url)

    queue_name = QUEUE_DEFAULT

    # Job execution limits
    max_jobs = 10
    job_timeout = 600  # 10 minutes

    # Retry configuration
    max_tries = 3

    # Export queue constants for consumers
    QUEUE_DEFAULT = QUEUE_DEFAULT
    QUEUE_PRIORITY = QUEUE_PRIORITY
    QUEUE_BULK = QUEUE_BULK
