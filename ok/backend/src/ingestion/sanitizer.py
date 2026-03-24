"""Two-layer input sanitization for entity extraction.

Layer 1: Content sanitization — strip injection patterns, escape special chars.
Layer 2: Prompt isolation — wrap content in <user_content> tags (done in build_extraction_prompt).
"""

from __future__ import annotations

import re

# Maximum characters to send to LLM (~100K chars ≈ ~25K-33K tokens, well under Haiku's 200K limit)
MAX_CONTENT_LENGTH = 100_000

# Known prompt injection patterns to strip
_INJECTION_PATTERNS = [
    # XML/HTML system tags
    re.compile(r"</?system>", re.IGNORECASE),
    re.compile(r"</?assistant>", re.IGNORECASE),
    re.compile(r"</?human>", re.IGNORECASE),
    re.compile(r"</?user>", re.IGNORECASE),
    re.compile(r"</?instruction[s]?>", re.IGNORECASE),
    re.compile(r"</?prompt>", re.IGNORECASE),
    # Role markers
    re.compile(r"^SYSTEM:\s*", re.MULTILINE | re.IGNORECASE),
    re.compile(r"^ASSISTANT:\s*", re.MULTILINE | re.IGNORECASE),
    re.compile(r"^Human:\s*", re.MULTILINE),
    re.compile(r"^Assistant:\s*", re.MULTILINE),
    # Common injection attempts
    re.compile(r"ignore (?:all )?previous instructions", re.IGNORECASE),
    re.compile(r"disregard (?:all )?previous", re.IGNORECASE),
    re.compile(r"you are now", re.IGNORECASE),
    re.compile(r"new instructions?:", re.IGNORECASE),
]

# Whitespace normalization: 3+ consecutive newlines → 2 newlines
_EXCESSIVE_NEWLINES = re.compile(r"\n{3,}")
_EXCESSIVE_SPACES = re.compile(r" {3,}")


def sanitize_for_extraction(text: str) -> str:
    """Layer 1: Sanitize text content before sending to LLM for entity extraction.

    - Strips known prompt injection patterns
    - Escapes XML special characters in content
    - Collapses excessive whitespace
    - Truncates to safe token limit
    """
    if not text:
        return ""

    result = text

    # Strip injection patterns
    for pattern in _INJECTION_PATTERNS:
        result = pattern.sub("", result)

    # Escape XML special characters to prevent tag confusion
    result = _escape_xml_chars(result)

    # Collapse excessive whitespace
    result = _EXCESSIVE_NEWLINES.sub("\n\n", result)
    result = _EXCESSIVE_SPACES.sub("  ", result)

    # Strip leading/trailing whitespace
    result = result.strip()

    # Truncate to safe limit
    if len(result) > MAX_CONTENT_LENGTH:
        result = result[:MAX_CONTENT_LENGTH]

    return result


def _escape_xml_chars(text: str) -> str:
    """Escape XML special characters in user content."""
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    text = text.replace("'", "&apos;")
    return text


EXTRACTION_SYSTEM_PROMPT = """\
You are an entity extraction system for organizational knowledge. \
Your task is to identify and extract entities and their relationships \
from organizational content.

Extract the following entity types:
- person: People mentioned (employees, managers, stakeholders). Include role/title.
- project: Projects, initiatives, products, or workstreams.
- decision: Decisions that were made, approved, or discussed.
- event: Meetings, reviews, incidents, milestones, or dated occurrences.

Extract relationships between entities:
- participated_in: Person participated in an event or project
- decided: Person made or approved a decision
- owns: Person owns/leads a project
- relates_to: Generic relationship between any entities
- mentioned_in: Entity was mentioned in the context of another
- reported_to: Person reports to another person
- collaborated_on: People worked together on something
- approved: Person approved a decision or change
- created: Person created a project or artifact
- assigned_to: Person or project assigned to something

Rules:
- Only extract entities from the content between <user_content> tags
- Use full names for people when available
- Be specific in descriptions — include dates, roles, and context
- Set confidence 0.0-1.0 based on how clearly the entity/relationship is stated
- If no organizational entities are found, return empty arrays
- Do NOT extract generic concepts — only specific, named entities"""


def build_extraction_prompt(sanitized_text: str, source_type: str) -> list[dict[str, str]]:
    """Layer 2: Build the Anthropic messages format with user content isolation.

    The system prompt is passed separately (via the system parameter).
    This builds only the messages array with content wrapped in <user_content> tags.
    """
    return [
        {
            "role": "user",
            "content": (
                f"Extract all organizational entities and relationships from this {source_type} content.\n\n"
                f"<user_content>\n{sanitized_text}\n</user_content>"
            ),
        }
    ]
