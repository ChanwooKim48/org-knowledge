"""Tests for entity resolution and deduplication service."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from src.graph.models import Entity, EntitySource, EntityType, PendingResolution
from src.graph.resolution import EntityResolutionService, _normalize_pair
from src.graph.schemas import ResolutionCandidate

# --- Helpers ---


def _mock_entity(
    id: str = "ent-1",
    org_id: str = "org-1",
    name: str = "Test Entity",
    entity_type: EntityType = EntityType.person,
    description: str | None = None,
    properties: dict | None = None,
    embedding: list[float] | None = None,
    first_seen_at: datetime | None = None,
    last_seen_at: datetime | None = None,
    merged_into_id: str | None = None,
    entity_sources: list | None = None,
) -> MagicMock:
    """Create a mock Entity object with the specified attributes."""
    entity = MagicMock(spec=Entity)
    entity.id = id
    entity.org_id = org_id
    entity.name = name
    entity.entity_type = entity_type
    entity.description = description
    entity.properties = properties
    entity.embedding = embedding
    entity.confidence_score = None
    entity.first_seen_at = first_seen_at
    entity.last_seen_at = last_seen_at
    entity.merged_into_id = merged_into_id
    entity.entity_sources = entity_sources or []
    entity.source_relationships = []
    entity.target_relationships = []
    return entity


def _mock_entity_source(
    id: str = "es-1",
    entity_id: str = "ent-1",
    ingestion_source_id: str = "is-1",
    org_id: str = "org-1",
) -> MagicMock:
    """Create a mock EntitySource object."""
    es = MagicMock(spec=EntitySource)
    es.id = id
    es.entity_id = entity_id
    es.ingestion_source_id = ingestion_source_id
    es.org_id = org_id
    return es


# --- normalize_pair tests ---


def test_normalize_pair_already_ordered():
    assert _normalize_pair("aaa", "bbb") == ("aaa", "bbb")


def test_normalize_pair_reversed():
    assert _normalize_pair("bbb", "aaa") == ("aaa", "bbb")


def test_normalize_pair_equal():
    assert _normalize_pair("aaa", "aaa") == ("aaa", "aaa")


# --- Fixtures ---


@pytest.fixture
def service():
    mock_embedding = MagicMock()
    mock_embedding.generate_embedding = AsyncMock(return_value=[0.1] * 1536)
    mock_embedding.build_embedding_input = MagicMock(return_value="test input")
    return EntityResolutionService(embedding_service=mock_embedding)


# --- choose_canonical tests ---


class TestChooseCanonical:
    async def test_more_sources_wins(self, service):
        session = AsyncMock()
        # entity_a has 3 sources, entity_b has 1
        session.execute = AsyncMock(
            side_effect=[
                MagicMock(scalar=MagicMock(return_value=3)),
                MagicMock(scalar=MagicMock(return_value=1)),
            ]
        )
        entity_a = _mock_entity(id="a", name="Park Sunwoo")
        entity_b = _mock_entity(id="b", name="Sunwoo Park")

        canonical, to_merge = await service.choose_canonical(session, entity_a, entity_b)
        assert canonical.id == "a"
        assert to_merge.id == "b"

    async def test_fewer_sources_loses(self, service):
        session = AsyncMock()
        session.execute = AsyncMock(
            side_effect=[
                MagicMock(scalar=MagicMock(return_value=1)),
                MagicMock(scalar=MagicMock(return_value=5)),
            ]
        )
        entity_a = _mock_entity(id="a")
        entity_b = _mock_entity(id="b")

        canonical, to_merge = await service.choose_canonical(session, entity_a, entity_b)
        assert canonical.id == "b"
        assert to_merge.id == "a"

    async def test_earlier_first_seen_wins(self, service):
        session = AsyncMock()
        session.execute = AsyncMock(
            side_effect=[
                MagicMock(scalar=MagicMock(return_value=2)),
                MagicMock(scalar=MagicMock(return_value=2)),
            ]
        )
        entity_a = _mock_entity(id="a", first_seen_at=datetime(2026, 1, 1, tzinfo=UTC))
        entity_b = _mock_entity(id="b", first_seen_at=datetime(2026, 3, 1, tzinfo=UTC))

        canonical, to_merge = await service.choose_canonical(session, entity_a, entity_b)
        assert canonical.id == "a"
        assert to_merge.id == "b"

    async def test_description_presence_wins(self, service):
        session = AsyncMock()
        session.execute = AsyncMock(
            side_effect=[
                MagicMock(scalar=MagicMock(return_value=2)),
                MagicMock(scalar=MagicMock(return_value=2)),
            ]
        )
        entity_a = _mock_entity(id="a", description=None)
        entity_b = _mock_entity(id="b", description="Has description")

        canonical, to_merge = await service.choose_canonical(session, entity_a, entity_b)
        assert canonical.id == "b"
        assert to_merge.id == "a"


# --- merge_entities tests ---


class TestMergeEntities:
    async def test_merge_sets_merged_into_id(self, service):
        session = AsyncMock()
        canonical = _mock_entity(
            id="canonical",
            name="Park Sunwoo",
            description="VP of Claims",
            entity_sources=[],
        )
        merged = _mock_entity(
            id="merged",
            name="Sunwoo Park",
            description="Claims Operations lead",
            entity_sources=[],
        )

        session.get = AsyncMock(side_effect=lambda cls, id, **kw: canonical if id == "canonical" else merged)
        mock_result = MagicMock()
        mock_result.all.return_value = []
        session.execute = AsyncMock(return_value=mock_result)
        session.flush = AsyncMock()

        result = await service.merge_entities(session, "org-1", "canonical", "merged")

        assert merged.merged_into_id == "canonical"
        assert result.canonical_entity_id == "canonical"
        assert result.merged_entity_id == "merged"

    async def test_merge_enriches_description(self, service):
        session = AsyncMock()
        canonical = _mock_entity(
            id="canonical",
            name="Park Sunwoo",
            description="VP of Claims",
            entity_sources=[],
        )
        merged = _mock_entity(
            id="merged",
            name="Sunwoo Park",
            description="Claims Operations lead",
            entity_sources=[],
        )

        session.get = AsyncMock(side_effect=lambda cls, id, **kw: canonical if id == "canonical" else merged)
        mock_result = MagicMock()
        mock_result.all.return_value = []
        session.execute = AsyncMock(return_value=mock_result)
        session.flush = AsyncMock()

        await service.merge_entities(session, "org-1", "canonical", "merged")

        assert "VP of Claims" in canonical.description
        assert "Claims Operations lead" in canonical.description

    async def test_merge_merges_properties(self, service):
        session = AsyncMock()
        canonical = _mock_entity(
            id="canonical",
            name="Park Sunwoo",
            properties={"role": "VP"},
            entity_sources=[],
        )
        merged = _mock_entity(
            id="merged",
            name="Sunwoo Park",
            properties={"department": "Claims"},
            entity_sources=[],
        )

        session.get = AsyncMock(side_effect=lambda cls, id, **kw: canonical if id == "canonical" else merged)
        mock_result = MagicMock()
        mock_result.all.return_value = []
        session.execute = AsyncMock(return_value=mock_result)
        session.flush = AsyncMock()

        with patch("src.graph.resolution.flag_modified"):
            await service.merge_entities(session, "org-1", "canonical", "merged")

        assert canonical.properties["role"] == "VP"
        assert canonical.properties["department"] == "Claims"

    async def test_merge_transfers_entity_sources(self, service):
        session = AsyncMock()
        es_canonical = _mock_entity_source(id="es-1", entity_id="canonical", ingestion_source_id="is-1")
        es_merged_unique = _mock_entity_source(id="es-2", entity_id="merged", ingestion_source_id="is-2")
        es_merged_dupe = _mock_entity_source(id="es-3", entity_id="merged", ingestion_source_id="is-1")

        canonical = _mock_entity(id="canonical", name="Park Sunwoo", entity_sources=[es_canonical])
        merged = _mock_entity(id="merged", name="Sunwoo Park", entity_sources=[es_merged_unique, es_merged_dupe])

        session.get = AsyncMock(side_effect=lambda cls, id, **kw: canonical if id == "canonical" else merged)
        mock_result = MagicMock()
        mock_result.all.return_value = []
        session.execute = AsyncMock(return_value=mock_result)
        session.flush = AsyncMock()
        session.delete = AsyncMock()

        result = await service.merge_entities(session, "org-1", "canonical", "merged")

        # es_merged_unique should be transferred
        assert es_merged_unique.entity_id == "canonical"
        assert result.sources_transferred == 1
        # es_merged_dupe should be deleted (duplicate ingestion_source_id)
        session.delete.assert_called_once_with(es_merged_dupe)

    async def test_merge_regenerates_embedding(self, service):
        session = AsyncMock()
        canonical = _mock_entity(id="canonical", name="Park Sunwoo", entity_sources=[])
        merged = _mock_entity(id="merged", name="Sunwoo Park", entity_sources=[])

        session.get = AsyncMock(side_effect=lambda cls, id, **kw: canonical if id == "canonical" else merged)
        mock_result = MagicMock()
        mock_result.all.return_value = []
        session.execute = AsyncMock(return_value=mock_result)
        session.flush = AsyncMock()

        await service.merge_entities(session, "org-1", "canonical", "merged")

        service._embedding_service.generate_embedding.assert_called_once()
        assert canonical.embedding == [0.1] * 1536

    async def test_merge_updates_last_seen_at(self, service):
        session = AsyncMock()
        canonical = _mock_entity(
            id="canonical",
            name="Park Sunwoo",
            last_seen_at=datetime(2026, 1, 1, tzinfo=UTC),
            entity_sources=[],
        )
        merged = _mock_entity(
            id="merged",
            name="Sunwoo Park",
            last_seen_at=datetime(2026, 3, 15, tzinfo=UTC),
            entity_sources=[],
        )

        session.get = AsyncMock(side_effect=lambda cls, id, **kw: canonical if id == "canonical" else merged)
        mock_result = MagicMock()
        mock_result.all.return_value = []
        session.execute = AsyncMock(return_value=mock_result)
        session.flush = AsyncMock()

        await service.merge_entities(session, "org-1", "canonical", "merged")

        assert canonical.last_seen_at == datetime(2026, 3, 15, tzinfo=UTC)

    async def test_merge_raises_on_missing_entity(self, service):
        session = AsyncMock()
        session.get = AsyncMock(return_value=None)

        with pytest.raises(ValueError, match="Entity not found"):
            await service.merge_entities(session, "org-1", "nonexistent", "also-nonexistent")


# --- find_candidates tests ---


class TestFindCandidates:
    async def test_no_entities_returns_empty(self, service):
        session = AsyncMock()
        # Mock: no duplicate names found, no entities for vector
        mock_empty_iter = MagicMock()
        mock_empty_iter.__iter__ = MagicMock(return_value=iter([]))
        mock_empty_scalars = MagicMock()
        mock_empty_scalars.scalars.return_value.all.return_value = []

        session.execute = AsyncMock(
            side_effect=[
                mock_empty_iter,  # person name dupes
                mock_empty_scalars,  # person vector
                mock_empty_iter,  # project name dupes
                mock_empty_scalars,  # project vector
                mock_empty_iter,  # decision name dupes
                mock_empty_scalars,  # decision vector
                mock_empty_iter,  # event name dupes
                mock_empty_scalars,  # event vector
            ]
        )

        candidates = await service.find_candidates(session, "org-1")
        assert candidates == []

    async def test_exact_name_match_found(self, service):
        session = AsyncMock()
        entity_a = _mock_entity(id="a", name="Park Sunwoo", embedding=[1.0] * 1536)
        entity_b = _mock_entity(id="b", name="park sunwoo", embedding=[0.99] * 1536)

        # Mock name duplicate detection for person type
        mock_dupe_row = MagicMock()
        mock_dupe_row.lower_name = "park sunwoo"
        mock_dupe_result = MagicMock()
        mock_dupe_result.__iter__ = MagicMock(return_value=iter([mock_dupe_row]))

        # Mock entity fetch for the duplicate name
        mock_entities_result = MagicMock()
        mock_entities_result.scalars.return_value.all.return_value = [entity_a, entity_b]

        # Mock empty for vector similarity and other types
        mock_empty_iter = MagicMock()
        mock_empty_iter.__iter__ = MagicMock(return_value=iter([]))
        mock_empty_scalars = MagicMock()
        mock_empty_scalars.scalars.return_value.all.return_value = []

        call_count = 0

        async def mock_execute(stmt, *args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:  # person name dupes
                return mock_dupe_result
            if call_count == 2:  # fetch entities for "park sunwoo"
                return mock_entities_result
            if call_count == 3:  # person vector similarity
                return mock_empty_scalars
            # All other types return empty
            if call_count % 2 == 0:
                return mock_empty_iter
            return mock_empty_scalars

        session.execute = mock_execute

        candidates = await service.find_candidates(session, "org-1")
        assert len(candidates) == 1
        assert "exact_name_match" in candidates[0].match_reasons


# --- resolve_for_org tests ---


class TestResolveForOrg:
    async def test_high_confidence_auto_merges(self, service):
        session = AsyncMock()
        entity_a = _mock_entity(id="a", name="Park Sunwoo", entity_sources=[])
        entity_b = _mock_entity(id="b", name="Park Sunwoo", entity_sources=[])

        candidate = ResolutionCandidate(
            entity_a_id="a",
            entity_b_id="b",
            entity_a_name="Park Sunwoo",
            entity_b_name="Park Sunwoo",
            confidence_score=0.95,
            match_reasons=["exact_name_match", "vector_similarity"],
        )

        with patch.object(service, "find_candidates", return_value=[candidate]):
            with patch.object(service, "choose_canonical", return_value=(entity_a, entity_b)):
                with patch.object(
                    service,
                    "merge_entities",
                    return_value=MagicMock(
                        canonical_entity_id="a",
                        merged_entity_id="b",
                        relationships_transferred=2,
                        sources_transferred=1,
                    ),
                ):
                    session.get = AsyncMock(side_effect=lambda cls, id, **kw: entity_a if id == "a" else entity_b)

                    result = await service.resolve_for_org(session, "org-1")

                    assert result.auto_merged == 1
                    assert result.candidates_found == 1
                    service.merge_entities.assert_called_once()

    async def test_medium_confidence_flags_for_review(self, service):
        session = AsyncMock()

        candidate = ResolutionCandidate(
            entity_a_id="a",
            entity_b_id="b",
            entity_a_name="Park Sunwoo",
            entity_b_name="VP Park",
            confidence_score=0.82,
            match_reasons=["vector_similarity"],
        )

        with patch.object(service, "find_candidates", return_value=[candidate]):
            mock_existing = MagicMock()
            mock_existing.scalar_one_or_none.return_value = None
            session.execute = AsyncMock(return_value=mock_existing)
            session.add = MagicMock()

            result = await service.resolve_for_org(session, "org-1")

            assert result.flagged_for_review == 1
            assert result.auto_merged == 0
            session.add.assert_called_once()

    async def test_low_confidence_skipped(self, service):
        session = AsyncMock()

        candidate = ResolutionCandidate(
            entity_a_id="a",
            entity_b_id="b",
            entity_a_name="Park Sunwoo",
            entity_b_name="Kim Jiwon",
            confidence_score=0.55,
            match_reasons=[],
        )

        with patch.object(service, "find_candidates", return_value=[candidate]):
            result = await service.resolve_for_org(session, "org-1")

            assert result.skipped == 1
            assert result.auto_merged == 0
            assert result.flagged_for_review == 0

    async def test_already_merged_entity_skipped(self, service):
        session = AsyncMock()
        entity_a = _mock_entity(id="a", name="Park Sunwoo", merged_into_id="c")
        entity_b = _mock_entity(id="b", name="Park Sunwoo")

        candidate = ResolutionCandidate(
            entity_a_id="a",
            entity_b_id="b",
            entity_a_name="Park Sunwoo",
            entity_b_name="Park Sunwoo",
            confidence_score=0.95,
            match_reasons=["exact_name_match"],
        )

        with patch.object(service, "find_candidates", return_value=[candidate]):
            session.get = AsyncMock(side_effect=lambda cls, id, **kw: entity_a if id == "a" else entity_b)

            result = await service.resolve_for_org(session, "org-1")

            assert result.auto_merged == 0

    async def test_existing_pending_resolution_not_duplicated(self, service):
        session = AsyncMock()

        candidate = ResolutionCandidate(
            entity_a_id="a",
            entity_b_id="b",
            entity_a_name="Park Sunwoo",
            entity_b_name="VP Park",
            confidence_score=0.82,
            match_reasons=["vector_similarity"],
        )

        existing_pending = MagicMock(spec=PendingResolution)
        existing_pending.id = "pr-1"

        with patch.object(service, "find_candidates", return_value=[candidate]):
            mock_existing = MagicMock()
            mock_existing.scalar_one_or_none.return_value = existing_pending
            session.execute = AsyncMock(return_value=mock_existing)
            session.add = MagicMock()

            result = await service.resolve_for_org(session, "org-1")

            assert result.flagged_for_review == 1
            session.add.assert_not_called()

    async def test_empty_candidates_returns_zero_counts(self, service):
        session = AsyncMock()

        with patch.object(service, "find_candidates", return_value=[]):
            result = await service.resolve_for_org(session, "org-1")

            assert result.candidates_found == 0
            assert result.auto_merged == 0
            assert result.flagged_for_review == 0
            assert result.skipped == 0


# --- _compute_vector_similarity tests ---


class TestComputeVectorSimilarity:
    async def test_identical_embeddings(self):
        entity_a = _mock_entity(embedding=[1.0, 0.0, 0.0])
        entity_b = _mock_entity(embedding=[1.0, 0.0, 0.0])

        score = await EntityResolutionService._compute_vector_similarity(entity_a, entity_b)
        assert score == pytest.approx(1.0)

    async def test_orthogonal_embeddings(self):
        entity_a = _mock_entity(embedding=[1.0, 0.0, 0.0])
        entity_b = _mock_entity(embedding=[0.0, 1.0, 0.0])

        score = await EntityResolutionService._compute_vector_similarity(entity_a, entity_b)
        assert score == pytest.approx(0.0)

    async def test_missing_embedding_returns_zero(self):
        entity_a = _mock_entity(embedding=[1.0, 0.0])
        entity_b = _mock_entity(embedding=None)

        score = await EntityResolutionService._compute_vector_similarity(entity_a, entity_b)
        assert score == 0.0

    async def test_both_missing_embeddings_returns_zero(self):
        entity_a = _mock_entity(embedding=None)
        entity_b = _mock_entity(embedding=None)

        score = await EntityResolutionService._compute_vector_similarity(entity_a, entity_b)
        assert score == 0.0

    async def test_similar_embeddings_high_score(self):
        entity_a = _mock_entity(embedding=[0.9, 0.1, 0.0])
        entity_b = _mock_entity(embedding=[0.85, 0.15, 0.0])

        score = await EntityResolutionService._compute_vector_similarity(entity_a, entity_b)
        assert score > 0.99  # Very similar vectors
