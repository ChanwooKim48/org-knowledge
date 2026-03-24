"""Tests for PendingResolution and Entity.merged_into_id model additions."""

from __future__ import annotations

from datetime import UTC, datetime

from src.graph.models import Entity, EntityType, PendingResolution


class TestEntityMergedIntoId:
    def test_entity_has_merged_into_id_attribute(self):
        entity = Entity(
            org_id="org-1",
            entity_type=EntityType.person,
            name="Park Sunwoo",
        )
        assert entity.merged_into_id is None

    def test_entity_merged_into_id_can_be_set(self):
        entity = Entity(
            org_id="org-1",
            entity_type=EntityType.person,
            name="Park Sunwoo",
            merged_into_id="canonical-id",
        )
        assert entity.merged_into_id == "canonical-id"

    def test_entity_table_name(self):
        assert Entity.__tablename__ == "entities"


class TestPendingResolutionModel:
    def test_pending_resolution_creation(self):
        pr = PendingResolution(
            org_id="org-1",
            entity_a_id="ent-a",
            entity_b_id="ent-b",
            confidence_score=0.85,
        )
        assert pr.org_id == "org-1"
        assert pr.entity_a_id == "ent-a"
        assert pr.entity_b_id == "ent-b"
        assert pr.confidence_score == 0.85
        assert pr.resolved_at is None

    def test_pending_resolution_has_cuid2_id(self):
        pr = PendingResolution(
            org_id="org-1",
            entity_a_id="ent-a",
            entity_b_id="ent-b",
            confidence_score=0.85,
        )
        assert pr.id is not None
        assert len(pr.id) > 0

    def test_pending_resolution_table_name(self):
        assert PendingResolution.__tablename__ == "pending_resolutions"

    def test_pending_resolution_unique_ids(self):
        pr1 = PendingResolution(
            org_id="org-1",
            entity_a_id="ent-a",
            entity_b_id="ent-b",
            confidence_score=0.85,
        )
        pr2 = PendingResolution(
            org_id="org-1",
            entity_a_id="ent-a",
            entity_b_id="ent-b",
            confidence_score=0.90,
        )
        assert pr1.id != pr2.id

    def test_pending_resolution_resolved_at_can_be_set(self):
        now = datetime.now(UTC)
        pr = PendingResolution(
            org_id="org-1",
            entity_a_id="ent-a",
            entity_b_id="ent-b",
            confidence_score=0.85,
            resolved_at=now,
        )
        assert pr.resolved_at == now
