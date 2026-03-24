import asyncio
from contextlib import asynccontextmanager

import structlog
from arq.worker import Worker
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.auth.exceptions import AuthenticationError, AuthorizationError
from src.auth.router import router as webhook_router
from src.core.config import settings
from src.core.exceptions import authentication_error_handler, authorization_error_handler
from src.core.logging import setup_logging
from src.core.middleware import RequestLoggingMiddleware
from src.core.router import api_v1_router
from src.graph.exceptions import EntityNotFoundError
from src.graph.router import entity_not_found_error_handler
from src.graph.router import router as graph_router
from src.ingestion.exceptions import ExtractionError, FileTooLargeError, UnsupportedFileTypeError
from src.ingestion.router import (
    extraction_error_handler,
    file_too_large_handler,
    unsupported_file_type_handler,
)
from src.ingestion.router import (
    router as ingestion_router,
)
from src.integrations.exceptions import (
    IntegrationAlreadyExistsError,
    IntegrationNotFoundError,
    OAuthFlowError,
    TokenRefreshError,
)
from src.integrations.router import (
    integration_already_exists_handler,
    integration_not_found_handler,
    oauth_flow_error_handler,
    token_refresh_error_handler,
)
from src.integrations.router import (
    router as integrations_router,
)
from src.narrative.exceptions import (
    NarrativeGenerationError,
    NarrativeNotFoundError,
    RateLimitExceededError,
    RetrievalError,
)
from src.narrative.router import (
    narrative_generation_error_handler,
    narrative_not_found_error_handler,
    rate_limit_error_handler,
    retrieval_error_handler,
)
from src.narrative.router import (
    router as narrative_router,
)
from src.users.router import router as users_router

setup_logging()

_logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[type-arg]
    """Start the ARQ worker in-process during development."""
    worker_task = None
    if settings.environment == "development":
        from worker import WorkerSettings

        # Only register job functions (entity extraction, resolution) — skip integration
        # cron jobs since the integrations table may not exist yet
        worker = Worker(**{  # type: ignore[arg-type]
            "functions": WorkerSettings.functions,
            "redis_settings": WorkerSettings.redis_settings,
            "queue_name": WorkerSettings.queue_name,
            "max_jobs": WorkerSettings.max_jobs,
            "job_timeout": WorkerSettings.job_timeout,
            "max_tries": WorkerSettings.max_tries,
        })
        worker_task = asyncio.create_task(worker.async_run())
        _logger.info("arq_worker_started_in_process")

    yield

    if worker_task is not None:
        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass
        _logger.info("arq_worker_stopped")


app = FastAPI(
    title="OK API",
    description="Organization Knowledge API",
    version="0.1.0",
    lifespan=lifespan,
)

# Middleware — added in reverse order (last added = outermost = runs first)
# RequestLogging is now a pure ASGI middleware (not BaseHTTPMiddleware) to avoid breaking SSE streams
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Exception handlers
app.add_exception_handler(AuthenticationError, authentication_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(AuthorizationError, authorization_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(UnsupportedFileTypeError, unsupported_file_type_handler)  # type: ignore[arg-type]
app.add_exception_handler(FileTooLargeError, file_too_large_handler)  # type: ignore[arg-type]
app.add_exception_handler(ExtractionError, extraction_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(IntegrationNotFoundError, integration_not_found_handler)  # type: ignore[arg-type]
app.add_exception_handler(IntegrationAlreadyExistsError, integration_already_exists_handler)  # type: ignore[arg-type]
app.add_exception_handler(OAuthFlowError, oauth_flow_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(TokenRefreshError, token_refresh_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(NarrativeGenerationError, narrative_generation_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(NarrativeNotFoundError, narrative_not_found_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(RetrievalError, retrieval_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(RateLimitExceededError, rate_limit_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(EntityNotFoundError, entity_not_found_error_handler)  # type: ignore[arg-type]

# Routers
api_v1_router.include_router(ingestion_router)
api_v1_router.include_router(integrations_router)
api_v1_router.include_router(narrative_router)
api_v1_router.include_router(graph_router)
app.include_router(api_v1_router)
app.include_router(webhook_router)
app.include_router(users_router)
