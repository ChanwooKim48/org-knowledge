"""Tests for the Microsoft Graph email connector."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from src.integrations.connectors.email_microsoft import (
    MAX_BODY_SIZE_BYTES,
    EmailMicrosoftConnector,
)


@pytest.fixture
def connector():
    return EmailMicrosoftConnector()


@pytest.fixture
def mock_integration():
    mock = MagicMock()
    mock.id = "int_em_123"
    mock.oauth_access_token = "encrypted_token"
    mock.config = {
        "last_sync_cursor": None,
        "last_sync_timestamp": None,
    }
    return mock


def _make_httpx_response(json_data: dict, status_code: int = 200) -> httpx.Response:
    request = httpx.Request("GET", "https://example.com")
    return httpx.Response(status_code=status_code, json=json_data, request=request)


def _make_message(msg_id: str = "AAMk1", subject: str = "Test", body: str = "<p>Hello</p>") -> dict:
    return {
        "id": msg_id,
        "subject": subject,
        "from": {"emailAddress": {"name": "Sender", "address": "sender@example.com"}},
        "toRecipients": [{"emailAddress": {"name": "Recv", "address": "recv@example.com"}}],
        "receivedDateTime": "2026-03-23T10:00:00Z",
        "body": {"contentType": "html", "content": body},
        "bodyPreview": "Hello",
        "conversationId": "conv1",
    }


class TestListMessages:
    async def test_returns_messages(self, connector):
        mock_resp = _make_httpx_response({"value": [_make_message()]})

        with patch("src.integrations.connectors.email_microsoft.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            messages = await connector.list_messages("token123")

        assert len(messages) == 1
        assert messages[0]["subject"] == "Test"

    async def test_handles_pagination_via_nextlink(self, connector):
        page1 = _make_httpx_response({
            "value": [_make_message("msg1")],
            "@odata.nextLink": "https://graph.microsoft.com/v1.0/me/messages?$skip=50",
        })
        page2 = _make_httpx_response({
            "value": [_make_message("msg2")],
        })

        with patch("src.integrations.connectors.email_microsoft.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[page1, page2])
            mock_cls.return_value = mock_client

            messages = await connector.list_messages("token123")

        assert len(messages) == 2

    async def test_applies_date_filter(self, connector):
        mock_resp = _make_httpx_response({"value": []})

        with patch("src.integrations.connectors.email_microsoft.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            await connector.list_messages("token123", since_datetime="2026-03-01T00:00:00Z")

        call_kwargs = mock_client.get.call_args
        params = call_kwargs.kwargs.get("params") or call_kwargs[1].get("params")
        assert "$filter" in params
        assert "2026-03-01T00:00:00Z" in params["$filter"]


class TestFetchContent:
    async def test_fetches_and_returns_records(self, connector, mock_integration):
        mock_resp = _make_httpx_response({"value": [_make_message()]})

        with (
            patch("src.integrations.connectors.email_microsoft.decrypt_token", return_value="token"),
            patch("src.integrations.connectors.email_microsoft.httpx.AsyncClient") as mock_cls,
        ):
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 1
        assert records[0].metadata["subject"] == "Test"
        assert records[0].metadata["from_email"] == "sender@example.com"
        assert records[0].metadata["body_content_type"] == "html"

    async def test_skips_large_emails(self, connector, mock_integration):
        big_body = "x" * (MAX_BODY_SIZE_BYTES + 1)
        msg = _make_message(body=big_body)
        mock_resp = _make_httpx_response({"value": [msg]})

        with (
            patch("src.integrations.connectors.email_microsoft.decrypt_token", return_value="token"),
            patch("src.integrations.connectors.email_microsoft.httpx.AsyncClient") as mock_cls,
        ):
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 0

    async def test_updates_cursor_after_fetch(self, connector, mock_integration):
        mock_resp = _make_httpx_response({"value": [_make_message()]})

        with (
            patch("src.integrations.connectors.email_microsoft.decrypt_token", return_value="token"),
            patch("src.integrations.connectors.email_microsoft.httpx.AsyncClient") as mock_cls,
        ):
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            await connector.fetch_content(mock_integration)

        assert mock_integration.config["last_sync_cursor"] == "2026-03-23T10:00:00Z"
