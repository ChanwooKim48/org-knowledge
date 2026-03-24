"""Narrative reconstruction: context assembly and complexity classification."""

from __future__ import annotations

import enum

import structlog

logger = structlog.get_logger()

# Complexity thresholds
SIMPLE_ENTITY_THRESHOLD = 10
SIMPLE_HOP_DEPTH = 1
COMPLEX_HOP_DEPTH = 2
SIMPLE_TOP_K = 20
COMPLEX_TOP_K = 50


class QueryComplexity(enum.StrEnum):
    simple = "simple"
    complex = "complex"


def classify_query_complexity(
    query_text: str,
    initial_entity_count: int,
) -> QueryComplexity:
    """Classify query complexity based on query structure and initial retrieval results.

    Simple: single entity lookup, factual questions, short queries.
    Complex: multi-entity narrative, why/how questions, long queries.
    """
    # Heuristics for complexity
    complexity_signals = 0

    # Long queries tend to be complex
    if len(query_text.split()) > 15:
        complexity_signals += 1

    # Questions starting with why/how tend to require narrative reconstruction
    lower = query_text.lower().strip()
    if lower.startswith(("why ", "how ", "what happened", "what's the history", "what is the full")):
        complexity_signals += 1

    # Multiple entity mentions suggest cross-entity traversal
    if initial_entity_count > SIMPLE_ENTITY_THRESHOLD:
        complexity_signals += 1

    # Keywords suggesting narrative reconstruction
    narrative_keywords = [
        "history", "timeline", "story", "background", "context",
        "evolution", "changed", "restructure", "decision", "reasoning",
    ]
    if any(kw in lower for kw in narrative_keywords):
        complexity_signals += 1

    if complexity_signals >= 2:
        return QueryComplexity.complex
    return QueryComplexity.simple


def get_retrieval_params(complexity: QueryComplexity) -> tuple[int, int]:
    """Return (top_k, max_hops) based on query complexity."""
    if complexity == QueryComplexity.simple:
        return SIMPLE_TOP_K, SIMPLE_HOP_DEPTH
    return COMPLEX_TOP_K, COMPLEX_HOP_DEPTH


def assemble_entity_context(
    entities: list[dict[str, object]],
    relationships: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Assemble entity context with their relationships for prompt building.

    Groups relationships by entity and attaches as 'related' list.
    """
    # Build entity lookup
    entity_map: dict[str, dict[str, object]] = {}
    for entity in entities:
        eid = str(entity["id"])
        entity_map[eid] = {
            "id": eid,
            "name": entity["name"],
            "entity_type": entity["entity_type"],
            "description": entity.get("description"),
            "related": [],
        }

    # Attach relationships
    for rel in relationships:
        source_id = str(rel["source_entity_id"])
        target_id = str(rel["target_entity_id"])
        rel_type = rel.get("relationship_type", "relates_to")

        if source_id in entity_map and target_id in entity_map:
            target_name = entity_map[target_id]["name"]
            target_type = entity_map[target_id]["entity_type"]
            related_list = entity_map[source_id]["related"]
            if isinstance(related_list, list):
                related_list.append(f"{target_name} [{target_type}] ({rel_type})")

    return list(entity_map.values())


def assemble_source_context(
    sources: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Assign citation numbers and format sources for prompt building.

    Deduplicates by ingestion_source_id and assigns sequential citation numbers.
    """
    seen: dict[str, int] = {}
    numbered_sources: list[dict[str, object]] = []
    citation = 1

    for source in sources:
        source_id = str(source["id"])
        if source_id in seen:
            continue
        seen[source_id] = citation

        raw_content = str(source.get("raw_content", ""))
        snippet = raw_content[:200] + "..." if len(raw_content) > 200 else raw_content

        metadata = source.get("metadata_") or source.get("metadata") or {}

        numbered_sources.append({
            "ingestion_source_id": source_id,
            "citation_number": citation,
            "source_type": str(source.get("source_type", "unknown")),
            "title": str(metadata.get("title", "Untitled") if isinstance(metadata, dict) else "Untitled"),
            "snippet": snippet,
            "metadata": metadata,
        })
        citation += 1

    return numbered_sources
