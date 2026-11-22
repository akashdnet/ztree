"""Graph Engine schemas (§10.3)."""

from typing import Any
import uuid
from pydantic import BaseModel, Field


class GraphNode(BaseModel):
    id: str
    label: str
    category: str | None = None
    is_ego: bool = False
    photo_thumb_key: str | None = None
    photo_thumb_url: str | None = None
    occupation: str | None = None


class GraphEdge(BaseModel):
    source: str
    target: str
    weight: float
    category: str
    status: str
    strength: int
    type_code: str
    label: str | None = None
    rel_id: str | None = None


class EgoGraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    truncated: bool = False
    center_id: str


class ExpandResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class PathResponse(BaseModel):
    path_nodes: list[GraphNode]
    path_edges: list[GraphEdge]
    total_weight: float
    found: bool
    mode: str = "shortest"


class FamilyMember(BaseModel):
    id: str
    full_name: str
    role_label: str | None = None
    photo_thumb_key: str | None = None
    photo_thumb_url: str | None = None


class FamilyGroupNode(BaseModel):
    id: str
    name: str
    kind: str
    members: list[FamilyMember] = Field(default_factory=list)
    children: list["FamilyGroupNode"] = Field(default_factory=list)


class FamilyGraphResponse(BaseModel):
    root: FamilyGroupNode
