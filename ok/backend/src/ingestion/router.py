"""FastAPI router for document upload and ingestion."""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, Query, Request, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.dependencies import OrgContext, get_org_context, get_scoped_session
from src.graph.models import EntitySource
from src.ingestion.dependencies import validate_upload_file
from src.ingestion.exceptions import ExtractionError, FileTooLargeError, UnsupportedFileTypeError
from src.ingestion.models import IngestionSource, SourceType
from src.ingestion.schemas import (
    DocumentUploadResponse,
    ProblemDetail,
    UploadedDocumentItem,
    UploadedDocumentsResponse,
)
from src.ingestion.service import IngestionService

logger = structlog.get_logger()

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=202,
    responses={
        400: {"model": ProblemDetail, "description": "Unsupported file type"},
        413: {"model": ProblemDetail, "description": "File too large"},
    },
)
async def upload_document(
    file: UploadFile,
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
) -> DocumentUploadResponse:
    """Upload a document for text extraction and entity processing.

    Accepts .txt, .pdf, and .docx files up to 50MB.
    Returns 202 Accepted with the ingestion source ID.
    """
    file_bytes, ext = await validate_upload_file(file)

    service = IngestionService(session=session, org_context=org_context)
    ingestion_source_id = await service.upload_document(
        file_bytes=file_bytes,
        extension=ext,
        filename=file.filename or "unknown",
        content_type=file.content_type or "application/octet-stream",
    )

    return DocumentUploadResponse(ingestion_source_id=ingestion_source_id)


@router.get(
    "/uploads",
    response_model=UploadedDocumentsResponse,
)
async def list_uploads(
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
    limit: int = Query(default=50, le=100),
) -> UploadedDocumentsResponse:
    """List uploaded documents for the current org, most recent first."""
    # Count total
    count_stmt = select(func.count(IngestionSource.id)).where(
        IngestionSource.org_id == org_context.org_id,
        IngestionSource.source_type == SourceType.upload,
    )
    total = (await session.execute(count_stmt)).scalar() or 0

    # Fetch uploads with entity counts
    entity_count_subq = (
        select(EntitySource.ingestion_source_id, func.count(EntitySource.id).label("entity_count"))
        .group_by(EntitySource.ingestion_source_id)
        .subquery()
    )

    stmt = (
        select(IngestionSource, entity_count_subq.c.entity_count)
        .outerjoin(entity_count_subq, IngestionSource.id == entity_count_subq.c.ingestion_source_id)
        .where(
            IngestionSource.org_id == org_context.org_id,
            IngestionSource.source_type == SourceType.upload,
        )
        .order_by(IngestionSource.created_at.desc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    rows = result.all()

    items = []
    for source, entity_count in rows:
        meta = source.metadata_ or {}
        items.append(
            UploadedDocumentItem(
                id=source.id,
                filename=meta.get("filename"),
                content_type=meta.get("content_type"),
                file_size_bytes=meta.get("file_size_bytes"),
                processed=source.processed,
                processing_status=source.processing_status,
                extraction_error=meta.get("extraction_error"),
                entity_count=entity_count or 0,
                created_at=source.created_at,
            )
        )

    return UploadedDocumentsResponse(items=items, total=total)


@router.delete(
    "/uploads/{source_id}",
    status_code=204,
)
async def delete_upload(
    source_id: str,
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
) -> None:
    """Delete an uploaded document and its extracted entities."""
    # Find the source
    stmt = select(IngestionSource).where(
        IngestionSource.id == source_id,
        IngestionSource.org_id == org_context.org_id,
        IngestionSource.source_type == SourceType.upload,
    )
    result = await session.execute(stmt)
    source = result.scalar_one_or_none()

    if source is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Upload not found")

    # Delete entity_sources junction records for this source
    from sqlalchemy import delete as sql_delete

    await session.execute(
        sql_delete(EntitySource).where(
            EntitySource.ingestion_source_id == source_id, EntitySource.org_id == org_context.org_id
        )
    )

    # Delete the ingestion source itself
    await session.delete(source)
    await session.commit()


# --- Exception handlers ---


async def unsupported_file_type_handler(_request: Request, exc: UnsupportedFileTypeError) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "type": "unsupported_file_type",
            "title": "Unsupported File Type",
            "status": 400,
            "detail": exc.detail,
        },
    )


async def file_too_large_handler(_request: Request, exc: FileTooLargeError) -> JSONResponse:
    return JSONResponse(
        status_code=413,
        content={
            "type": "file_too_large",
            "title": "File Too Large",
            "status": 413,
            "detail": exc.detail,
        },
    )


async def extraction_error_handler(_request: Request, exc: ExtractionError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "type": "extraction_error",
            "title": "Text Extraction Failed",
            "status": 422,
            "detail": exc.detail,
        },
    )
