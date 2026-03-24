"""Tests for SlackExtractor."""

import pytest
from src.ingestion.extractors.slack import SlackExtractor


@pytest.fixture
def extractor():
    return SlackExtractor()


async def test_extracts_message_text(extractor):
    """Extracts and normalizes message content."""
    content = "[U001] (1234567890.123456): Hello team\n[U002] (1234567891.123456): Good morning"
    result = await extractor.extract(content.encode("utf-8"))
    assert "Hello team" in result
    assert "Good morning" in result


async def test_strips_empty_lines(extractor):
    """Empty lines are removed from output."""
    content = "Line 1\n\n\nLine 2\n\n"
    result = await extractor.extract(content.encode("utf-8"))
    lines = result.split("\n")
    assert len(lines) == 2
    assert lines[0] == "Line 1"
    assert lines[1] == "Line 2"


async def test_handles_empty_input(extractor):
    """Empty input returns empty string."""
    result = await extractor.extract(b"")
    assert result == ""


async def test_handles_unicode_messages(extractor):
    """Unicode messages (Korean, etc.) are preserved."""
    content = "[U001] (123): 안녕하세요 팀\n[U002] (124): 좋은 아침입니다"
    result = await extractor.extract(content.encode("utf-8"))
    assert "안녕하세요" in result
    assert "좋은 아침입니다" in result


async def test_handles_latin1_fallback(extractor):
    """Falls back to latin-1 when UTF-8 decoding fails."""
    # Create bytes that are valid latin-1 but not UTF-8
    content = b"Message with \xe9\xe8\xea characters"
    result = await extractor.extract(content)
    assert "characters" in result
