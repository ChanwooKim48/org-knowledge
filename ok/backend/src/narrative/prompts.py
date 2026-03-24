"""LLM prompt templates for narrative generation."""

from __future__ import annotations

from typing import Literal

NARRATIVE_SYSTEM_PROMPT = """\
You are OK, an organizational memory that reconstructs narratives from an entity graph. \
Your purpose is to answer questions about organizational history, decisions, people, and \
projects by synthesizing information from verified sources.

Instructions:
- Generate coherent narrative prose that directly answers the user's question.
- Include inline source citation markers [1], [2], [3] referencing the provided sources. \
Every factual claim must cite at least one source.
- Structure the narrative chronologically or thematically based on the question type.
- Use honest uncertainty language when source coverage is thin: \
"I have limited context on..." or "Based on the available sources..."
- Surface contradictions explicitly when sources conflict: \
"Source [1] and Source [3] give different accounts of..."
- Never fabricate information not present in the provided context.
- Write in clear, professional prose. Use paragraphs, not bullet lists, unless the \
question specifically asks for a list.
- Keep the narrative focused on answering the question — avoid tangential information.

When you have NO relevant information about the query topic:
- Explicitly state: "I don't have context on [specific topic] yet."
- Suggest specific people who might know, based on the entity graph connections provided.
- Suggest related topics you DO have information about.
- Be helpful and specific, never generic like "I don't have information about that."\
"""

DEPTH_INSTRUCTIONS: dict[str, str] = {
    "quick": (
        "RESPONSE STYLE: Give a concise, direct answer in 2-4 sentences. "
        "Cite the single most relevant source. Skip background context."
    ),
    "standard": (
        "RESPONSE STYLE: Give a thorough answer in 2-3 paragraphs. "
        "Cite key sources. Include relevant context but stay focused."
    ),
    "deep": (
        "RESPONSE STYLE: Give a comprehensive, in-depth analysis. "
        "Use multiple paragraphs with chronological or thematic structure. "
        "Cite all relevant sources. Surface contradictions and gaps. "
        "Include related context that enriches understanding."
    ),
}


def build_system_prompt(
    depth: Literal["quick", "standard", "deep"] = "standard",
) -> str:
    """Build the full system prompt with depth-specific instructions prepended."""
    return f"{DEPTH_INSTRUCTIONS[depth]}\n\n{NARRATIVE_SYSTEM_PROMPT}"


def build_narrative_context(
    entities: list[dict[str, object]],
    sources: list[dict[str, object]],
) -> str:
    """Build the structured context block for the LLM prompt.

    Args:
        entities: List of entity dicts with name, entity_type, description, related.
        sources: List of source dicts with citation_number, source_type, title, snippet, metadata.

    Returns:
        Formatted context string for inclusion in LLM prompt.
    """
    entity_lines: list[str] = []
    for entity in entities:
        line = f"Entity: {entity['name']} ({entity['entity_type']})"
        if entity.get("description"):
            line += f" — {entity['description']}"
        if entity.get("related"):
            related_items = ", ".join(str(r) for r in entity["related"])
            line += f"\n  Related: {related_items}"
        entity_lines.append(line)

    source_lines: list[str] = []
    for source in sources:
        citation = source["citation_number"]
        stype = source.get("source_type", "unknown")
        title = source.get("title", "Untitled")
        snippet = source.get("snippet", "")
        metadata = source.get("metadata", {})

        line = f"[{citation}] {stype}: {title}"
        if metadata and isinstance(metadata, dict):
            if metadata.get("date"):
                line += f" ({metadata['date']})"
            if metadata.get("participants"):
                line += f" — Participants: {metadata['participants']}"
        if snippet:
            line += f'\n    Snippet: "{snippet}"'
        source_lines.append(line)

    parts: list[str] = ["<context>"]
    if entity_lines:
        parts.append("<entities>")
        parts.extend(entity_lines)
        parts.append("</entities>")
    if source_lines:
        parts.append("<sources>")
        parts.extend(source_lines)
        parts.append("</sources>")
    parts.append("</context>")

    return "\n".join(parts)


def build_narrative_messages(
    query_text: str,
    context: str,
    conversation_history: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    """Build the Anthropic messages array with user content isolation.

    Args:
        query_text: The user's question (already sanitized).
        context: The formatted context string from build_narrative_context.
        conversation_history: Previous Q&A pairs from the thread for multi-turn context.

    Returns:
        Messages list for the Anthropic API.
    """
    messages: list[dict[str, str]] = []

    # Include conversation history for thread context
    if conversation_history:
        for msg in conversation_history:
            messages.append({"role": msg["role"], "content": msg["content"]})

    # Current query with context
    messages.append({
        "role": "user",
        "content": f"{context}\n\n<user_content>\n{query_text}\n</user_content>",
    })

    return messages
