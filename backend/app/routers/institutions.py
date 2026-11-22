import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.constants import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import BadRequestError
from app.core.pagination import PaginatedResponse, decode_cursor, encode_cursor
from app.models.institution import Institution, PersonInstitution
from app.models.user import User
from app.schemas.institution import (
    InstitutionCreate,
    InstitutionPeopleResponse,
    InstitutionResponse,
    InstitutionUpdate,
    PersonInstitutionCreate,
    PersonInstitutionResponse,
    PersonInstitutionUpdate,
)
from app.services.institutions import (
    create_institution,
    create_person_institution,
    get_institution_by_id,
    get_institution_people,
    get_person_institution_by_id,
    get_person_institutions,
    restore_institution,
    soft_delete_institution,
    soft_delete_person_institution,
    update_institution,
    update_person_institution,
)
from app.utils.bn_text import search_key
from app.utils.phone import normalize_phone

router = APIRouter(tags=["institutions"])


def serialize_institution(inst: Institution) -> InstitutionResponse:
    return InstitutionResponse(
        id=inst.id,
        name=inst.name,
        name_en=inst.name_en,
        type=inst.type,
        phone=inst.phone,
        address_detail=inst.address_detail,
        division_id=inst.division_id,
        district_id=inst.district_id,
        upazila_id=inst.upazila_id,
        division_name=inst.division_name,
        district_name=inst.district_name,
        upazila_name=inst.upazila_name,
        para_village=inst.para_village,
        note=inst.note,
        created_at=inst.created_at,
        updated_at=inst.updated_at,
        sync_seq=inst.sync_seq,
    )


def serialize_person_institution(pi: PersonInstitution) -> PersonInstitutionResponse:
    resp = PersonInstitutionResponse.model_validate(pi)
    if pi.person:
        resp.person_name = pi.person.full_name
    if pi.institution:
        resp.institution_name = pi.institution.name
    return resp


# -------------------------------------------------------------------------
# Institutions Endpoints (§5.2, §8.6, §15)
# -------------------------------------------------------------------------


@router.post(
    "/institutions",
    response_model=InstitutionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_institution_endpoint(
    data: InstitutionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new institution with validated locations and search_text."""
    inst = create_institution(data, db)
    return serialize_institution(inst)


@router.get(
    "/institutions",
    response_model=PaginatedResponse[InstitutionResponse],
)
def list_institutions_endpoint(
    q: str | None = None,
    type: str | None = None,
    division_id: int | None = None,
    district_id: int | None = None,
    upazila_id: int | None = None,
    para_village: str | None = None,
    cursor: str | None = None,
    limit: int = Query(default=DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List institutions with cursor-based pagination and filters (§8.6)."""
    query = db.query(Institution).filter(Institution.deleted_at.is_(None))

    if type:
        query = query.filter(Institution.type == type)
    if division_id is not None:
        query = query.filter(Institution.division_id == division_id)
    if district_id is not None:
        query = query.filter(Institution.district_id == district_id)
    if upazila_id is not None:
        query = query.filter(Institution.upazila_id == upazila_id)
    if para_village:
        query = query.filter(Institution.para_village.ilike(f"%{para_village.strip()}%"))

    if q and q.strip():
        search_term = q.strip()
        sk = search_key(search_term)
        norm_phone = normalize_phone(search_term)
        if norm_phone:
            query = query.filter(
                or_(
                    Institution.phone == norm_phone,
                    Institution.search_text.ilike(f"%{sk}%"),
                )
            )
        else:
            query = query.filter(Institution.search_text.ilike(f"%{sk}%"))

    if cursor:
        try:
            cursor_k, cursor_id = decode_cursor(cursor)
            cursor_dt = datetime.fromisoformat(cursor_k)
            cursor_uuid = uuid.UUID(cursor_id)
            query = query.filter(
                or_(
                    Institution.created_at < cursor_dt,
                    and_(
                        Institution.created_at == cursor_dt,
                        Institution.id < cursor_uuid,
                    ),
                )
            )
        except Exception as exc:
            raise BadRequestError(f"Invalid cursor: {exc}") from exc

    query = query.order_by(Institution.created_at.desc(), Institution.id.desc())
    items = query.limit(limit + 1).all()

    has_more = len(items) > limit
    page_items = items[:limit]

    next_cursor = None
    if has_more and page_items:
        last = page_items[-1]
        next_cursor = encode_cursor(last.created_at.isoformat(), str(last.id))

    return PaginatedResponse(
        items=[serialize_institution(item) for item in page_items],
        next_cursor=next_cursor,
    )


@router.get(
    "/institutions/{institution_id}",
    response_model=InstitutionResponse,
)
def get_institution_endpoint(
    institution_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve institution by ID."""
    inst = get_institution_by_id(institution_id, db)
    return serialize_institution(inst)


@router.patch(
    "/institutions/{institution_id}",
    response_model=InstitutionResponse,
)
def update_institution_endpoint(
    institution_id: uuid.UUID,
    data: InstitutionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update institution details with location re-validation."""
    inst = update_institution(institution_id, data, db)
    return serialize_institution(inst)


@router.delete(
    "/institutions/{institution_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_institution_endpoint(
    institution_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete institution and associated affiliations."""
    soft_delete_institution(institution_id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/institutions/{institution_id}/restore",
    response_model=InstitutionResponse,
)
def restore_institution_endpoint(
    institution_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Restore soft-deleted institution."""
    inst = restore_institution(institution_id, db)
    return serialize_institution(inst)


@router.get(
    "/institutions/{institution_id}/people",
    response_model=InstitutionPeopleResponse,
)
def get_institution_people_endpoint(
    institution_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get current and former people of an institution (§8.6)."""
    return get_institution_people(institution_id, db)


# -------------------------------------------------------------------------
# PersonInstitution Endpoints (§5.2, §8.6, §15)
# -------------------------------------------------------------------------


@router.post(
    "/person-institutions",
    response_model=PersonInstitutionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_person_institution_endpoint(
    data: PersonInstitutionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a person-institution affiliation."""
    pi = create_person_institution(data, db)
    return serialize_person_institution(pi)


@router.get(
    "/person-institutions/{pi_id}",
    response_model=PersonInstitutionResponse,
)
def get_person_institution_endpoint(
    pi_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve a single person-institution affiliation by ID."""
    pi = get_person_institution_by_id(pi_id, db)
    return serialize_person_institution(pi)


@router.patch(
    "/person-institutions/{pi_id}",
    response_model=PersonInstitutionResponse,
)
def update_person_institution_endpoint(
    pi_id: uuid.UUID,
    data: PersonInstitutionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a person-institution affiliation."""
    pi = update_person_institution(pi_id, data, db)
    return serialize_person_institution(pi)


@router.delete(
    "/person-institutions/{pi_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_person_institution_endpoint(
    pi_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft delete a person-institution affiliation."""
    soft_delete_person_institution(pi_id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/persons/{person_id}/institutions",
)
def get_person_institutions_endpoint(
    person_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all institution affiliations for a person (§8.6)."""
    return get_person_institutions(person_id, db)
