import logging
import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.utils.uuid7 import uuid7

logger = logging.getLogger("personal_graph.activity")

_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)

# Paths that represent read-only queries implemented as POST and should not clutter audit log
_SKIP_AUDIT_PREFIXES = (
    "/api/v1/auth/refresh",
    "/auth/refresh",
    "/api/v1/persons/duplicate-check",
    "/persons/duplicate-check",
    "/api/v1/decision/",
    "/decision/",
)


def classify_http_mutation(method: str, path: str) -> tuple[str, str, str | None, str] | None:
    """Derive (action, entity_type, entity_id, human_summary) from HTTP method and path.

    Returns None for non-audit paths. Never inspects raw request bodies so secrets/PII are not logged.
    """
    if method not in ("POST", "PUT", "PATCH", "DELETE"):
        return None

    clean_path = path
    if clean_path.startswith("/api/v1"):
        clean_path_no_prefix = clean_path[len("/api/v1") :]
    else:
        clean_path_no_prefix = clean_path

    for skip in _SKIP_AUDIT_PREFIXES:
        if path.startswith(skip):
            return None

    uuid_match = _UUID_RE.search(clean_path_no_prefix)
    entity_id = uuid_match.group(0) if uuid_match else None
    parts = [p for p in clean_path_no_prefix.split("/") if p]
    if not parts:
        return None

    root = parts[0]

    # Auth events
    if root == "auth":
        sub = parts[1] if len(parts) > 1 else ""
        if sub == "login":
            return ("login", "auth", None, "Owner signed in")
        if sub == "logout":
            return ("logout", "auth", None, "Owner signed out")
        if sub == "change-password":
            return ("change_password", "auth", None, "Owner password changed")
        if sub == "2fa":
            sub2 = parts[2] if len(parts) > 2 else "update"
            return (f"2fa_{sub2}", "auth", None, f"Two-factor auth action: {sub2}")
        return (sub or "auth_action", "auth", None, f"Auth action: {sub}")

    # Backup & Restore
    if root == "backup":
        sub = parts[1] if len(parts) > 1 else "backup"
        if sub == "export":
            return ("backup_export", "backup", None, "Exported encrypted backup (.pgb)")
        if sub == "restore":
            return ("backup_restore", "backup", None, "Restored database from encrypted backup")
        return (sub, "backup", None, f"Backup operation: {sub}")

    # Sync
    if root == "sync":
        return ("sync_push", "sync", None, "Synchronized offline client changes")

    # Persons
    if root == "persons":
        if "merge" in parts:
            return ("merge", "person", entity_id, "Merged duplicate person profiles")
        if "restore" in parts:
            return ("restore", "person", entity_id, "Restored soft-deleted person")
        if "set-self" in parts:
            return ("set_self", "person", entity_id, "Updated owner self (Ego) node")
        if "photo" in parts:
            act = "delete" if method == "DELETE" else "upload_photo"
            return (act, "person", entity_id, f"Updated profile photo ({act})")
        if "import" in parts:
            return ("bulk_import", "person", None, "Executed CSV bulk import of persons")
        if method == "POST":
            return ("create", "person", entity_id, "Created new person record")
        if method in ("PUT", "PATCH"):
            return ("update", "person", entity_id, "Updated person details")
        if method == "DELETE":
            return ("delete", "person", entity_id, "Deleted person record")

    # Family Groups & Members
    if root == "groups":
        if "members" in parts:
            if "move" in parts:
                return ("move_member", "group_member", entity_id, "Moved member between groups")
            if method == "POST":
                return ("add_member", "group_member", entity_id, "Added member to group")
            if method == "DELETE":
                return ("remove_member", "group_member", entity_id, "Removed member from group")
        if method == "POST":
            return ("create", "family_group", entity_id, "Created group")
        if method in ("PUT", "PATCH"):
            return ("update", "family_group", entity_id, "Updated group details")
        if method == "DELETE":
            return ("delete", "family_group", entity_id, "Deleted group")

    # Group Links
    if root == "group-links":
        act = "create" if method == "POST" else "delete"
        return (act, "group_link", entity_id, f"{act.capitalize()}d kinship group link")

    # Relationships
    if root == "relationships":
        if method == "POST":
            return ("create", "relationship", entity_id, "Created relationship edge")
        if method in ("PUT", "PATCH"):
            return ("update", "relationship", entity_id, "Updated relationship edge")
        if method == "DELETE":
            return ("delete", "relationship", entity_id, "Deleted relationship edge")

    # Institutions
    if root == "institutions":
        if "members" in parts:
            act = "add_member" if method == "POST" else "remove_member"
            return (act, "institution", entity_id, f"Institution membership change ({act})")
        if method == "POST":
            return ("create", "institution", entity_id, "Created institution")
        if method in ("PUT", "PATCH"):
            return ("update", "institution", entity_id, "Updated institution")
        if method == "DELETE":
            return ("delete", "institution", entity_id, "Deleted institution")

    # Notes
    if root == "notes":
        if "resolve" in parts:
            return ("resolve", "note", entity_id, "Resolved/reopened note")
        if "pin" in parts:
            return ("pin", "note", entity_id, "Toggled note pin status")
        if method == "POST":
            return ("create", "note", entity_id, "Created note")
        if method in ("PUT", "PATCH"):
            return ("update", "note", entity_id, "Updated note")
        if method == "DELETE":
            return ("delete", "note", entity_id, "Deleted note")

    # Suggestions
    if root == "suggestions":
        return ("dismiss", "suggestion", entity_id, "Dismissed relationship suggestion")

    return (
        method.lower(),
        root,
        entity_id,
        f"{method} {clean_path_no_prefix}",
    )


def record_activity(
    db: Session,
    action: str,
    entity_type: str,
    summary: str,
    entity_id: str | None = None,
    request_id: str | None = None,
    meta: dict[str, Any] | None = None,
) -> ActivityLog:
    """Persist an activity log entry and emit a matching structured log line."""
    entry = ActivityLog(
        id=uuid7(),
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
        request_id=request_id,
        meta=meta,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    logger.info(
        "activity action=%s entity_type=%s entity_id=%s request_id=%s summary=%s",
        action,
        entity_type,
        entity_id or "-",
        request_id or "-",
        summary,
    )
    return entry


def list_activity_logs(
    db: Session,
    entity_type: str | None = None,
    action: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """Query activity logs ordered newest first with optional filters."""
    limit = max(1, min(limit, 200))
    offset = max(0, offset)

    query = db.query(ActivityLog)
    if entity_type:
        query = query.filter(ActivityLog.entity_type == entity_type)
    if action:
        query = query.filter(ActivityLog.action == action)

    total = query.count()
    items = (
        query.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }
