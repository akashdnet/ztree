import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.core.constants import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import AppException, BadRequestError, NotFoundError, ValidationError
from app.core.pagination import PaginatedResponse, decode_cursor, encode_cursor
from app.graph.store import GraphStore, get_graph
from app.models.person import Person
from app.models.relation_type import RelationType
from app.models.user import User
from app.schemas.intel import MergeRequest, MergeResponse
from app.schemas.person import (
    BulkImportCommitRequest,
    BulkImportCommitResponse,
    BulkImportPreviewResponse,
    DuplicateCandidate,
    DuplicateCheckRequest,
    PersonCreate,
    PersonResponse,
    PersonUpdate,
    QuickAddRequest,
    SetSelfResponse,
)
from app.schemas.relationship import RelationshipCreate
from app.services.bulk_import import commit_bulk_import, preview_bulk_import
from app.services.duplicates import check_duplicates
from app.services.media import (
    StorageBackend,
    delete_person_photo,
    get_person_photo_urls,
    get_storage_backend,
    upload_person_photo,
)
from app.services.persons import (
    create_person,
    get_person_by_id,
    restore_person,
    set_self_person,
    soft_delete_person,
    update_person,
)
from app.services.intel.duplicates import merge_persons
from app.services.relationships import create_relationship
from app.utils.bn_text import search_key
from app.utils.phone import normalize_phone

router = APIRouter(prefix="/persons", tags=["persons"])


def serialize_person(person: Person, storage: StorageBackend | None = None) -> PersonResponse:
    storage = storage or get_storage_backend()
    p_url, p_thumb = get_person_photo_urls(person, storage)
    resp = PersonResponse.model_validate(person)
    resp.photo_url = p_url
    resp.photo_thumb_url = p_thumb
    return resp


