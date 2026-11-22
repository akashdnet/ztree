import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.graph.store import get_graph_store
from app.models.group import FamilyGroup, GroupLink, GroupMember
from app.models.institution import Institution, PersonInstitution
from app.models.note import Note
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.suggestion import SuggestionDismissal
from app.models.user import User
from app.schemas.sync import SyncChangeItem
from app.services.backup import deserialize_val, serialize_row
from app.services.groups import build_group_search_text
from app.services.institutions import build_institution_search_text
from app.services.notes import compute_rank_ts, rebuild_note_mentions
from app.services.persons import build_search_text
from app.services.relationships import build_relationship_search_text
from app.utils.bn_text import search_key
from app.utils.mentions import to_plain

ENTITY_ORDER = [
    "persons",
    "institutions",
    "family_groups",
    "relationships",
    "person_institutions",
    "group_members",
    "group_links",
    "notes",
    "suggestion_dismissals",
]

ENTITY_MODELS = {
    "persons": Person,
    "institutions": Institution,
    "family_groups": FamilyGroup,
    "relationships": Relationship,
    "person_institutions": PersonInstitution,
    "group_members": GroupMember,
    "group_links": GroupLink,
    "notes": Note,
    "suggestion_dismissals": SuggestionDismissal,
}


def pull_sync_changes(
    since: int,
    limit: int,
    db: Session,
) -> dict[str, Any]:
    """Fetch delta changes across all synced tables since given sync_seq (§14.1).

    Includes soft-deleted rows (tombstones).
    Returns items ordered by sync_seq ASC.
    """
    limit = max(1, min(limit, 1000))

    all_rows: list[dict[str, Any]] = []

    for entity_name, model_cls in ENTITY_MODELS.items():
        # Query rows where sync_seq > since
        query = (
            db.query(model_cls)
            .filter(model_cls.sync_seq > since)
            .order_by(model_cls.sync_seq.asc())
            .limit(limit + 1)
        )
        for row in query.all():
            all_rows.append({
                "entity": entity_name,
                "id": row.id,
                "sync_seq": row.sync_seq,
                "data": serialize_row(row),
            })

    # Sort merged changes by sync_seq ascending
    all_rows.sort(key=lambda x: x["sync_seq"])

    has_more = len(all_rows) > limit
    selected_rows = all_rows[:limit]
    next_since = selected_rows[-1]["sync_seq"] if selected_rows else since

    return {
        "changes": selected_rows,
        "next_since": next_since,
        "has_more": has_more,
    }


def _check_foreign_keys(
    model_cls: type,
    data: dict[str, Any],
    db: Session,
) -> tuple[bool, str | None]:
    """Verify that foreign key parent rows exist before creating dependent rows."""
    if model_cls is Relationship:
        pa_id = data.get("person_a_id")
        pb_id = data.get("person_b_id")
        if not pa_id or not pb_id:
            return False, "missing_person_ids"
        p1 = db.query(Person.id).filter(Person.id == pa_id).first()
        p2 = db.query(Person.id).filter(Person.id == pb_id).first()
        if not p1 or not p2:
            return False, "missing_parent"

    elif model_cls is PersonInstitution:
        p_id = data.get("person_id")
        i_id = data.get("institution_id")
        if not p_id or not i_id:
            return False, "missing_ids"
        p = db.query(Person.id).filter(Person.id == p_id).first()
        i = db.query(Institution.id).filter(Institution.id == i_id).first()
        if not p or not i:
            return False, "missing_parent"

    elif model_cls is GroupMember:
        g_id = data.get("group_id")
        p_id = data.get("person_id")
        if not g_id or not p_id:
            return False, "missing_ids"
        g = db.query(FamilyGroup.id).filter(FamilyGroup.id == g_id).first()
        p = db.query(Person.id).filter(Person.id == p_id).first()
        if not g or not p:
            return False, "missing_parent"

    elif model_cls is GroupLink:
        s_id = data.get("source_group_id")
        t_id = data.get("target_group_id")
        if not s_id or not t_id:
            return False, "missing_ids"
        s = db.query(FamilyGroup.id).filter(FamilyGroup.id == s_id).first()
        t = db.query(FamilyGroup.id).filter(FamilyGroup.id == t_id).first()
        if not s or not t:
            return False, "missing_parent"

    elif model_cls is Note:
        person_id = data.get("person_id")
        institution_id = data.get("institution_id")
        group_id = data.get("group_id")

        if person_id:
            p = db.query(Person.id).filter(Person.id == person_id).first()
            if not p:
                return False, "missing_parent"
        elif institution_id:
            i = db.query(Institution.id).filter(Institution.id == institution_id).first()
            if not i:
                return False, "missing_parent"
        elif group_id:
            g = db.query(FamilyGroup.id).filter(FamilyGroup.id == group_id).first()
            if not g:
                return False, "missing_parent"
        else:
            return False, "missing_parent"

    return True, None


def _recompute_derived_fields(model_cls: type, instance: Any, db: Session) -> None:
    """Recompute server-side derived fields (§14.1)."""
    if model_cls is Person:
        instance.search_text = build_search_text(
            full_name=instance.full_name,
            surname=instance.surname,
            nickname=instance.nickname,
            occupation=instance.occupation,
            address_detail=instance.address_detail,
            para_village=instance.para_village,
            division_name=instance.division_name,
            district_name=instance.district_name,
            upazila_name=instance.upazila_name,
        )
    elif model_cls is Institution:
        instance.search_text = build_institution_search_text(
            name=instance.name,
            name_en=instance.name_en,
            type_=instance.type,
            address_detail=instance.address_detail,
            para_village=instance.para_village,
            note=instance.note,
            division_name=instance.division_name,
            district_name=instance.district_name,
            upazila_name=instance.upazila_name,
        )
    elif model_cls is FamilyGroup:
        instance.search_text = build_group_search_text(
            name=instance.name,
            para_village=instance.para_village,
            note=instance.note,
        )
    elif model_cls is Relationship:
        instance.search_text = build_relationship_search_text(
            custom_label=instance.custom_label,
            note=instance.note,
        )
    elif model_cls is Note:
        instance.rank_ts = compute_rank_ts(
            instance.created_at, instance.priority, instance.is_resolved
        )
        instance.search_text = search_key(to_plain(instance.body))
        if instance.id:
            rebuild_note_mentions(note_id=instance.id, body=instance.body, db=db)


