"""FastAPI router for entity graph endpoints."""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import delete as sql_delete
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.dependencies import OrgContext, get_org_context, get_scoped_session
from src.graph.exceptions import EntityNotFoundError
from src.graph.models import Entity, EntitySource, Relationship
from src.graph.schemas import EntityDetailResponse, GraphEdge, GraphNode, GraphNodeSource, GraphOverviewResponse
from src.graph.service import GraphService
from src.ingestion.models import IngestionSource

logger = structlog.get_logger()

router = APIRouter(prefix="/entities", tags=["graph"])


def get_graph_service() -> GraphService:
    """Provide a GraphService instance."""
    return GraphService()


@router.get(
    "/graph/overview",
    response_model=GraphOverviewResponse,
)
async def get_graph_overview(
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
    limit: int = Query(default=200, le=500),
) -> GraphOverviewResponse:
    """Get the full entity graph for visualization (capped at limit nodes)."""
    org_id = org_context.org_id

    # Count totals
    entity_count_result = await session.execute(
        select(func.count(Entity.id)).where(Entity.org_id == org_id, Entity.merged_into_id.is_(None))
    )
    total_entities = entity_count_result.scalar() or 0

    rel_count_result = await session.execute(
        select(func.count(Relationship.id)).where(Relationship.org_id == org_id)
    )
    total_relationships = rel_count_result.scalar() or 0

    # Fetch entities (most recent first, capped)
    entity_stmt = (
        select(Entity)
        .where(Entity.org_id == org_id, Entity.merged_into_id.is_(None))
        .order_by(Entity.last_seen_at.desc().nulls_last())
        .limit(limit)
    )
    entity_result = await session.execute(entity_stmt)
    entities = entity_result.scalars().all()
    entity_ids = {e.id for e in entities}

    # Fetch source documents for these entities
    entity_sources_map: dict[str, list[GraphNodeSource]] = {}
    if entity_ids:
        src_stmt = (
            select(EntitySource.entity_id, IngestionSource.id, IngestionSource.metadata_)
            .join(IngestionSource, EntitySource.ingestion_source_id == IngestionSource.id)
            .where(EntitySource.entity_id.in_(entity_ids), EntitySource.org_id == org_id)
        )
        src_result = await session.execute(src_stmt)
        for entity_id, source_id, meta in src_result.all():
            if entity_id not in entity_sources_map:
                entity_sources_map[entity_id] = []
            entity_sources_map[entity_id].append(
                GraphNodeSource(source_id=source_id, filename=(meta or {}).get("filename"))
            )

    nodes = [
        GraphNode(
            id=e.id,
            name=e.name,
            entity_type=e.entity_type.value if hasattr(e.entity_type, "value") else str(e.entity_type),
            description=e.description,
            sources=entity_sources_map.get(e.id, []),
        )
        for e in entities
    ]

    # Fetch relationships between those entities
    if entity_ids:
        rel_stmt = (
            select(Relationship)
            .where(
                Relationship.org_id == org_id,
                Relationship.source_entity_id.in_(entity_ids),
                Relationship.target_entity_id.in_(entity_ids),
            )
        )
        rel_result = await session.execute(rel_stmt)
        relationships = rel_result.scalars().all()
    else:
        relationships = []

    edges = [
        GraphEdge(
            id=r.id,
            source=r.source_entity_id,
            target=r.target_entity_id,
            relationship_type=r.relationship_type,
        )
        for r in relationships
    ]

    return GraphOverviewResponse(
        nodes=nodes,
        edges=edges,
        total_entities=total_entities,
        total_relationships=total_relationships,
    )


@router.get(
    "/{entity_id}",
    response_model=EntityDetailResponse,
)
async def get_entity_details(
    entity_id: str,
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
    service: GraphService = Depends(get_graph_service),
) -> EntityDetailResponse:
    """Get entity details with connected entities and related narratives."""
    return await service.get_entity_details(
        session=session,
        org_id=org_context.org_id,
        entity_id=entity_id,
    )


@router.delete(
    "/{entity_id}",
    status_code=204,
)
async def delete_entity(
    entity_id: str,
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
) -> None:
    """Delete a single entity, its relationships, and entity_source links."""
    org_id = org_context.org_id

    stmt = select(Entity).where(Entity.id == entity_id, Entity.org_id == org_id)
    result = await session.execute(stmt)
    entity = result.scalar_one_or_none()
    if entity is None:
        raise HTTPException(status_code=404, detail="Entity not found")

    # Delete relationships where this entity is source or target
    await session.execute(
        sql_delete(Relationship).where(
            Relationship.org_id == org_id,
            (Relationship.source_entity_id == entity_id) | (Relationship.target_entity_id == entity_id),
        )
    )
    # Delete entity_source junction records
    await session.execute(
        sql_delete(EntitySource).where(EntitySource.entity_id == entity_id, EntitySource.org_id == org_id)
    )
    # Delete the entity
    await session.delete(entity)
    await session.commit()


@router.delete(
    "",
    status_code=204,
)
async def clear_all_entities(
    org_context: OrgContext = Depends(get_org_context),
    session: AsyncSession = Depends(get_scoped_session),
) -> None:
    """Delete ALL entities, relationships, and entity_source links for the org."""
    org_id = org_context.org_id

    await session.execute(sql_delete(EntitySource).where(EntitySource.org_id == org_id))
    await session.execute(sql_delete(Relationship).where(Relationship.org_id == org_id))
    await session.execute(sql_delete(Entity).where(Entity.org_id == org_id))
    await session.commit()


async def entity_not_found_error_handler(
    _request: Request, exc: EntityNotFoundError
) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={
            "type": "about:blank",
            "title": "Not Found",
            "status": 404,
            "detail": exc.detail,
        },
    )
