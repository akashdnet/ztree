import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.constants import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.pagination import PaginatedResponse
from app.models.user import User
from app.schemas.note import (
    NoteCreate,
    NotePinRequest,
    NoteResolveRequest,
    NoteResponse,
    NoteUpdate,
)
from app.services.notes import (
    create_note,
    get_note_by_id,
    get_person_notes,
    pin_note,
    resolve_note,
    serialize_note,
    soft_delete_note,
    update_note,
)

router = APIRouter(tags=["notes"])


@router.post(
    "/notes",
    response_model=NoteResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_note_endpoint(
    data: NoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new note targeting person, institution, or group (§8.4, §8.5, T6.3)."""
    note = create_note(data, db)
    return serialize_note(note, db)


@router.get(
    "/notes/{note_id}",
    response_model=NoteResponse,
)
def get_note_endpoint(
    note_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve note by ID."""
    note = get_note_by_id(note_id, db)
    return serialize_note(note, db)


@router.patch(
    "/notes/{note_id}",
    response_model=NoteResponse,
)
def update_note_endpoint(
    note_id: uuid.UUID,
    data: NoteUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update note fields with rank_ts and mentions rebuild (§8.4, §8.5, T6.3)."""
    note = update_note(note_id, data, db)
    return serialize_note(note, db)


@router.delete(
    "/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_note_endpoint(
    note_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete note."""
    soft_delete_note(note_id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/notes/{note_id}/resolve",
    response_model=NoteResponse,
)
def resolve_note_endpoint(
    note_id: uuid.UUID,
    data: NoteResolveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Resolve or unresolve note, dropping or restoring rank_ts boost (§8.4, §8.5, T6.3)."""
    note = resolve_note(note_id, data.is_resolved, db)
    return serialize_note(note, db)


@router.post(
    "/notes/{note_id}/pin",
    response_model=NoteResponse,
)
def pin_note_endpoint(
    note_id: uuid.UUID,
    data: NotePinRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Pin or unpin note to top of target's profile (§8.4, T6.3)."""
    note = pin_note(note_id, data.is_pinned, db)
    return serialize_note(note, db)


@router.get(
    "/persons/{person_id}/notes",
    response_model=PaginatedResponse[NoteResponse],
)
def get_person_notes_endpoint(
    person_id: uuid.UUID,
    cursor: str | None = None,
    limit: int = Query(default=DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get profile notes for a person ordered by pinned, priority, and date (§8.5, T6.4)."""
    items, next_cursor = get_person_notes(person_id, db, cursor=cursor, limit=limit)
    return PaginatedResponse(items=items, next_cursor=next_cursor)