def push_sync_changes(
    device_id: str,
    changes: list[SyncChangeItem],
    current_user: User,
    db: Session,
) -> dict[str, Any]:
    """Process incoming client changes using Last-Write-Wins and entity dependency order (§14.1)."""
    # Sort changes by dependency order
    entity_rank = {name: idx for idx, name in enumerate(ENTITY_ORDER)}
    sorted_changes = sorted(changes, key=lambda c: entity_rank.get(c.entity, 999))

    results: list[dict[str, Any]] = []
    graph_touched = False

    try:
        for change in sorted_changes:
            entity = change.entity
            row_id = change.id
            op = change.op
            incoming_updated_at = change.updated_at
            if incoming_updated_at.tzinfo is None:
                incoming_updated_at = incoming_updated_at.replace(tzinfo=UTC)
            data = change.data

            if entity not in ENTITY_MODELS:
                results.append({
                    "id": row_id,
                    "entity": entity,
                    "status": "rejected",
                    "reason": "unknown_entity",
                })
                continue

            model_cls = ENTITY_MODELS[entity]
            existing = db.query(model_cls).filter(model_cls.id == row_id).first()

            if op == "delete":
                if existing:
                    # LWW check: apply only if incoming is strictly newer
                    if existing.updated_at and incoming_updated_at <= existing.updated_at:
                        results.append({
                            "id": row_id,
                            "entity": entity,
                            "status": "stale",
                            "reason": "server_is_newer_or_equal",
                        })
                    else:
                        existing.deleted_at = incoming_updated_at
                        existing.updated_at = incoming_updated_at
                        if entity in ("persons", "relationships"):
                            graph_touched = True
                        results.append({
                            "id": row_id,
                            "entity": entity,
                            "status": "applied",
                            "reason": None,
                        })
                else:
                    results.append({
                        "id": row_id,
                        "entity": entity,
                        "status": "stale",
                        "reason": "not_found",
                    })

            else:
                # Upsert
                if existing:
                    # Existing row update
                    if existing.updated_at and incoming_updated_at <= existing.updated_at:
                        results.append({
                            "id": row_id,
                            "entity": entity,
                            "status": "stale",
                            "reason": "server_is_newer_or_equal",
                        })
                    else:
                        # Restore if was deleted and incoming is not deleted
                        if not data.get("deleted_at") and existing.deleted_at is not None:
                            existing.deleted_at = None

                        for c in model_cls.__table__.columns:
                            if c.name in data and c.name not in ("id", "sync_seq"):
                                setattr(existing, c.name, deserialize_val(c, data[c.name]))

                        existing.updated_at = incoming_updated_at
                        _recompute_derived_fields(model_cls, existing, db)

                        if entity in ("persons", "relationships"):
                            graph_touched = True

                        results.append({
                            "id": row_id,
                            "entity": entity,
                            "status": "applied",
                            "reason": None,
                        })

                else:
                    # Create new row: check foreign key parents first
                    parent_ok, parent_err = _check_foreign_keys(model_cls, data, db)
                    if not parent_ok:
                        results.append({
                            "id": row_id,
                            "entity": entity,
                            "status": "rejected",
                            "reason": parent_err,
                        })
                        continue

                    parsed = {
                        c.name: deserialize_val(c, data[c.name])
                        for c in model_cls.__table__.columns
                        if c.name in data and c.name != "sync_seq"
                    }
                    parsed["id"] = row_id
                    parsed["updated_at"] = incoming_updated_at
                    if "created_at" not in parsed:
                        parsed["created_at"] = incoming_updated_at

                    # Canonical relationship ordering person_a_id < person_b_id
                    if model_cls is Relationship:
                        pa = parsed.get("person_a_id")
                        pb = parsed.get("person_b_id")
                        if pa and pb and pa > pb:
                            parsed["person_a_id"], parsed["person_b_id"] = pb, pa

                    if model_cls is Note:
                        created_at = parsed.get("created_at") or incoming_updated_at
                        priority = parsed.get("priority", "normal")
                        is_resolved = parsed.get("is_resolved", False)
                        parsed["rank_ts"] = compute_rank_ts(created_at, priority, is_resolved)
                        if "search_text" not in parsed or not parsed["search_text"]:
                            parsed["search_text"] = search_key(to_plain(parsed.get("body", "")))
                    elif model_cls is Person:
                        if "search_text" not in parsed:
                            parsed["search_text"] = ""
                    elif model_cls in (Relationship, FamilyGroup, Institution):
                        if "search_text" not in parsed:
                            parsed["search_text"] = ""

                    instance = model_cls(**parsed)
                    db.add(instance)
                    db.flush()

                    _recompute_derived_fields(model_cls, instance, db)

                    if entity in ("persons", "relationships"):
                        graph_touched = True

                    results.append({
                        "id": row_id,
                        "entity": entity,
                        "status": "applied",
                        "reason": None,
                    })

        db.commit()

        if graph_touched:
            store = get_graph_store()
            store._version = -1
            store._last_check = 0.0

    except Exception:
        db.rollback()
        raise

    return {"results": results}
