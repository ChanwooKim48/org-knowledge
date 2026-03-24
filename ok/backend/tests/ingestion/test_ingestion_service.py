"""Service-layer tests for document upload."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from src.core.dependencies import OrgContext
from src.ingestion.models import SourceType
from src.ingestion.service import IngestionService

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def org_context() -> OrgContext:
    return OrgContext(org_id="org_test123", user_id="user_test456", role="member")


@pytest.fixture
def mock_session() -> AsyncMock:
    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    return session


@pytest.fixture
def service(mock_session: AsyncMock, org_context: OrgContext) -> IngestionService:
    return IngestionService(session=mock_session, org_context=org_context)


class TestUploadDocument:
    @patch("src.ingestion.service.enqueue_entity_extraction", new_callable=AsyncMock)
    async def test_upload_txt_creates_ingestion_source(
        self, mock_enqueue: AsyncMock, service: IngestionService, mock_session: AsyncMock
    ) -> None:
        file_bytes = b"Hello, world!"
        result = await service.upload_document(
            file_bytes=file_bytes,
            extension=".txt",
            filename="test.txt",
            content_type="text/plain",
        )

        # Verify IngestionSource was added to session
        mock_session.add.assert_called_once()
        source = mock_session.add.call_args[0][0]

        assert source.org_id == "org_test123"
        assert source.source_type == SourceType.upload
        assert source.raw_content == "Hello, world!"
        assert source.processed is False
        assert source.metadata_["filename"] == "test.txt"
        assert source.metadata_["uploader_user_id"] == "user_test456"
        assert source.metadata_["content_type"] == "text/plain"
        assert source.metadata_["extraction_method"] == "plaintext"
        assert source.metadata_["file_size_bytes"] == 13

        # Verify flush and commit
        mock_session.flush.assert_awaited_once()
        mock_session.commit.assert_awaited_once()

        # Verify job was enqueued
        mock_enqueue.assert_awaited_once()
        call_kwargs = mock_enqueue.call_args[1]
        assert call_kwargs["org_id"] == "org_test123"

        # Result is the CUID2 id
        assert isinstance(result, str)
        assert len(result) > 0

    @patch("src.ingestion.service.enqueue_entity_extraction", new_callable=AsyncMock)
    async def test_upload_pdf_uses_pypdf_method(
        self, mock_enqueue: AsyncMock, service: IngestionService, mock_session: AsyncMock
    ) -> None:
        file_bytes = (FIXTURES_DIR / "sample.pdf").read_bytes()
        await service.upload_document(
            file_bytes=file_bytes,
            extension=".pdf",
            filename="report.pdf",
            content_type="application/pdf",
        )

        source = mock_session.add.call_args[0][0]
        assert source.metadata_["extraction_method"] == "pypdf"
        assert "Page one text" in source.raw_content

    @patch("src.ingestion.service.enqueue_entity_extraction", new_callable=AsyncMock)
    async def test_upload_docx_uses_python_docx_method(
        self, mock_enqueue: AsyncMock, service: IngestionService, mock_session: AsyncMock
    ) -> None:
        file_bytes = (FIXTURES_DIR / "sample.docx").read_bytes()
        await service.upload_document(
            file_bytes=file_bytes,
            extension=".docx",
            filename="document.docx",
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

        source = mock_session.add.call_args[0][0]
        assert source.metadata_["extraction_method"] == "python-docx"
        assert "Document Title" in source.raw_content

    @patch("src.ingestion.service.enqueue_entity_extraction", new_callable=AsyncMock)
    async def test_upload_sets_org_id_from_context(
        self, mock_enqueue: AsyncMock, service: IngestionService, mock_session: AsyncMock
    ) -> None:
        await service.upload_document(
            file_bytes=b"content",
            extension=".txt",
            filename="test.txt",
            content_type="text/plain",
        )

        source = mock_session.add.call_args[0][0]
        assert source.org_id == "org_test123"

    @patch("src.ingestion.service.enqueue_entity_extraction", new_callable=AsyncMock)
    async def test_upload_metadata_has_timestamp(
        self, mock_enqueue: AsyncMock, service: IngestionService, mock_session: AsyncMock
    ) -> None:
        await service.upload_document(
            file_bytes=b"content",
            extension=".txt",
            filename="test.txt",
            content_type="text/plain",
        )

        source = mock_session.add.call_args[0][0]
        assert "upload_timestamp" in source.metadata_
        # ISO format check
        assert "T" in source.metadata_["upload_timestamp"]
