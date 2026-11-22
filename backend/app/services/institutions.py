import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import (
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.models.institution import Institution, PersonInstitution
from app.models.location import Location
from app.models.person import Person
from app.schemas.institution import (
    InstitutionCreate,
    InstitutionUpdate,
    PersonInstitutionCreate,
    PersonInstitutionUpdate,
)
from app.services.media import get_person_photo_urls, get_storage_backend
from app.services.persons import get_person_by_id, validate_and_fill_locations
from app.utils.bn_text import search_key
from app.utils.phone import normalize_phone
from app.utils.uuid7 import uuid7


def build_institution_search_text(
    name: str,
    name_en: str | None,
    type_: str,
    address_detail: str | None,
    para_village: str | None,
    note: str | None,
    division_name: str | None = None,
    district_name: str | None = None,
    upazila_name: str | None = None,
) -> str:
    """Build unified folded search text for institution (§5.2, §8.6)."""
    parts = [name]
    for p in (
        name_en,
        type_,
        address_detail,
        para_village,
        note,
        division_name,
        district_name,
        upazila_name,
    ):
        if p and str(p).strip():
            parts.append(str(p).strip())
    raw = " ".join(parts)
    return search_key(raw)


def create_institution(data: InstitutionCreate, db: Session) -> Institution:
    """Create a new institution with validated locations and search_text (§5.2, §8.6)."""
    # 1. Idempotency check (§3.3)
    if data.id is not None:
        existing = db.query(Institution).filter(Institution.id == data.id).first()
        if existing:
            if existing.name == data.name and existing.deleted_at is None:
                return existing
            raise ConflictError(f"Institution with ID {data.id} already exists with different data")

    # 2. Location validation & auto-fill
    div_id, dist_id, upz_id = validate_and_fill_locations(
        data.division_id, data.district_id, data.upazila_id, db
    )

    # 3. Phone normalization
    norm_phone = normalize_phone(data.phone) if data.phone else None

    # 4. Fetch location names for search_text
    div_name = db.query(Location.name_bn).filter(Location.id == div_id).scalar() if div_id else None
    dist_name = (
        db.query(Location.name_bn).filter(Location.id == dist_id).scalar() if dist_id else None
    )
    upz_name = db.query(Location.name_bn).filter(Location.id == upz_id).scalar() if upz_id else None

    st = build_institution_search_text(
        name=data.name,
        name_en=data.name_en,
        type_=data.type,
        address_detail=data.address_detail,
        para_village=data.para_village,
        note=data.note,
        division_name=div_name,
        district_name=dist_name,
        upazila_name=upz_name,
    )

    institution = Institution(
        id=data.id or uuid7(),
        name=data.name.strip(),
        name_en=data.name_en.strip() if data.name_en else None,
        type=data.type,
        phone=norm_phone,
        address_detail=data.address_detail.strip() if data.address_detail else None,
        division_id=div_id,
        district_id=dist_id,
        upazila_id=upz_id,
        para_village=data.para_village.strip() if data.para_village else None,
        note=data.note.strip() if data.note else None,
        search_text=st,
    )

    db.add(institution)
    db.commit()
    db.refresh(institution)
    return institution


def get_institution_by_id(
    institution_id: uuid.UUID,
    db: Session,
    include_deleted: bool = False,
) -> Institution:
    """Retrieve institution by ID, filtering deleted_at unless include_deleted is True."""
    query = db.query(Institution).filter(Institution.id == institution_id)
    if not include_deleted:
        query = query.filter(Institution.deleted_at.is_(None))
    inst = query.first()
    if not inst:
        raise NotFoundError(f"Institution with ID {institution_id} not found")
    return inst


def update_institution(
    institution_id: uuid.UUID,
    data: InstitutionUpdate,
    db: Session,
) -> Institution:
    """Update institution details with location re-validation and search_text update."""
    inst = get_institution_by_id(institution_id, db)
    update_dict = data.model_dump(exclude_unset=True)

    # Re-validate locations if any location ID changed
    if any(k in update_dict for k in ("division_id", "district_id", "upazila_id")):
        new_div = update_dict.get("division_id", inst.division_id)
        new_dist = update_dict.get("district_id", inst.district_id)
        new_upz = update_dict.get("upazila_id", inst.upazila_id)
        div_id, dist_id, upz_id = validate_and_fill_locations(new_div, new_dist, new_upz, db)
        inst.division_id = div_id
        inst.district_id = dist_id
        inst.upazila_id = upz_id

    # Phone normalization
    if "phone" in update_dict:
        inst.phone = normalize_phone(update_dict["phone"]) if update_dict["phone"] else None

    # Update other scalar fields
    for field in ("name", "name_en", "type", "address_detail", "para_village", "note"):
        if field in update_dict:
            val = update_dict[field]
            setattr(inst, field, val.strip() if isinstance(val, str) else val)

    # Re-compute search text
    div_name = (
        db.query(Location.name_bn).filter(Location.id == inst.division_id).scalar()
        if inst.division_id
        else None
    )
    dist_name = (
        db.query(Location.name_bn).filter(Location.id == inst.district_id).scalar()
        if inst.district_id
        else None
    )
    upz_name = (
        db.query(Location.name_bn).filter(Location.id == inst.upazila_id).scalar()
        if inst.upazila_id
        else None
    )

    inst.search_text = build_institution_search_text(
        name=inst.name,
        name_en=inst.name_en,
        type_=inst.type,
        address_detail=inst.address_detail,
        para_village=inst.para_village,
        note=inst.note,
        division_name=div_name,
        district_name=dist_name,
        upazila_name=upz_name,
    )
    inst.updated_at = datetime.now(UTC)

    db.commit()
    db.refresh(inst)
    return inst


def soft_delete_institution(institution_id: uuid.UUID, db: Session) -> Institution:
    """Soft delete institution and cascade soft delete to person_institutions."""
    inst = get_institution_by_id(institution_id, db)
    now = datetime.now(UTC)
    inst.deleted_at = now
    inst.updated_at = now

    # Cascade soft delete to associated person_institutions
    db.query(PersonInstitution).filter(
        PersonInstitution.institution_id == institution_id,
        PersonInstitution.deleted_at.is_(None),
    ).update(
        {"deleted_at": now, "updated_at": now},
        synchronize_session=False,
    )

    db.commit()
    db.refresh(inst)
    return inst


def restore_institution(institution_id: uuid.UUID, db: Session) -> Institution:
    """Restore soft-deleted institution."""
    inst = get_institution_by_id(institution_id, db, include_deleted=True)
    if inst.deleted_at is None:
        return inst

    deleted_timestamp = inst.deleted_at
    now = datetime.now(UTC)
    inst.deleted_at = None
    inst.updated_at = now

    # Restore associated person_institutions that were deleted at the same time
    db.query(PersonInstitution).filter(
        PersonInstitution.institution_id == institution_id,
        PersonInstitution.deleted_at == deleted_timestamp,
    ).update(
        {"deleted_at": None, "updated_at": now},
        synchronize_session=False,
    )

    db.commit()
    db.refresh(inst)
    return inst


# -------------------------------------------------------------------------
# PersonInstitution Services (§5.2, §8.6)
# -------------------------------------------------------------------------


def create_person_institution(
    data: PersonInstitutionCreate,
    db: Session,
) -> PersonInstitution:
    """Create a PersonInstitution affiliation with validation and unique checking."""
    # 1. Idempotency check
    if data.id is not None:
        existing = db.query(PersonInstitution).filter(PersonInstitution.id == data.id).first()
        if existing:
            if existing.deleted_at is None:
                return existing
            raise ConflictError(
                f"PersonInstitution with ID {data.id} already exists with different state"
            )

    # 2. Check person and institution exist and are active
    get_person_by_id(data.person_id, db)
    get_institution_by_id(data.institution_id, db)

    # 3. Rule validations:
    # - left_year >= joined_year
    # - if is_current then left_year must be None
    if data.is_current and data.left_year is not None:
        raise ValidationError(
            "Current institution affiliation cannot have a left_year",
            code="invalid_left_year",
        )
    if (
        data.joined_year is not None
        and data.left_year is not None
        and data.left_year < data.joined_year
    ):
        raise ValidationError(
            "left_year must be greater than or equal to joined_year",
            code="invalid_years",
        )

    # 4. Check unique partial index on (person_id, institution_id, designation, joined_year) WHERE deleted_at IS NULL
    existing_affiliation = (
        db.query(PersonInstitution)
        .filter(
            PersonInstitution.person_id == data.person_id,
            PersonInstitution.institution_id == data.institution_id,
            PersonInstitution.designation == data.designation,
            PersonInstitution.joined_year == data.joined_year,
            PersonInstitution.deleted_at.is_(None),
        )
        .first()
    )
    if existing_affiliation:
        raise ConflictError(
            "An active affiliation with this person, institution, designation, and joined_year already exists"
        )

    pi = PersonInstitution(
        id=data.id or uuid7(),
        person_id=data.person_id,
        institution_id=data.institution_id,
        designation=data.designation.strip() if data.designation else None,
        is_current=data.is_current,
        joined_year=data.joined_year,
        left_year=data.left_year,
        note=data.note.strip() if data.note else None,
    )

    db.add(pi)
    db.commit()
    db.refresh(pi)
    return pi


def get_person_institution_by_id(
    pi_id: uuid.UUID,
    db: Session,
    include_deleted: bool = False,
) -> PersonInstitution:
    """Retrieve PersonInstitution by ID, filtering deleted_at unless include_deleted."""
    query = db.query(PersonInstitution).filter(PersonInstitution.id == pi_id)
    if not include_deleted:
        query = query.filter(PersonInstitution.deleted_at.is_(None))
    pi = query.first()
    if not pi:
        raise NotFoundError(f"PersonInstitution with ID {pi_id} not found")
    return pi


def update_person_institution(
    pi_id: uuid.UUID,
    data: PersonInstitutionUpdate,
    db: Session,
) -> PersonInstitution:
    """Update PersonInstitution with current/left_year validation and unique checking."""
    pi = get_person_institution_by_id(pi_id, db)
    update_dict = data.model_dump(exclude_unset=True)

    target_is_current = update_dict.get("is_current", pi.is_current)
    target_joined_year = update_dict.get("joined_year", pi.joined_year)

    if target_is_current is True:
        if "left_year" in update_dict and update_dict["left_year"] is not None:
            raise ValidationError(
                "Current institution affiliation cannot have a left_year",
                code="invalid_left_year",
            )
        target_left_year = None
    else:
        target_left_year = update_dict.get("left_year", pi.left_year)

    if (
        target_joined_year is not None
        and target_left_year is not None
        and target_left_year < target_joined_year
    ):
        raise ValidationError(
            "left_year must be greater than or equal to joined_year",
            code="invalid_years",
        )

    target_designation = update_dict.get("designation", pi.designation)
    clean_designation = target_designation.strip() if isinstance(target_designation, str) else None

    # Check unique constraint if key fields changed
    if clean_designation != pi.designation or target_joined_year != pi.joined_year:
        conflict = (
            db.query(PersonInstitution)
            .filter(
                PersonInstitution.person_id == pi.person_id,
                PersonInstitution.institution_id == pi.institution_id,
                PersonInstitution.designation == clean_designation,
                PersonInstitution.joined_year == target_joined_year,
                PersonInstitution.id != pi.id,
                PersonInstitution.deleted_at.is_(None),
            )
            .first()
        )
        if conflict:
            raise ConflictError(
                "An active affiliation with this person, institution, designation, and joined_year already exists"
            )

    pi.is_current = target_is_current
    pi.joined_year = target_joined_year
    pi.left_year = target_left_year
    if "designation" in update_dict:
        pi.designation = clean_designation
    if "note" in update_dict:
        pi.note = update_dict["note"].strip() if update_dict["note"] else None
    pi.updated_at = datetime.now(UTC)

    db.commit()
    db.refresh(pi)
    return pi


def soft_delete_person_institution(
    pi_id: uuid.UUID,
    db: Session,
) -> PersonInstitution:
    """Soft delete person institution affiliation."""
    pi = get_person_institution_by_id(pi_id, db)
    now = datetime.now(UTC)
    pi.deleted_at = now
    pi.updated_at = now
    db.commit()
    db.refresh(pi)
    return pi


def get_institution_people(
    institution_id: uuid.UUID,
    db: Session,
) -> dict[str, Any]:
    """Retrieve current and former people of an institution (§8.6)."""
    # Verify institution exists and is not soft-deleted
    get_institution_by_id(institution_id, db)

    # Query active PersonInstitution records where Person is also active
    affiliations = (
        db.query(PersonInstitution)
        .join(Person, PersonInstitution.person_id == Person.id)
        .filter(
            PersonInstitution.institution_id == institution_id,
            PersonInstitution.deleted_at.is_(None),
            Person.deleted_at.is_(None),
        )
        .all()
    )

    storage = get_storage_backend()
    current_items: list[dict[str, Any]] = []
    former_items: list[dict[str, Any]] = []

    for aff in affiliations:
        p = aff.person
        p_url, p_thumb = get_person_photo_urls(p, storage) if p else (None, None)
        item = {
            "id": aff.id,
            "person_id": aff.person_id,
            "full_name": p.full_name if p else "",
            "surname": p.surname if p else None,
            "nickname": p.nickname if p else None,
            "designation": aff.designation,
            "is_current": aff.is_current,
            "joined_year": aff.joined_year,
            "left_year": aff.left_year,
            "note": aff.note,
            "photo_key": p.photo_key if p else None,
            "photo_thumb_key": p.photo_thumb_key if p else None,
            "photo_url": p_url,
            "photo_thumb_url": p_thumb,
        }
        if aff.is_current:
            current_items.append(item)
        else:
            former_items.append(item)

    # Sort current: joined_year DESC (nulls last), then full_name ASC
    current_items.sort(
        key=lambda x: (
            -(x["joined_year"] or 0),
            0 if x["joined_year"] is not None else 1,
            x["full_name"],
        )
    )

    # Sort former: left_year DESC (nulls last), joined_year DESC (nulls last), then full_name ASC
    former_items.sort(
        key=lambda x: (
            -(x["left_year"] or 0),
            0 if x["left_year"] is not None else 1,
            -(x["joined_year"] or 0),
            0 if x["joined_year"] is not None else 1,
            x["full_name"],
        )
    )

    return {
        "institution_id": institution_id,
        "current": current_items,
        "former": former_items,
        "total": len(current_items) + len(former_items),
    }


def get_person_institutions(
    person_id: uuid.UUID,
    db: Session,
) -> list[dict[str, Any]]:
    """Retrieve all active institution affiliations for a person (§8.6)."""
    get_person_by_id(person_id, db)

    affiliations = (
        db.query(PersonInstitution)
        .join(Institution, PersonInstitution.institution_id == Institution.id)
        .filter(
            PersonInstitution.person_id == person_id,
            PersonInstitution.deleted_at.is_(None),
            Institution.deleted_at.is_(None),
        )
        .all()
    )

    results: list[dict[str, Any]] = []
    for aff in affiliations:
        inst = aff.institution
        results.append(
            {
                "id": aff.id,
                "person_id": aff.person_id,
                "institution_id": aff.institution_id,
                "institution_name": inst.name if inst else "",
                "institution_type": inst.type if inst else "",
                "designation": aff.designation,
                "is_current": aff.is_current,
                "joined_year": aff.joined_year,
                "left_year": aff.left_year,
                "note": aff.note,
                "created_at": aff.created_at,
                "updated_at": aff.updated_at,
                "sync_seq": aff.sync_seq,
            }
        )

    # Order by is_current desc, left_year desc nullslast, joined_year desc nullslast
    results.sort(
        key=lambda x: (
            not x["is_current"],
            -(x["left_year"] or 0),
            0 if x["left_year"] is not None else 1,
            -(x["joined_year"] or 0),
            0 if x["joined_year"] is not None else 1,
        )
    )
    return results