@router.get("", response_model=PaginatedResponse[PersonResponse])
def list_persons(
    q: str | None = None,
    division_id: int | None = None,
    district_id: int | None = None,
    upazila_id: int | None = None,
    para_village: str | None = None,
    has_phone: bool | None = None,
    is_self: bool | None = None,
    cursor: str | None = None,
    limit: int = Query(default=DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List persons with cursor-based pagination and filters (§8.1, T3.4)."""
    query = db.query(Person).filter(Person.deleted_at.is_(None))

    if is_self is not None:
        query = query.filter(Person.is_self.is_(is_self))

    if division_id is not None:
        query = query.filter(Person.division_id == division_id)
    if district_id is not None:
        query = query.filter(Person.district_id == district_id)
    if upazila_id is not None:
        query = query.filter(Person.upazila_id == upazila_id)
    if para_village:
        query = query.filter(Person.para_village.ilike(f"%{para_village.strip()}%"))
    if has_phone is True:
        query = query.filter(func.cardinality(Person.phones) > 0)
    elif has_phone is False:
        query = query.filter(func.cardinality(Person.phones) == 0)

    if q and q.strip():
        search_term = q.strip()
        sk = search_key(search_term)
        norm_phone = normalize_phone(search_term)
        if norm_phone:
            query = query.filter(
                or_(
                    Person.phones.contains([norm_phone]),
                    Person.search_text.ilike(f"%{sk}%"),
                )
            )
        else:
            query = query.filter(Person.search_text.ilike(f"%{sk}%"))

    if cursor:
        try:
            cursor_k, cursor_id = decode_cursor(cursor)
            cursor_dt = datetime.fromisoformat(cursor_k)
            cursor_uuid = uuid.UUID(cursor_id)
            query = query.filter(
                or_(
                    Person.created_at < cursor_dt,
                    and_(Person.created_at == cursor_dt, Person.id < cursor_uuid),
                )
            )
        except Exception as exc:
            raise BadRequestError(f"Invalid cursor: {exc}") from exc

    query = query.order_by(Person.created_at.desc(), Person.id.desc())
    items = query.limit(limit + 1).all()

    storage = get_storage_backend()
    has_more = len(items) > limit
    page_items = items[:limit]

    next_cursor = None
    if has_more and page_items:
        last = page_items[-1]
        next_cursor = encode_cursor(last.created_at.isoformat(), str(last.id))

    return PaginatedResponse(
        items=[serialize_person(p, storage) for p in page_items],
        next_cursor=next_cursor,
    )


@router.post("", response_model=PersonResponse, status_code=status.HTTP_201_CREATED)
def create_new_person(
    data: PersonCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new person (§8.1, T3.2)."""
    person = create_person(data, db)
    return serialize_person(person)


@router.post("/quick-add", response_model=PersonResponse, status_code=status.HTTP_201_CREATED)
def quick_add_person(
    data: QuickAddRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Quick-add a person (§8.1, T3.8, T4.5).

    Optionally links relationship in same transaction if rel_target_id and rel_type_code are provided.
    """
    if (data.rel_target_id and not data.rel_type_code) or (
        data.rel_type_code and not data.rel_target_id
    ):
        raise ValidationError(
            "Both rel_target_id and rel_type_code must be provided to create a relationship",
            code="incomplete_relationship_spec",
        )

    if data.institution_id or data.group_id:
        raise AppException(
            501,
            "feature_deferred",
            "Institution and group linking in quick-add will be available in subsequent updates",
        )

    if data.rel_target_id and data.rel_type_code:
        target_person = (
            db.query(Person)
            .filter(
                Person.id == data.rel_target_id,
                Person.deleted_at.is_(None),
            )
            .first()
        )
        if not target_person:
            raise NotFoundError(
                f"Target person {data.rel_target_id} not found", code="target_person_not_found"
            )

        rel_type = db.query(RelationType).filter(RelationType.code == data.rel_type_code).first()
        if not rel_type:
            raise ValidationError(
                f"Invalid relation type code: {data.rel_type_code}", code="invalid_relation_type"
            )

    person_data = PersonCreate(
        full_name=data.full_name,
        phones=[data.phone] if data.phone else [],
        occupation=data.occupation,
        upazila_id=data.upazila_id,
        para_village=data.para_village,
        is_self=False,
    )
    person = create_person(person_data, db, commit=False)

    if data.rel_target_id and data.rel_type_code:
        create_relationship(
            RelationshipCreate(
                person_x_id=person.id,
                person_y_id=data.rel_target_id,
                type_code_x_to_y=data.rel_type_code,
            ),
            db=db,
            commit=False,
        )

    db.commit()
    db.refresh(person)
    return serialize_person(person)


@router.post("/duplicate-check", response_model=list[DuplicateCandidate])
def duplicate_check_endpoint(
    data: DuplicateCheckRequest,
    exclude_person_id: uuid.UUID | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Advisory duplicate detection (§8.2, T3.5)."""
    return check_duplicates(data, db, exclude_person_id=exclude_person_id)


@router.post("/bulk-import/preview", response_model=BulkImportPreviewResponse)
async def bulk_import_preview_endpoint(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Preview bulk import CSV (§15, T3.7)."""
    raw_bytes = await file.read()
    try:
        content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise BadRequestError("CSV file must be UTF-8 encoded") from exc

    return preview_bulk_import(content, db)


@router.post("/bulk-import/commit", response_model=BulkImportCommitResponse)
def bulk_import_commit_endpoint(
    data: BulkImportCommitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Commit chosen bulk import rows atomically (§15, T3.7)."""
    return commit_bulk_import(data.items, db)


@router.get("/{person_id}", response_model=PersonResponse)
def get_person_endpoint(
    person_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get person details by ID (§8.1, T3.2)."""
    person = get_person_by_id(person_id, db)
    return serialize_person(person)


@router.patch("/{person_id}", response_model=PersonResponse)
def update_person_endpoint(
    person_id: uuid.UUID,
    data: PersonUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update person details (§8.1, T3.2)."""
    person = update_person(person_id, data, db)
    return serialize_person(person)


@router.delete("/{person_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_person_endpoint(
    person_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete person with Ego protection (§8.1, T3.2, T3.3)."""
    soft_delete_person(person_id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{person_id}/restore", response_model=PersonResponse)
def restore_person_endpoint(
    person_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Restore soft-deleted person (§8.1, T3.2)."""
    person = restore_person(person_id, db)
    return serialize_person(person)


@router.post("/{person_id}/set-self", response_model=SetSelfResponse)
def set_self_endpoint(
    person_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Transfer Ego node flag to this person (§8.1, T3.3)."""
    previous, target = set_self_person(person_id, db)
    return SetSelfResponse(
        previous_self_id=previous.id if previous else None,
        new_self_id=target.id,
    )


@router.post("/{person_id}/photo", response_model=PersonResponse)
async def upload_photo_endpoint(
    person_id: uuid.UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload photo for person (max 5MB, JPEG/PNG/WebP, EXIF stripped) (§8.1, T3.6)."""
    person = get_person_by_id(person_id, db)
    raw_bytes = await file.read()
    updated_person = upload_person_photo(person, raw_bytes, db)
    return serialize_person(updated_person)


@router.delete("/{person_id}/photo", status_code=status.HTTP_204_NO_CONTENT)
def delete_photo_endpoint(
    person_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete person's photo and thumbnail (§8.1, T3.6)."""
    person = get_person_by_id(person_id, db)
    delete_person_photo(person, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{person_id}/merge", response_model=MergeResponse)
def merge_persons_endpoint(
    person_id: uuid.UUID,
    payload: MergeRequest,
    db: Session = Depends(get_db),
    graph: GraphStore = Depends(get_graph),
    current_user: User = Depends(get_current_user),
) -> MergeResponse:
    """Merge secondary person into primary person (§12.2.4, T11.3)."""
    return merge_persons(
        primary_id=person_id,
        secondary_id=payload.secondary_id,
        db=db,
        store=graph,
    )
