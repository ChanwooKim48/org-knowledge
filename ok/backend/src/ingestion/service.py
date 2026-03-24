"""Business logic for document ingestion."""

from __future__ import annotations

from datetime import UTC, datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.dependencies import OrgContext
from src.ingestion.extractors import get_extraction_method, get_extractor
from src.ingestion.models import IngestionSource, ProcessingStatus, SourceType
from src.ingestion.tasks import enqueue_entity_extraction

logger = structlog.get_logger()


class IngestionService:
    """Service for document upload and text extraction."""

    def __init__(self, session: AsyncSession, org_context: OrgContext) -> None:
        self.session = session
        self.org_context = org_context

    async def upload_document(
        self,
        file_bytes: bytes,
        extension: str,
        filename: str,
        content_type: str,
    ) -> str:
        """Upload a document: extract text, create ingestion source, enqueue job.

        Returns the ingestion source ID.
        """
        # Extract text from document
        extractor = get_extractor(extension)
        extracted_text = await extractor.extract(file_bytes)

        # Strip null bytes — PostgreSQL rejects \x00 in UTF-8 text columns
        extracted_text = extracted_text.replace("\x00", "")

        # Create ingestion source record
        ingestion_source = IngestionSource(
            org_id=self.org_context.org_id,
            source_type=SourceType.upload,
            raw_content=extracted_text,
            processed=False,
            processing_status=ProcessingStatus.queued,
            metadata_={
                "filename": filename,
                "upload_timestamp": datetime.now(UTC).isoformat(),
                "uploader_user_id": self.org_context.user_id,
                "file_size_bytes": len(file_bytes),
                "content_type": content_type,
                "extraction_method": get_extraction_method(extension),
            },
        )

        self.session.add(ingestion_source)
        await self.session.flush()

        logger.info(
            "document_uploaded",
            ingestion_source_id=ingestion_source.id,
            filename=filename,
            extension=extension,
            content_length=len(extracted_text),
        )

        # Enqueue background job for entity extraction
        await enqueue_entity_extraction(
            org_id=self.org_context.org_id,
            ingestion_source_id=ingestion_source.id,
        )

        await self.session.commit()

        return ingestion_source.id
