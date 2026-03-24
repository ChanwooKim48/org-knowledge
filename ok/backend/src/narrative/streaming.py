"""SSE streaming implementing Vercel AI SDK Data Stream Protocol (UI Message Stream v1)."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator

import structlog
from anthropic import AsyncAnthropic
from fastapi import Request

from src.core.config import settings

logger = structlog.get_logger()

# Vercel AI SDK UI Message Stream v1 required headers
UI_MESSAGE_STREAM_HEADERS = {
    "content-type": "text/event-stream",
    "cache-control": "no-cache",
    "connection": "keep-alive",
    "x-vercel-ai-ui-message-stream": "v1",
    "x-accel-buffering": "no",
}

# Default model for narrative generation
DEFAULT_NARRATIVE_MODEL = "claude-sonnet-4-20250514"


def sse_event(data: dict[str, object]) -> str:
    """Format a single SSE event."""
    return f"data: {json.dumps(data)}\n\n"


async def stream_narrative_response(
    request: Request,
    system_prompt: str,
    messages: list[dict[str, str]],
    response_id: str,
    max_tokens: int = 4096,
    model: str | None = None,
    response_mode: str = "standard",
    thread_id: str | None = None,
) -> AsyncGenerator[str]:
    """Stream narrative from Anthropic in Vercel AI SDK UI Message Stream v1 format.

    Yields SSE events: start -> text-start -> text-delta* -> text-end -> finish -> [DONE]
    """
    llm_model = model or DEFAULT_NARRATIVE_MODEL
    accumulated_text = ""

    # Start message — custom data goes in messageMetadata (z.strictObject rejects unknown fields)
    start_data: dict[str, object] = {
        "type": "start",
        "messageId": response_id,
        "messageMetadata": {
            "response_mode": response_mode,
            "thread_id": thread_id,
        },
    }
    yield sse_event(start_data)

    # Start text block
    yield sse_event({"type": "text-start", "id": "text-1"})

    try:
        client = AsyncAnthropic(api_key=settings.anthropic_api_key or None)

        async with client.messages.stream(
            model=llm_model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=messages,
        ) as stream:
            async for text in stream.text_stream:
                if await request.is_disconnected():
                    logger.info("client_disconnected", response_id=response_id)
                    break
                accumulated_text += text
                yield sse_event({"type": "text-delta", "id": "text-1", "delta": text})

    except Exception as e:
        logger.error("narrative_stream_error", error=str(e), response_id=response_id)
        error_text = str(e) if settings.environment == "development" else "Failed to generate narrative. Please try again."
        yield sse_event({"type": "error", "errorText": error_text})

    # End text block
    yield sse_event({"type": "text-end", "id": "text-1"})

    # Finish message
    yield sse_event({"type": "finish", "finishReason": "stop"})

    # Terminal sentinel
    yield "data: [DONE]\n\n"


async def stream_cached_response(
    cached_text: str,
    response_id: str,
) -> AsyncGenerator[str]:
    """Stream a cached narrative response in Vercel AI SDK format.

    Sends the full text as a single delta for efficiency.
    """
    yield sse_event({"type": "start", "messageId": response_id})
    yield sse_event({"type": "text-start", "id": "text-1"})
    yield sse_event({"type": "text-delta", "id": "text-1", "delta": cached_text})
    yield sse_event({"type": "text-end", "id": "text-1"})
    yield sse_event({"type": "finish", "finishReason": "stop"})
    yield "data: [DONE]\n\n"
