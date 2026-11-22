"""Graph Engine API endpoints (§10.3).

Provides endpoints for:
1. Ego-network radial view (`/graph/ego/{person_id}`)
2. Incremental neighbor expansion (`/graph/expand/{person_id}`)
3. Shortest and strongest path finding (`/graph/path`)
4. Family sub-group tree hierarchy (`/graph/family/{group_id}`)
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Path as FastAPIPath
from sqlalchemy.orm import Session

from app.core.constants import (
    GRAPH_MAX_BFS_DEPTH,
    GRAPH_MAX_NODES_PER_RESPONSE,
    GRAPH_MAX_PATH_HOPS,
)
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import NotFoundError
from app.graph.algorithms import (
    bfs_ego,
    dijkstra_shortest,
    expand_neighbors,
    strongest_path,
)
from app.graph.store import GraphStore, get_graph
from app.models.group import FamilyGroup, GroupMember
from app.models.person import Person
from app.models.user import User
from app.schemas.graph import (
    EgoGraphResponse,
    ExpandResponse,
    FamilyGraphResponse,
    FamilyGroupNode,
    FamilyMember,
    GraphEdge,
    GraphNode,
    PathResponse,
)
from app.services.media import get_storage_backend

router = APIRouter(prefix="/graph", tags=["Graph Engine"])


def _build_graph_node(
    node_id: str,
    store: GraphStore,
    db: Session,
    storage: Any,
) -> GraphNode:
    stored = store.get_node(node_id)
    if stored:
        thumb_url = storage.get_url(stored.photo_thumb_key) if stored.photo_thumb_key else None
        return GraphNode(
            id=stored.id,
            label=stored.full_name,
            category=stored.occupation,
            is_ego=stored.is_ego,
            photo_thumb_key=stored.photo_thumb_key,
            photo_thumb_url=thumb_url,
            occupation=stored.occupation,
        )

    # Fallback to DB if not found in memory
    try:
        p_uuid = uuid.UUID(node_id)
        p = db.query(Person).filter(Person.id == p_uuid).first()
        if p:
            thumb_url = storage.get_url(p.photo_thumb_key) if p.photo_thumb_key else None
            return GraphNode(
                id=str(p.id),
                label=p.full_name,
                category=p.occupation,
                is_ego=p.is_self,
                photo_thumb_key=p.photo_thumb_key,
                photo_thumb_url=thumb_url,
                occupation=p.occupation,
            )
    except (ValueError, TypeError):
        pass

    return GraphNode(id=node_id, label="Unknown")


@router.get(
    "/ego/{person_id}",
    response_model=EgoGraphResponse,
    summary="Get ego neighborhood graph",
)
def get_ego_graph(
    person_id: uuid.UUID = FastAPIPath(..., description="Ego center person ID"),
    depth: int = Query(1, ge=1, le=GRAPH_MAX_BFS_DEPTH, description="Hop depth"),
    categories: str | None = Query(
        None,
        description="Comma-separated list of categories: family,social,power,business,conflict",
    ),
    min_strength: int = Query(1, ge=1, le=5, description="Minimum relationship strength"),
    include_ended: bool = Query(False, description="Whether to include ended relationships"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EgoGraphResponse:
    """Retrieve ego neighborhood graph around a person with category & strength filtering (§10.3)."""
    store = get_graph(db)
    center_str = str(person_id)

    # Verify center person exists
    if not store.get_node(center_str):
        p = db.query(Person).filter(Person.id == person_id, Person.deleted_at.is_(None)).first()
        if not p:
            raise NotFoundError(f"Person {person_id} not found", code="person_not_found")

    cat_set = {c.strip() for c in categories.split(",") if c.strip()} if categories else None

    ego_res = bfs_ego(
        adj=store.adj,
        center_id=center_str,
        depth=depth,
        categories=cat_set,
        min_strength=min_strength,
        include_ended=include_ended,
        max_nodes=GRAPH_MAX_NODES_PER_RESPONSE,
    )

    storage = get_storage_backend()
    nodes = [_build_graph_node(nid, store, db, storage) for nid in ego_res.node_ids]
    edges = [GraphEdge(**e) for e in ego_res.edges]

    return EgoGraphResponse(
        nodes=nodes,
        edges=edges,
        truncated=ego_res.truncated,
        center_id=center_str,
    )


@router.get(
    "/expand/{person_id}",
    response_model=ExpandResponse,
    summary="Expand 1st-layer neighbors",
)
def expand_person_neighbors(
    person_id: uuid.UUID = FastAPIPath(..., description="Person ID to expand"),
    exclude: str | None = Query(None, description="Comma-separated IDs already on canvas"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpandResponse:
    """Return 1st-layer neighbors not currently present on canvas (§10.3)."""
    store = get_graph(db)
    exclude_set = {x.strip() for x in exclude.split(",") if x.strip()} if exclude else set()

    new_nodes_set, new_edges_list = expand_neighbors(
        adj=store.adj,
        person_id=str(person_id),
        exclude_ids=exclude_set,
    )

    storage = get_storage_backend()
    nodes = [_build_graph_node(nid, store, db, storage) for nid in new_nodes_set]
    edges = [GraphEdge(**e) for e in new_edges_list]

    return ExpandResponse(nodes=nodes, edges=edges)


@router.get(
    "/path",
    response_model=PathResponse,
    summary="Find path between two persons",
)
def find_graph_path(
    from_id: uuid.UUID = Query(..., description="Source person ID"),
    to_id: uuid.UUID = Query(..., description="Target person ID"),
    mode: str = Query(
        "shortest",
        pattern="^(shortest|strongest)$",
        description="Path calculation mode: shortest or strongest",
    ),
    include_conflict: bool = Query(
        False, description="Whether to permit traverse through conflict edges"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PathResponse:
    """Find the shortest or strongest connection path between two persons (§10.3)."""
    store = get_graph(db)
    src_str, tgt_str = str(from_id), str(to_id)

    if mode == "strongest":
        res = strongest_path(
            adj=store.adj,
            source_id=src_str,
            target_id=tgt_str,
            include_conflict=include_conflict,
            max_hops=GRAPH_MAX_PATH_HOPS,
        )
    else:
        res = dijkstra_shortest(
            adj=store.adj,
            source_id=src_str,
            target_id=tgt_str,
            include_conflict=include_conflict,
            max_hops=GRAPH_MAX_PATH_HOPS,
        )

    storage = get_storage_backend()
    path_nodes = [_build_graph_node(nid, store, db, storage) for nid in res.node_ids]
    path_edges = [GraphEdge(**e) for e in res.edges]

    return PathResponse(
        path_nodes=path_nodes,
        path_edges=path_edges,
        total_weight=res.total_cost,
        found=res.found,
        mode=mode,
    )


@router.get(
    "/family/{group_id}",
    response_model=FamilyGraphResponse,
    summary="Get nested family sub-group tree",
)
def get_family_graph(
    group_id: uuid.UUID = FastAPIPath(..., description="Family group ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FamilyGraphResponse:
    """Retrieve full nested structure of family sub-groups and their direct members (§10.3)."""
    root_group = (
        db.query(FamilyGroup)
        .filter(FamilyGroup.id == group_id, FamilyGroup.deleted_at.is_(None))
        .first()
    )
    if not root_group:
        raise NotFoundError(f"Family group {group_id} not found", code="group_not_found")

    storage = get_storage_backend()

    def build_node(grp: FamilyGroup) -> FamilyGroupNode:
        # Load members
        members_query = (
            db.query(GroupMember, Person)
            .join(Person, GroupMember.person_id == Person.id)
            .filter(
                GroupMember.group_id == grp.id,
                GroupMember.deleted_at.is_(None),
                Person.deleted_at.is_(None),
            )
            .all()
        )
        members_list: list[FamilyMember] = []
        for gm, p in members_query:
            thumb_url = storage.get_url(p.photo_thumb_key) if p.photo_thumb_key else None
            members_list.append(
                FamilyMember(
                    id=str(p.id),
                    full_name=p.full_name,
                    role_label=gm.role_label,
                    photo_thumb_key=p.photo_thumb_key,
                    photo_thumb_url=thumb_url,
                )
            )

        # Load child groups
        child_groups = (
            db.query(FamilyGroup)
            .filter(
                FamilyGroup.parent_group_id == grp.id,
                FamilyGroup.deleted_at.is_(None),
            )
            .order_by(FamilyGroup.created_at.asc())
            .all()
        )
        children = [build_node(cg) for cg in child_groups]

        return FamilyGroupNode(
            id=str(grp.id),
            name=grp.name,
            kind=grp.kind,
            members=members_list,
            children=children,
        )

    root_node = build_node(root_group)
    return FamilyGraphResponse(root=root_node)
