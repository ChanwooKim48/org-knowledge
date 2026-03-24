"""Tests for adaptive graph traversal using recursive CTE."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from src.graph.traversal import GraphTraversalService


@pytest.fixture
def traversal_service():
    return GraphTraversalService()


class TestTraverseNeighborsAdaptive:
    """Tests for the CTE-based adaptive traversal method."""

    @pytest.mark.asyncio
    async def test_empty_entity_ids_returns_empty(self, traversal_service):
        session = AsyncMock()
        result = await traversal_service.traverse_neighbors_adaptive(
            session=session,
            org_id="org_1",
            entity_ids=[],
        )
        assert result == []
        session.execute.assert_not_called()

    @pytest.mark.asyncio
    async def test_returns_entity_ids_from_cte(self, traversal_service):
        session = AsyncMock()
        # Mock CTE result
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [("e1",), ("e2",), ("e3",)]
        session.execute.return_value = mock_result

        result = await traversal_service.traverse_neighbors_adaptive(
            session=session,
            org_id="org_1",
            entity_ids=["e1"],
            max_hops=2,
            max_entities=25,
        )

        assert result == ["e1", "e2", "e3"]
        session.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_passes_correct_params(self, traversal_service):
        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [("e1",)]
        session.execute.return_value = mock_result

        await traversal_service.traverse_neighbors_adaptive(
            session=session,
            org_id="org_test",
            entity_ids=["seed1", "seed2"],
            max_hops=3,
            max_entities=50,
        )

        call_args = session.execute.call_args
        params = call_args[0][1]  # second positional arg is the params dict
        assert params["seed_ids"] == ["seed1", "seed2"]
        assert params["org_id"] == "org_test"
        assert params["max_depth"] == 3
        assert params["max_entities"] == 50

    @pytest.mark.asyncio
    async def test_default_params(self, traversal_service):
        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = []
        session.execute.return_value = mock_result

        await traversal_service.traverse_neighbors_adaptive(
            session=session,
            org_id="org_1",
            entity_ids=["e1"],
        )

        call_args = session.execute.call_args
        params = call_args[0][1]
        assert params["max_depth"] == 2  # default max_hops
        assert params["max_entities"] == 25  # default max_entities

    @pytest.mark.asyncio
    async def test_single_hop_depth(self, traversal_service):
        session = AsyncMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [("e1",), ("neighbor1",)]
        session.execute.return_value = mock_result

        result = await traversal_service.traverse_neighbors_adaptive(
            session=session,
            org_id="org_1",
            entity_ids=["e1"],
            max_hops=1,
            max_entities=10,
        )

        assert len(result) == 2
        assert "e1" in result
        assert "neighbor1" in result
