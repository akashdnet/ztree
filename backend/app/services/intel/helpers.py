"""Shared helper utilities for intel services."""

from app.graph.store import GraphStore
from app.models.person import Person
from app.schemas.intel import AlertPersonInfo


def build_person_info(
    person_id: str,
    store: GraphStore,
    db_persons: dict[str, Person] | None = None,
) -> AlertPersonInfo:
    """Build standardized person summary for alert representations."""
    st_node = store._nodes.get(person_id)
    if st_node:
        return AlertPersonInfo(
            id=person_id,
            full_name=st_node.full_name,
            occupation=st_node.occupation,
            photo_thumb_url=None,
            is_ego=st_node.is_ego,
        )

    db_p = db_persons.get(person_id) if db_persons else None
    if db_p:
        return AlertPersonInfo(
            id=str(db_p.id),
            full_name=db_p.full_name,
            occupation=db_p.occupation,
            photo_thumb_url=None,
            is_ego=db_p.is_self,
        )

    return AlertPersonInfo(
        id=person_id,
        full_name="Unknown Person",
        occupation=None,
        photo_thumb_url=None,
        is_ego=False,
    )
