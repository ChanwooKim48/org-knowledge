"""FastAPI router for Q&A narrative queries."""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.dependencies import OrgContext, get_org_context, get_scoped_session
from src.narrative.dependencies import get_narrative_service
from src.narrative.exceptions import (
    NarrativeGenerationError,
    NarrativeNotFoundError,
    RateLimitExceededError,
    RetrievalError,
)
from src.narrative.schemas import (
    NarrativeMetadataResponse,
    NarrativeQueryRequest,
    ProblemDetail,
    QueryHistoryResponse,
    ShareNarrativeResponse,
    ThreadDetailResponse,
)
from src.narrative.service import NarrativeService
from src.narrative.streaming import UI_MESSAGE_STREAM_HEADERS

logger = structlog.get_logger()

router = APIRouter(prefix="/narratives", tags=["narratives"])


@router.post(
    "/query",
    responses={
        429: {"model": ProblemDetail, "description": "Rate limit exceeded"},
        500: {"model": ProblemDetail, "description": "Narrative generation failed"},
    },
)
async def query_narrative(
    request: Request,
    body: NarrativeQueryRequest,
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
    service: NarrativeService = Depends(get_narrative_service),
) -> StreamingResponse:
    """Submit a natural language query and receive a streamed narrative response.

    Returns an SSE stream implementing the Vercel AI SDK Data Stream Protocol (UI Message Stream v1).
    """
    logger.info(
        "narrative_query_received",
        org_id=org_context.org_id,
        user_id=org_context.user_id,
        query_length=len(body.query_text),
    )

    stream, query_id = await service.process_query(
        session=session,
        org_id=org_context.org_id,
        user_id=org_context.user_id,
        query_text=body.query_text,
        request=request,
        response_mode=body.response_mode,
        thread_id=body.thread_id,
    )

    logger.info(
        "narrative_stream_started",
        query_id=query_id,
        response_mode=body.response_mode,
        thread_id=body.thread_id,
    )

    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers=UI_MESSAGE_STREAM_HEADERS,
    )


@router.get("/history", response_model=QueryHistoryResponse)
async def get_query_history(
    cursor: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = None,
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
    service: NarrativeService = Depends(get_narrative_service),
) -> QueryHistoryResponse:
    """Get paginated query history for the authenticated user's organization."""
    result = await service.get_query_history(
        session=session,
        org_id=org_context.org_id,
        cursor=cursor,
        limit=limit,
        search=search,
    )
    return QueryHistoryResponse(**result)


@router.get(
    "/shared/{share_token}",
    responses={404: {"model": ProblemDetail, "description": "Shared narrative not found"}},
)
async def get_shared_narrative(
    share_token: str,
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
    service: NarrativeService = Depends(get_narrative_service),
) -> dict:
    """Retrieve a shared narrative by token. Requires auth and same-org membership."""
    return await service.get_shared_narrative(
        session=session,
        org_id=org_context.org_id,
        share_token=share_token,
    )


@router.get(
    "/threads/{thread_id}",
    response_model=ThreadDetailResponse,
    responses={404: {"model": ProblemDetail, "description": "Thread not found"}},
)
async def get_thread_detail(
    thread_id: str,
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
    service: NarrativeService = Depends(get_narrative_service),
) -> ThreadDetailResponse:
    """Get all Q&A pairs in a thread, ordered chronologically."""
    result = await service.get_thread_detail(
        session=session,
        org_id=org_context.org_id,
        thread_id=thread_id,
    )
    return ThreadDetailResponse(**result)


@router.get(
    "/{narrative_response_id}/metadata",
    response_model=NarrativeMetadataResponse,
    responses={
        404: {"model": ProblemDetail, "description": "Narrative response not found"},
    },
)
async def get_narrative_metadata(
    narrative_response_id: str,
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
    service: NarrativeService = Depends(get_narrative_service),
) -> NarrativeMetadataResponse:
    """Get enriched source and entity metadata for a narrative response."""
    return await service.get_narrative_metadata(
        session=session,
        org_id=org_context.org_id,
        narrative_response_id=narrative_response_id,
    )


@router.post(
    "/{narrative_id}/share",
    response_model=ShareNarrativeResponse,
    responses={404: {"model": ProblemDetail, "description": "Narrative not found"}},
)
async def share_narrative(
    narrative_id: str,
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
    service: NarrativeService = Depends(get_narrative_service),
) -> ShareNarrativeResponse:
    """Create a shareable link for a narrative response."""
    result = await service.create_share_link(
        session=session,
        org_id=org_context.org_id,
        narrative_id=narrative_id,
    )
    return ShareNarrativeResponse(**result)


async def narrative_not_found_error_handler(
    _request: Request, exc: NarrativeNotFoundError
) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={
            "type": "about:blank",
            "title": "Not Found",
            "status": 404,
            "detail": exc.detail,
        },
    )


async def narrative_generation_error_handler(
    _request: Request, exc: NarrativeGenerationError
) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "type": "about:blank",
            "title": "Narrative Generation Failed",
            "status": 500,
            "detail": exc.detail,
        },
    )


async def retrieval_error_handler(_request: Request, exc: RetrievalError) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "type": "about:blank",
            "title": "Retrieval Failed",
            "status": 500,
            "detail": exc.detail,
        },
    )


async def rate_limit_error_handler(_request: Request, exc: RateLimitExceededError) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={
            "type": "about:blank",
            "title": "Rate Limited",
            "status": 429,
            "detail": exc.detail,
        },
    )
