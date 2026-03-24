"""Tests for the Gmail email connector."""

from __future__ import annotations

import base64
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from src.integrations.connectors.email_google import (
    MAX_EMAIL_SIZE_BYTES,
    EmailGoogleConnector,
    extract_body_from_payload,
    extract_headers,
)


@pytest.fixture
def connector():
    return EmailGoogleConnector()


@pytest.fixture
def mock_integration():
    mock = MagicMock()
    mock.id = "int_eg_123"
    mock.oauth_access_token = "encrypted_token"
    mock.config = {
        "last_sync_cursor": None,
        "last_sync_timestamp": None,
    }
    return mock


def _make_httpx_response(json_data: dict, status_code: int = 200) -> httpx.Response:
    request = httpx.Request("GET", "https://example.com")
    return httpx.Response(status_code=status_code, json=json_data, request=request)


def _encode_base64url(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("utf-8").rstrip("=")


class TestListMessages:
    async def test_returns_message_ids(self, connector):
        mock_resp = _make_httpx_response({
            "messages": [
                {"id": "msg1", "threadId": "t1"},
                {"id": "msg2", "threadId": "t2"},
            ],
        })

        with patch("src.integrations.connectors.email_google.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            messages = await connector.list_messages("token123")

        assert len(messages) == 2
        assert messages[0]["id"] == "msg1"

    async def test_handles_pagination(self, connector):
        page1 = _make_httpx_response({
            "messages": [{"id": "msg1", "threadId": "t1"}],
            "nextPageToken": "page2_token",
        })
        page2 = _make_httpx_response({
            "messages": [{"id": "msg2", "threadId": "t2"}],
        })

        with patch("src.integrations.connectors.email_google.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[page1, page2])
            mock_cls.return_value = mock_client

            messages = await connector.list_messages("token123")

        assert len(messages) == 2

    async def test_applies_after_filter(self, connector):
        mock_resp = _make_httpx_response({"messages": []})

        with patch("src.integrations.connectors.email_google.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            await connector.list_messages("token123", after_timestamp="1742688000")

        call_kwargs = mock_client.get.call_args
        assert "after:1742688000" in str(call_kwargs)


class TestGetMessage:
    async def test_returns_full_message(self, connector):
        msg_data = {
            "id": "msg1",
            "threadId": "t1",
            "internalDate": "1742688000000",
            "sizeEstimate": 1234,
            "payload": {"mimeType": "text/plain", "body": {"data": _encode_base64url("Hello")}},
        }
        mock_resp = _make_httpx_response(msg_data)

        with patch("src.integrations.connectors.email_google.httpx.AsyncClient") as mock_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_resp)
            mock_cls.return_value = mock_client

            result = await connector.get_message("token123", "msg1")

        assert result["id"] == "msg1"
        assert result["sizeEstimate"] == 1234


class TestExtractBody:
    def test_single_part_plain_text(self):
        payload = {
            "mimeType": "text/plain",
            "body": {"data": _encode_base64url("Hello World")},
        }
        text, mime = extract_body_from_payload(payload)
        assert text == "Hello World"
        assert mime == "text/plain"

    def test_single_part_html(self):
        payload = {
            "mimeType": "text/html",
            "body": {"data": _encode_base64url("<p>Hello</p>")},
        }
        text, mime = extract_body_from_payload(payload)
        assert text == "<p>Hello</p>"
        assert mime == "text/html"

    def test_multipart_prefers_plain(self):
        payload = {
            "mimeType": "multipart/alternative",
            "parts": [
                {"mimeType": "text/plain", "body": {"data": _encode_base64url("Plain text")}},
                {"mimeType": "text/html", "body": {"data": _encode_base64url("<p>HTML</p>")}},
            ],
        }
        text, mime = extract_body_from_payload(payload)
        assert text == "Plain text"
        assert mime == "text/plain"

    def test_multipart_falls_back_to_html(self):
        payload = {
            "mimeType": "multipart/alternative",
            "parts": [
                {"mimeType": "text/html", "body": {"data": _encode_base64url("<p>HTML only</p>")}},
            ],
        }
        text, mime = extract_body_from_payload(payload)
        assert text == "<p>HTML only</p>"
        assert mime == "text/html"

    def test_nested_multipart(self):
        payload = {
            "mimeType": "multipart/mixed",
            "parts": [
                {
                    "mimeType": "multipart/alternative",
                    "parts": [
                        {"mimeType": "text/plain", "body": {"data": _encode_base64url("Nested plain")}},
                        {"mimeType": "text/html", "body": {"data": _encode_base64url("<p>Nested HTML</p>")}},
                    ],
                },
                {"mimeType": "application/pdf", "body": {"data": ""}},
            ],
        }
        text, mime = extract_body_from_payload(payload)
        assert text == "Nested plain"
        assert mime == "text/plain"

    def test_empty_body(self):
        payload = {"mimeType": "text/plain", "body": {}}
        text, mime = extract_body_from_payload(payload)
        assert text == ""


class TestExtractHeaders:
    def test_extracts_key_headers(self):
        headers = [
            {"name": "Subject", "value": "Test Email"},
            {"name": "From", "value": "sender@example.com"},
            {"name": "To", "value": "recipient@example.com"},
            {"name": "Date", "value": "Mon, 23 Mar 2026 10:00:00 +0000"},
            {"name": "Message-ID", "value": "<abc123@example.com>"},
        ]
        result = extract_headers(headers)
        assert result["subject"] == "Test Email"
        assert result["from"] == "sender@example.com"
        assert result["to"] == "recipient@example.com"
        assert result["message_id"] == "<abc123@example.com>"

    def test_missing_headers_return_empty(self):
        result = extract_headers([])
        assert result["subject"] == ""
        assert result["from"] == ""


class TestFetchContent:
    async def test_skips_large_emails(self, connector, mock_integration):
        """Emails exceeding MAX_EMAIL_SIZE_BYTES are skipped."""
        msg_list_resp = _make_httpx_response({"messages": [{"id": "msg1", "threadId": "t1"}]})
        msg_detail_resp = _make_httpx_response({
            "id": "msg1",
            "threadId": "t1",
            "internalDate": "1742688000000",
            "sizeEstimate": MAX_EMAIL_SIZE_BYTES + 1,
            "payload": {"mimeType": "text/plain", "body": {"data": _encode_base64url("Big")}},
        })

        with (
            patch("src.integrations.connectors.email_google.decrypt_token", return_value="token"),
            patch("src.integrations.connectors.email_google.httpx.AsyncClient") as mock_cls,
        ):
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[msg_list_resp, msg_detail_resp])
            mock_cls.return_value = mock_client

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 0

    async def test_fetches_and_returns_records(self, connector, mock_integration):
        """Successful fetch returns IngestionRecords with metadata."""
        msg_list_resp = _make_httpx_response({
            "messages": [{"id": "msg1", "threadId": "t1"}],
        })
        msg_detail_resp = _make_httpx_response({
            "id": "msg1",
            "threadId": "t1",
            "internalDate": "1742688000000",
            "sizeEstimate": 500,
            "payload": {
                "mimeType": "text/plain",
                "headers": [
                    {"name": "Subject", "value": "Test"},
                    {"name": "From", "value": "a@b.com"},
                    {"name": "To", "value": "c@d.com"},
                    {"name": "Date", "value": "Mon, 23 Mar 2026"},
                    {"name": "Message-ID", "value": "<m1@b.com>"},
                ],
                "body": {"data": _encode_base64url("Email body text")},
            },
        })

        with (
            patch("src.integrations.connectors.email_google.decrypt_token", return_value="token"),
            patch("src.integrations.connectors.email_google.httpx.AsyncClient") as mock_cls,
        ):
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(side_effect=[msg_list_resp, msg_detail_resp])
            mock_cls.return_value = mock_client

            records = await connector.fetch_content(mock_integration)

        assert len(records) == 1
        assert records[0].content == "Email body text"
        assert records[0].metadata["subject"] == "Test"
        assert records[0].metadata["from_email"] == "a@b.com"
        assert records[0].metadata["body_type"] == "text/plain"
