import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.errors import (
    AppException,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.models.location import Location
from app.models.person import Person
from app.schemas.person import PersonCreate, PersonUpdate
from app.utils.bn_text import search_key
from app.utils.phone import normalize_phones
from app.utils.uuid7 import uuid7


def validate_and_fill_locations(
    division_id: int | None,
    district_id: int | None,
    upazila_id: int | None,
    db: Session,
) -> tuple[int | None, int | None, int | None]:
    """Validate and denormalize location hierarchy (§8.1).

    Selecting upazila auto-fills district and division;
    selecting district auto-fills division;
    inconsistent combinations are rejected with 422.
    """
    if upazila_id is not None:
        upz = (
            db.query(Location)
            .filter(Location.id == upazila_id, Location.level == "upazila")
            .first()
        )
        if not upz:
            raise ValidationError(f"Upazila ID {upazila_id} not found", code="invalid_upazila")

        expected_dist_id = upz.parent_id
        if district_id is not None and district_id != expected_dist_id:
            raise ValidationError(
                f"Inconsistent location: Upazila {upz.name_en} belongs to district {expected_dist_id}, but {district_id} was provided",
                code="inconsistent_location",
            )
        district_id = expected_dist_id

        dist = db.query(Location).filter(Location.id == district_id).first()
        expected_div_id = dist.parent_id if dist else None
        if division_id is not None and division_id != expected_div_id:
            raise ValidationError(
                f"Inconsistent location: District {dist.name_en if dist else district_id} belongs to division {expected_div_id}, but {division_id} was provided",
                code="inconsistent_location",
            )
        division_id = expected_div_id

    elif district_id is not None:
        dist = (
            db.query(Location)
            .filter(Location.id == district_id, Location.level == "district")
            .first()
        )
        if not dist:
            raise ValidationError(f"District ID {district_id} not found", code="invalid_district")

        expected_div_id = dist.parent_id
        if division_id is not None and division_id != expected_div_id:
            raise ValidationError(
                f"Inconsistent location: District {dist.name_en} belongs to division {expected_div_id}, but {division_id} was provided",
                code="inconsistent_location",
            )
        division_id = expected_div_id

    elif division_id is not None:
        div = (
            db.query(Location)
            .filter(Location.id == division_id, Location.level == "division")
            .first()
        )
        if not div:
            raise ValidationError(f"Division ID {division_id} not found", code="invalid_division")

    return division_id, district_id, upazila_id


def build_search_text(
    full_name: str,
    surname: str | None,
    nickname: str | None,
    occupation: str | None,
    address_detail: str | None,
    para_village: str | None,
    division_name: str | None = None,
    district_name: str | None = None,
    upazila_name: str | None = None,
) -> str:
    """Build unified folded search text for person (§5.2)."""
    parts = [full_name]
    for p in (
        surname,
        nickname,
        occupation,
        address_detail,
        para_village,
        division_name,
        district_name,
        upazila_name,
    ):
        if p and p.strip():
            parts.append(p.strip())
    raw = " ".join(parts)
    return search_key(raw)


def create_person(data: PersonCreate, db: Session, commit: bool = True) -> Person:
    """Create a new person with normalized phones, validated locations, and search text (§8.1)."""
    # 1. Idempotency check (§3.3)
    if data.id is not None:
        existing = db.query(Person).filter(Person.id == data.id).first()
        if existing:
            # Check if identical
            if existing.full_name == data.full_name and existing.deleted_at is None:
                return existing
            raise ConflictError(f"Person with ID {data.id} already exists with different data")

    # 2. Location validation & auto-fill
    div_id, dist_id, upz_id = validate_and_fill_locations(
        data.division_id, data.district_id, data.upazila_id, db
    )

    # 3. Phone normalization
    normalized_phones = normalize_phones(data.phones)

    # 4. Ego node uniqueness check (§8.1)
    if data.is_self:
        existing_self = (
            db.query(Person).filter(Person.is_self.is_(True), Person.deleted_at.is_(None)).first()
        )
        if existing_self:
            raise ConflictError(
                "An Ego person (is_self) already exists; use set-self to transfer the flag"
            )

    # 5. Fetch location names for search_text
    div_name = db.query(Location.name_bn).filter(Location.id == div_id).scalar() if div_id else None
    dist_name = (
        db.query(Location.name_bn).filter(Location.id == dist_id).scalar() if dist_id else None
    )
    upz_name = db.query(Location.name_bn).filter(Location.id == upz_id).scalar() if upz_id else None

    st = build_search_text(
        full_name=data.full_name,
        surname=data.surname,
        nickname=data.nickname,
        occupation=data.occupation,
        address_detail=data.address_detail,
        para_village=data.para_village,
        division_name=div_name,
        district_name=dist_name,
        upazila_name=upz_name,
    )

    person = Person(
        id=data.id or uuid7(),
        full_name=data.full_name.strip(),
        surname=data.surname.strip() if data.surname else None,
        nickname=data.nickname.strip() if data.nickname else None,
        gender=data.gender,
        phones=normalized_phones,
        occupation=data.occupation.strip() if data.occupation else None,
        birth_year=data.birth_year,
        address_detail=data.address_detail.strip() if data.address_detail else None,
        division_id=div_id,
        district_id=dist_id,
        upazila_id=upz_id,
        para_village=data.para_village.strip() if data.para_village else None,
        is_self=data.is_self,
        social_profiles=data.social_profiles if data.social_profiles is not None else [],
        search_text=st,
    )

    db.add(person)
    if commit:
        db.commit()
        db.refresh(person)
    else:
        db.flush()
    return person


def get_person_by_id(person_id: uuid.UUID, db: Session, include_deleted: bool = False) -> Person:
    """Retrieve person by ID, filtering deleted_at unless include_deleted is True."""
    query = db.query(Person).filter(Person.id == person_id)
    if not include_deleted:
        query = query.filter(Person.deleted_at.is_(None))
    person = query.first()
    if not person:
        raise NotFoundError(f"Person with ID {person_id} not found")
    return person


def update_person(person_id: uuid.UUID, data: PersonUpdate, db: Session) -> Person:
    """Update person details with location re-validation and search text update."""
    person = get_person_by_id(person_id, db)

    update_dict = data.model_dump(exclude_unset=True)

    # Re-validate locations if any location ID changed
    if any(k in update_dict for k in ("division_id", "district_id", "upazila_id")):
        new_div = update_dict.get("division_id", person.division_id)
        new_dist = update_dict.get("district_id", person.district_id)
        new_upz = update_dict.get("upazila_id", person.upazila_id)
        div_id, dist_id, upz_id = validate_and_fill_locations(new_div, new_dist, new_upz, db)
        person.division_id = div_id
        person.district_id = dist_id
        person.upazila_id = upz_id

    # Phones normalization
    if "phones" in update_dict and update_dict["phones"] is not None:
        person.phones = normalize_phones(update_dict["phones"])

    if "social_profiles" in update_dict and update_dict["social_profiles"] is not None:
        person.social_profiles = update_dict["social_profiles"]

    # Update other scalar fields
    for field in (
        "full_name",
        "surname",
        "nickname",
        "gender",
        "occupation",
        "birth_year",
        "address_detail",
        "para_village",
    ):
        if field in update_dict:
            val = update_dict[field]
            setattr(person, field, val.strip() if isinstance(val, str) else val)

    # Re-compute search text
    div_name = (
        db.query(Location.name_bn).filter(Location.id == person.division_id).scalar()
        if person.division_id
        else None
    )
    dist_name = (
        db.query(Location.name_bn).filter(Location.id == person.district_id).scalar()
        if person.district_id
        else None
    )
    upz_name = (
        db.query(Location.name_bn).filter(Location.id == person.upazila_id).scalar()
        if person.upazila_id
        else None
    )

    person.search_text = build_search_text(
        full_name=person.full_name,
        surname=person.surname,
        nickname=person.nickname,
        occupation=person.occupation,
        address_detail=person.address_detail,
        para_village=person.para_village,
        division_name=div_name,
        district_name=dist_name,
        upazila_name=upz_name,
    )
    person.updated_at = datetime.now(UTC)

    db.commit()
    db.refresh(person)
    return person


def soft_delete_person(person_id: uuid.UUID, db: Session) -> Person:
    """Soft delete person with Ego protection and cascades (§8.1, §8.3, §8.6)."""
    person = get_person_by_id(person_id, db)
    if person.is_self:
        raise AppException(400, "cannot_delete_self", "The Ego person (is_self) cannot be deleted")

    now = datetime.now(UTC)
    person.deleted_at = now
    person.updated_at = now

    # Cascade soft-delete to relationships
    from app.models.institution import PersonInstitution
    from app.models.relationship import Relationship, RelationshipHistory

    active_rels = (
        db.query(Relationship)
        .filter(
            (Relationship.person_a_id == person_id) | (Relationship.person_b_id == person_id),
            Relationship.deleted_at.is_(None),
        )
        .all()
    )

    for rel in active_rels:
        rel.deleted_at = now
        rel.updated_at = now
        hist = RelationshipHistory(
            relationship_id=rel.id,
            at=now,
            field="deleted",
            old_value=None,
            new_value=rel.status,
        )
        db.add(hist)

    # Cascade soft-delete to person_institutions
    db.query(PersonInstitution).filter(
        PersonInstitution.person_id == person_id,
        PersonInstitution.deleted_at.is_(None),
    ).update(
        {"deleted_at": now, "updated_at": now},
        synchronize_session="fetch",
    )

    # Cascade soft-delete to group_members (§5.2, §8.1)
    from app.models.group import GroupMember

    db.query(GroupMember).filter(
        GroupMember.person_id == person_id,
        GroupMember.deleted_at.is_(None),
    ).update(
        {"deleted_at": now, "updated_at": now},
        synchronize_session="fetch",
    )

    # Cascade soft-delete to notes targeting this person (§8.4)
    from app.models.note import Note

    db.query(Note).filter(
        Note.person_id == person_id,
        Note.deleted_at.is_(None),
    ).update(
        {"deleted_at": now, "updated_at": now},
        synchronize_session="fetch",
    )

    db.commit()
    return person


def restore_person(person_id: uuid.UUID, db: Session) -> Person:
    """Restore soft-deleted person and reverse cascades done at the same timestamp (§8.1, §8.3, §8.6)."""
    person = get_person_by_id(person_id, db, include_deleted=True)
    if person.deleted_at is None:
        return person

    deleted_timestamp = person.deleted_at
    now = datetime.now(UTC)
    person.deleted_at = None
    person.updated_at = now

    from app.models.institution import Institution, PersonInstitution
    from app.models.relationship import Relationship, RelationshipHistory

    # Reverse cascade for relationships deleted at the same timestamp
    cascaded_rels = (
        db.query(Relationship)
        .filter(
            (Relationship.person_a_id == person_id) | (Relationship.person_b_id == person_id),
            Relationship.deleted_at == deleted_timestamp,
        )
        .all()
    )

    for rel in cascaded_rels:
        other_id = rel.person_b_id if rel.person_a_id == person_id else rel.person_a_id
        other_person = (
            db.query(Person).filter(Person.id == other_id, Person.deleted_at.is_(None)).first()
        )
        if other_person:
            rel.deleted_at = None
            rel.updated_at = now
            hist = RelationshipHistory(
                relationship_id=rel.id,
                at=now,
                field="restored",
                old_value=None,
                new_value=rel.status,
            )
            db.add(hist)

    # Reverse cascade for person_institutions deleted at the same timestamp
    cascaded_pis = (
        db.query(PersonInstitution)
        .filter(
            PersonInstitution.person_id == person_id,
            PersonInstitution.deleted_at == deleted_timestamp,
        )
        .all()
    )

    for pi in cascaded_pis:
        inst = (
            db.query(Institution)
            .filter(Institution.id == pi.institution_id, Institution.deleted_at.is_(None))
            .first()
        )
        if inst:
            pi.deleted_at = None
            pi.updated_at = now

    # Reverse cascade for group_members deleted at the same timestamp (§5.2, §8.1)
    from app.models.group import FamilyGroup, GroupMember

    cascaded_gms = (
        db.query(GroupMember)
        .filter(
            GroupMember.person_id == person_id,
            GroupMember.deleted_at == deleted_timestamp,
        )
        .all()
    )

    for gm in cascaded_gms:
        group = (
            db.query(FamilyGroup)
            .filter(FamilyGroup.id == gm.group_id, FamilyGroup.deleted_at.is_(None))
            .first()
        )
        if group:
            gm.deleted_at = None
            gm.updated_at = now

    # Reverse cascade for notes targeting this person deleted at the same timestamp (§8.4)
    from app.models.note import Note

    db.query(Note).filter(
        Note.person_id == person_id,
        Note.deleted_at == deleted_timestamp,
    ).update(
        {"deleted_at": None, "updated_at": now},
        synchronize_session="fetch",
    )

    db.commit()
    db.refresh(person)
    return person


def set_self_person(target_id: uuid.UUID, db: Session) -> tuple[Person | None, Person]:
    """Atomically transfer the is_self flag to the target person (§8.1)."""
    target = get_person_by_id(target_id, db)
    if target.is_self:
        return None, target

    now = datetime.now(UTC)
    previous = (
        db.query(Person).filter(Person.is_self.is_(True), Person.deleted_at.is_(None)).first()
    )
    if previous:
        previous.is_self = False
        previous.updated_at = now

    target.is_self = True
    target.updated_at = now

    db.commit()
    db.refresh(target)
    if previous:
        db.refresh(previous)
    return previous, target
