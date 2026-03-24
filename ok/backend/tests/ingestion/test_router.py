"""API integration tests for the document upload endpoint."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from src.core.dependencies import OrgContext
from src.main import app

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def mock_org_context() -> OrgContext:
    return OrgContext(org_id="org_test123", user_id="user_test456", role="member")


@pytest.fixture
def mock_deps(mock_org_context: OrgContext):  # type: ignore[type-arg]
    """Mock auth dependencies and DB session for router tests."""
    from src.core.dependencies import get_org_context, get_scoped_session

    mock_session = AsyncMock()
    mock_session.add = MagicMock()
    mock_session.flush = AsyncMock()
    mock_session.commit = AsyncMock()

    async def _mock_get_org_context():  # type: ignore[type-arg]
        return mock_org_context

    async def _mock_get_scoped_session():  # type: ignore[type-arg]
        yield mock_session

    app.dependency_overrides[get_org_context] = _mock_get_org_context
    app.dependency_overrides[get_scoped_session] = _mock_get_scoped_session

    yield mock_session

    app.dependency_overrides.clear()


@pytest.fixture
async def client(mock_deps: AsyncMock):  # type: ignore[type-arg]
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


class TestUploadEndpoint:
    @patch("src.ingestion.service.enqueue_entity_extraction", new_callable=AsyncMock)
    async def test_upload_txt_returns_202(self, mock_enqueue: AsyncMock, client: AsyncClient) -> None:
        response = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("test.txt", b"Hello world", "text/plain")},
        )
        assert response.status_code == 202
        data = response.json()
        assert "ingestion_source_id" in data
        assert isinstance(data["ingestion_source_id"], str)

    @patch("src.ingestion.service.enqueue_entity_extraction", new_callable=AsyncMock)
    async def test_upload_pdf_returns_202(self, mock_enqueue: AsyncMock, client: AsyncClient) -> None:
        pdf_bytes = (FIXTURES_DIR / "sample.pdf").read_bytes()
        response = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("report.pdf", pdf_bytes, "application/pdf")},
        )
        assert response.status_code == 202
        assert "ingestion_source_id" in response.json()

    @patch("src.ingestion.service.enqueue_entity_extraction", new_callable=AsyncMock)
    async def test_upload_docx_returns_202(self, mock_enqueue: AsyncMock, client: AsyncClient) -> None:
        docx_bytes = (FIXTURES_DIR / "sample.docx").read_bytes()
        response = await client.post(
            "/api/v1/documents/upload",
            files={
                "file": (
                    "doc.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert response.status_code == 202
        assert "ingestion_source_id" in response.json()

    async def test_upload_unsupported_format_returns_400(self, client: AsyncClient) -> None:
        response = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("image.png", b"fake png data", "image/png")},
        )
        assert response.status_code == 400
        data = response.json()
        assert data["type"] == "unsupported_file_type"
        assert data["status"] == 400
        assert ".txt" in data["detail"]
        assert ".pdf" in data["detail"]
        assert ".docx" in data["detail"]

    async def test_upload_xlsx_returns_400(self, client: AsyncClient) -> None:
        response = await client.post(
            "/api/v1/documents/upload",
            files={
                "file": ("data.xlsx", b"fake xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            },
        )
        assert response.status_code == 400
        assert response.json()["type"] == "unsupported_file_type"

    async def test_upload_too_large_returns_413(self, client: AsyncClient) -> None:
        # Create content just over 50MB
        large_content = b"x" * (50 * 1024 * 1024 + 1)
        response = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("big.txt", large_content, "text/plain")},
        )
        assert response.status_code == 413
        data = response.json()
        assert data["type"] == "file_too_large"
        assert data["status"] == 413
        assert "50MB" in data["detail"]

    async def test_upload_no_file_returns_422(self, client: AsyncClient) -> None:
        """Missing file field should return 422 (FastAPI validation)."""
        response = await client.post("/api/v1/documents/upload")
        assert response.status_code == 422

    @patch("src.ingestion.service.enqueue_entity_extraction", new_callable=AsyncMock)
    async def test_upload_sets_org_id_on_record(
        self, mock_enqueue: AsyncMock, client: AsyncClient, mock_deps: AsyncMock
    ) -> None:
        response = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("test.txt", b"content", "text/plain")},
        )
        assert response.status_code == 202

        # Verify the IngestionSource was added with correct org_id
        mock_deps.add.assert_called_once()
        source = mock_deps.add.call_args[0][0]
        assert source.org_id == "org_test123"


class TestUploadWithoutAuth:
    async def test_upload_without_auth_returns_error(self) -> None:
        """Without dependency overrides, auth should fail."""
        # Clear any overrides to test real auth requirement
        app.dependency_overrides.clear()
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as ac:
            response = await ac.post(
                "/api/v1/documents/upload",
                files={"file": ("test.txt", b"content", "text/plain")},
            )
            # Without valid JWT, should get auth error (401 or 500 depending on DB config)
            assert response.status_code != 202
