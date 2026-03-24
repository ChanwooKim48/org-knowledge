"""Tests for SSE streaming in Vercel AI SDK Data Stream Protocol format."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from src.narrative.streaming import (
    UI_MESSAGE_STREAM_HEADERS,
    sse_event,
    stream_cached_response,
    stream_narrative_response,
)


class TestSseEvent:
    def test_basic_event_format(self):
        result = sse_event({"type": "start", "messageId": "msg-1"})
        assert result.startswith("data: ")
        assert result.endswith("\n\n")
        data = json.loads(result[6:].strip())
        assert data["type"] == "start"
        assert data["messageId"] == "msg-1"

    def test_text_delta_event(self):
        result = sse_event({"type": "text-delta", "id": "text-1", "delta": "Hello world"})
        data = json.loads(result[6:].strip())
        assert data["type"] == "text-delta"
        assert data["delta"] == "Hello world"

    def test_error_event(self):
        result = sse_event({"type": "error", "errorText": "Something went wrong"})
        data = json.loads(result[6:].strip())
        assert data["type"] == "error"
        assert data["errorText"] == "Something went wrong"


class TestUIMessageStreamHeaders:
    def test_required_headers_present(self):
        assert UI_MESSAGE_STREAM_HEADERS["content-type"] == "text/event-stream"
        assert UI_MESSAGE_STREAM_HEADERS["cache-control"] == "no-cache"
        assert UI_MESSAGE_STREAM_HEADERS["x-vercel-ai-ui-message-stream"] == "v1"
        assert UI_MESSAGE_STREAM_HEADERS["x-accel-buffering"] == "no"


class TestStreamCachedResponse:
    @pytest.mark.asyncio
    async def test_cached_response_format(self):
        events: list[str] = []
        async for event in stream_cached_response("Cached narrative text", "msg-123"):
            events.append(event)

        assert len(events) == 6

        # Verify start event
        start = json.loads(events[0][6:].strip())
        assert start["type"] == "start"
        assert start["messageId"] == "msg-123"

        # Verify text-start
        text_start = json.loads(events[1][6:].strip())
        assert text_start["type"] == "text-start"

        # Verify text-delta with full cached content
        delta = json.loads(events[2][6:].strip())
        assert delta["type"] == "text-delta"
        assert delta["delta"] == "Cached narrative text"

        # Verify text-end
        text_end = json.loads(events[3][6:].strip())
        assert text_end["type"] == "text-end"

        # Verify finish
        finish = json.loads(events[4][6:].strip())
        assert finish["type"] == "finish"
        assert finish["finishReason"] == "stop"

        # Verify DONE sentinel
        assert events[5] == "data: [DONE]\n\n"


class TestStreamNarrativeResponse:
    @pytest.mark.asyncio
    async def test_successful_stream(self):
        mock_request = AsyncMock()
        mock_request.is_disconnected = AsyncMock(return_value=False)

        # Mock the Anthropic stream
        mock_stream = AsyncMock()
        mock_stream.__aenter__ = AsyncMock(return_value=mock_stream)
        mock_stream.__aexit__ = AsyncMock(return_value=False)

        async def mock_text_stream():
            yield "The "
            yield "answer "
            yield "is here."

        mock_stream.text_stream = mock_text_stream()

        with patch("src.narrative.streaming.AsyncAnthropic") as mock_anthropic_cls:
            mock_client = MagicMock()
            mock_client.messages.stream.return_value = mock_stream
            mock_anthropic_cls.return_value = mock_client

            events: list[str] = []
            async for event in stream_narrative_response(
                request=mock_request,
                system_prompt="Test prompt",
                messages=[{"role": "user", "content": "Test query"}],
                response_id="resp-1",
            ):
                events.append(event)

        # Should have: start, text-start, 3x text-delta, text-end, finish, DONE
        assert len(events) == 8

        # Verify structure
        start = json.loads(events[0][6:].strip())
        assert start["type"] == "start"

        text_start = json.loads(events[1][6:].strip())
        assert text_start["type"] == "text-start"

        delta1 = json.loads(events[2][6:].strip())
        assert delta1["type"] == "text-delta"
        assert delta1["delta"] == "The "

        delta2 = json.loads(events[3][6:].strip())
        assert delta2["delta"] == "answer "

        delta3 = json.loads(events[4][6:].strip())
        assert delta3["delta"] == "is here."

        text_end = json.loads(events[5][6:].strip())
        assert text_end["type"] == "text-end"

        finish = json.loads(events[6][6:].strip())
        assert finish["type"] == "finish"

        assert events[7] == "data: [DONE]\n\n"

    @pytest.mark.asyncio
    async def test_stream_error_handling(self):
        mock_request = AsyncMock()
        mock_request.is_disconnected = AsyncMock(return_value=False)

        with patch("src.narrative.streaming.AsyncAnthropic") as mock_anthropic_cls:
            mock_client = MagicMock()
            mock_client.messages.stream.side_effect = Exception("API error")
            mock_anthropic_cls.return_value = mock_client

            events: list[str] = []
            async for event in stream_narrative_response(
                request=mock_request,
                system_prompt="Test prompt",
                messages=[{"role": "user", "content": "Test query"}],
                response_id="resp-err",
            ):
                events.append(event)

        # Should have: start, text-start, error, text-end, finish, DONE
        assert len(events) == 6

        error = json.loads(events[2][6:].strip())
        assert error["type"] == "error"
        # In dev mode, shows actual error; in production, shows generic message
        assert error["errorText"]  # Non-empty error text

    @pytest.mark.asyncio
    async def test_client_disconnect(self):
        mock_request = AsyncMock()
        # Client disconnects after first chunk
        mock_request.is_disconnected = AsyncMock(side_effect=[False, True])

        mock_stream = AsyncMock()
        mock_stream.__aenter__ = AsyncMock(return_value=mock_stream)
        mock_stream.__aexit__ = AsyncMock(return_value=False)

        async def mock_text_stream():
            yield "First chunk"
            yield "Second chunk"

        mock_stream.text_stream = mock_text_stream()

        with patch("src.narrative.streaming.AsyncAnthropic") as mock_anthropic_cls:
            mock_client = MagicMock()
            mock_client.messages.stream.return_value = mock_stream
            mock_anthropic_cls.return_value = mock_client

            events: list[str] = []
            async for event in stream_narrative_response(
                request=mock_request,
                system_prompt="Test prompt",
                messages=[{"role": "user", "content": "Test query"}],
                response_id="resp-dc",
            ):
                events.append(event)

        # Should still get only first delta + proper termination
        deltas = [e for e in events if '"text-delta"' in e]
        assert len(deltas) == 1
