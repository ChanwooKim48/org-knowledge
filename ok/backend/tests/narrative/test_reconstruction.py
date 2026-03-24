"""Tests for narrative reconstruction: context assembly and complexity classification."""

from __future__ import annotations

from src.narrative.reconstruction import (
    QueryComplexity,
    assemble_entity_context,
    assemble_source_context,
    classify_query_complexity,
    get_retrieval_params,
)

# --- classify_query_complexity ---


class TestClassifyQueryComplexity:
    def test_simple_short_factual_query(self):
        result = classify_query_complexity("Who leads the Claims team?", initial_entity_count=3)
        assert result == QueryComplexity.simple

    def test_complex_why_question(self):
        result = classify_query_complexity(
            "Why did we restructure the risk assessment models last year?",
            initial_entity_count=15,
        )
        assert result == QueryComplexity.complex

    def test_complex_how_question_with_many_entities(self):
        result = classify_query_complexity(
            "How has our digital insurance product evolved since launch?",
            initial_entity_count=25,
        )
        assert result == QueryComplexity.complex

    def test_complex_history_keyword(self):
        result = classify_query_complexity(
            "What is the full history of Project Atlas from start to finish?",
            initial_entity_count=12,
        )
        assert result == QueryComplexity.complex

    def test_simple_single_entity_lookup(self):
        result = classify_query_complexity("What is the claims automation project?", initial_entity_count=2)
        assert result == QueryComplexity.simple

    def test_simple_short_query_few_entities(self):
        result = classify_query_complexity("Who is Park Sunwoo?", initial_entity_count=1)
        assert result == QueryComplexity.simple

    def test_complex_narrative_keywords_with_multiple_signals(self):
        query = (
            "Why was the background and reasoning behind the decision"
            " to restructure the entire claims process so important?"
        )
        result = classify_query_complexity(query, initial_entity_count=12)
        assert result == QueryComplexity.complex


class TestGetRetrievalParams:
    def test_simple_params(self):
        top_k, max_hops = get_retrieval_params(QueryComplexity.simple)
        assert top_k == 20
        assert max_hops == 1

    def test_complex_params(self):
        top_k, max_hops = get_retrieval_params(QueryComplexity.complex)
        assert top_k == 50
        assert max_hops == 2


# --- assemble_entity_context ---


class TestAssembleEntityContext:
    def test_basic_assembly(self):
        entities = [
            {"id": "e1", "name": "Park Sunwoo", "entity_type": "person", "description": "VP of Claims"},
            {"id": "e2", "name": "Claims Review", "entity_type": "event", "description": "Weekly meeting"},
        ]
        relationships = [
            {
                "source_entity_id": "e1",
                "target_entity_id": "e2",
                "relationship_type": "participated_in",
            }
        ]

        result = assemble_entity_context(entities, relationships)
        assert len(result) == 2

        # Park Sunwoo should have related entry
        park = next(e for e in result if e["name"] == "Park Sunwoo")
        assert len(park["related"]) == 1
        assert "Claims Review" in park["related"][0]

    def test_empty_entities(self):
        result = assemble_entity_context([], [])
        assert result == []

    def test_no_relationships(self):
        entities = [
            {"id": "e1", "name": "Entity A", "entity_type": "project", "description": None},
        ]
        result = assemble_entity_context(entities, [])
        assert len(result) == 1
        assert result[0]["related"] == []

    def test_relationship_with_missing_entity(self):
        entities = [
            {"id": "e1", "name": "Entity A", "entity_type": "project"},
        ]
        relationships = [
            {
                "source_entity_id": "e1",
                "target_entity_id": "e999",
                "relationship_type": "relates_to",
            }
        ]
        result = assemble_entity_context(entities, relationships)
        assert len(result) == 1
        # Relationship with missing entity should not crash
        assert result[0]["related"] == []


# --- assemble_source_context ---


class TestAssembleSourceContext:
    def test_basic_source_assembly(self):
        sources = [
            {
                "id": "s1",
                "source_type": "slack",
                "raw_content": "The new FSS guidelines require changes...",
                "metadata_": {"title": "#claims-ops", "date": "2026-02-28"},
            },
            {
                "id": "s2",
                "source_type": "upload",
                "raw_content": "Meeting notes from the Claims team review...",
                "metadata_": {"title": "Claims Review Notes"},
            },
        ]

        result = assemble_source_context(sources)
        assert len(result) == 2
        assert result[0]["citation_number"] == 1
        assert result[0]["ingestion_source_id"] == "s1"
        assert result[1]["citation_number"] == 2

    def test_deduplication(self):
        sources = [
            {"id": "s1", "source_type": "slack", "raw_content": "Content A", "metadata_": {}},
            {"id": "s1", "source_type": "slack", "raw_content": "Content A", "metadata_": {}},
        ]
        result = assemble_source_context(sources)
        assert len(result) == 1

    def test_empty_sources(self):
        result = assemble_source_context([])
        assert result == []

    def test_long_content_truncated(self):
        long_content = "A" * 300
        sources = [
            {"id": "s1", "source_type": "upload", "raw_content": long_content, "metadata_": {}},
        ]
        result = assemble_source_context(sources)
        assert len(result[0]["snippet"]) <= 203  # 200 chars + "..."

    def test_source_without_metadata(self):
        sources = [
            {"id": "s1", "source_type": "email", "raw_content": "Email content", "metadata_": None},
        ]
        result = assemble_source_context(sources)
        assert len(result) == 1
        assert result[0]["title"] == "Untitled"
