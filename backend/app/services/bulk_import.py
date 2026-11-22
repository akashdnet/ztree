import csv
import io
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.constants import BULK_IMPORT_MAX_ROWS
from app.core.errors import BadRequestError, ValidationError
from app.models.location import Location
from app.models.person import Person
from app.schemas.person import (
    BulkImportCommitItem,
    BulkImportCommitResponse,
    BulkImportPreviewResponse,
    BulkImportRowPreview,
    DuplicateCandidate,
    DuplicateCheckRequest,
    PersonCreate,
)
from app.services.duplicates import check_duplicates
from app.services.persons import create_person, validate_and_fill_locations
from app.utils.bn_text import search_key
from app.utils.phone import is_valid_bd_mobile, normalize_phone

EXPECTED_HEADERS = {
    "full_name",
    "surname",
    "phone",
    "occupation",
    "birth_year",
    "division",
    "district",
    "upazila",
    "para_village",
    "address_detail",
    "gender",
}


def _resolve_location_name(
    name: str, level: str, db: Session, parent_id: int | None = None
) -> Location | None:
    """Resolve location by name and level (exact/folded matching)."""
    if not name or not name.strip():
        return None

    clean_name = name.strip()
    k = search_key(clean_name)
    query = db.query(Location).filter(Location.level == level)
    if parent_id is not None:
        query = query.filter(Location.parent_id == parent_id)

    candidates = query.all()
    # 1. Exact match on name_bn or name_en
    for loc in candidates:
        if loc.name_bn == clean_name or loc.name_en.lower() == clean_name.lower():
            return loc

    # 2. Match on folded/search_key
    for loc in candidates:
        if search_key(loc.name_bn) == k or search_key(loc.name_en) == k:
            return loc
        if any(search_key(alias) == k for alias in (loc.aliases or [])):
            return loc

    return None


def preview_bulk_import(csv_content: str, db: Session) -> BulkImportPreviewResponse:
    """Parse CSV, validate each row, resolve locations, and check duplicates (§15)."""
    # Use utf-8-sig to handle optional BOM
    reader = csv.DictReader(io.StringIO(csv_content.strip()))
    if not reader.fieldnames:
        raise BadRequestError("CSV file is empty or missing headers")

    header_set = {h.strip().lower() for h in reader.fieldnames if h}
    if "full_name" not in header_set:
        raise ValidationError("CSV must contain at least 'full_name' column", code="missing_header")

    rows_preview: list[BulkImportRowPreview] = []
    valid_count = 0
    invalid_count = 0

    row_index = 0
    for raw_row in reader:
        row_index += 1
        if row_index > BULK_IMPORT_MAX_ROWS:
            raise BadRequestError(
                f"Exceeded maximum limit of {BULK_IMPORT_MAX_ROWS} rows per import"
            )

        errors: list[str] = []
        warnings: list[str] = []
        parsed: dict[str, Any] = {}

        # 1. Full name validation
        full_name = raw_row.get("full_name", "").strip()
        if not full_name:
            errors.append("Full name is required")
        parsed["full_name"] = full_name

        # 2. Optional text fields
        parsed["surname"] = raw_row.get("surname", "").strip() or None
        parsed["occupation"] = raw_row.get("occupation", "").strip() or None
        parsed["para_village"] = raw_row.get("para_village", "").strip() or None
        parsed["address_detail"] = raw_row.get("address_detail", "").strip() or None

        # 3. Gender validation
        gender = (raw_row.get("gender") or "").strip().lower() or "unknown"
        if gender not in ("male", "female", "other", "unknown"):
            warnings.append(f"Invalid gender '{gender}', defaulted to 'unknown'")
            gender = "unknown"
        parsed["gender"] = gender

        # 4. Phone validation
        phone_raw = raw_row.get("phone", "").strip()
        phones = []
        if phone_raw:
            norm_phone = normalize_phone(phone_raw)
            if norm_phone:
                phones.append(norm_phone)
                if not is_valid_bd_mobile(norm_phone):
                    warnings.append(
                        f"Phone '{phone_raw}' is not a standard Bangladesh mobile number"
                    )
            else:
                warnings.append(f"Could not normalize phone '{phone_raw}'")
        parsed["phones"] = phones

        # 5. Birth year validation
        birth_year_raw = raw_row.get("birth_year", "").strip()
        parsed["birth_year"] = None
        if birth_year_raw:
            try:
                by = int(birth_year_raw)
                if 1900 <= by <= 2100:
                    parsed["birth_year"] = by
                else:
                    errors.append(f"Birth year {by} out of valid range (1900-2100)")
            except ValueError:
                errors.append(f"Invalid birth year format: '{birth_year_raw}'")

        # 6. Location resolution
        div_str = raw_row.get("division", "").strip()
        dist_str = raw_row.get("district", "").strip()
        upz_str = raw_row.get("upazila", "").strip()

        division_id = None
        district_id = None
        upazila_id = None

        if upz_str:
            upz = _resolve_location_name(upz_str, "upazila", db)
            if upz:
                upazila_id = upz.id
            else:
                warnings.append(f"Could not resolve upazila '{upz_str}'")

        if dist_str:
            dist = _resolve_location_name(dist_str, "district", db)
            if dist:
                district_id = dist.id
            else:
                warnings.append(f"Could not resolve district '{dist_str}'")

        if div_str:
            div = _resolve_location_name(div_str, "division", db)
            if div:
                division_id = div.id
            else:
                warnings.append(f"Could not resolve division '{div_str}'")

        # Location hierarchy validation & auto-fill
        if upazila_id or district_id or division_id:
            try:
                division_id, district_id, upazila_id = validate_and_fill_locations(
                    division_id, district_id, upazila_id, db
                )
            except ValidationError as ve:
                errors.append(str(ve.message))

        parsed["division_id"] = division_id
        parsed["district_id"] = district_id
        parsed["upazila_id"] = upazila_id

        # 7. Duplicate checking
        dup_candidates: list[DuplicateCandidate] = []
        if full_name:
            dup_candidates = check_duplicates(
                DuplicateCheckRequest(
                    full_name=full_name,
                    phones=phones,
                    upazila_id=upazila_id,
                    para_village=parsed["para_village"],
                    birth_year=parsed["birth_year"],
                ),
                db,
            )
            if dup_candidates:
                warnings.append(f"Found {len(dup_candidates)} potential duplicate candidate(s)")

        is_valid = len(errors) == 0
        if is_valid:
            valid_count += 1
        else:
            invalid_count += 1

        rows_preview.append(
            BulkImportRowPreview(
                row_index=row_index,
                raw_data=raw_row,
                parsed_data=parsed if is_valid else None,
                is_valid=is_valid,
                errors=errors,
                warnings=warnings,
                duplicate_candidates=dup_candidates,
            )
        )

    return BulkImportPreviewResponse(
        total_rows=len(rows_preview),
        valid_count=valid_count,
        invalid_count=invalid_count,
        rows=rows_preview,
    )


def commit_bulk_import(items: list[BulkImportCommitItem], db: Session) -> BulkImportCommitResponse:
    """Commit chosen bulk import rows atomically in a single transaction (§15)."""
    created_count = 0
    merged_count = 0
    skipped_count = 0
    created_ids: list[uuid.UUID] = []

    for item in items:
        if item.action == "skip":
            skipped_count += 1
            continue

        if item.action == "merge":
            if not item.merge_target_id:
                raise ValidationError(
                    f"Merge action on row {item.row_index} requires merge_target_id"
                )
            target = (
                db.query(Person)
                .filter(Person.id == item.merge_target_id, Person.deleted_at.is_(None))
                .first()
            )
            if not target:
                raise ValidationError(f"Merge target person {item.merge_target_id} not found")

            # Merge missing information into target
            data = item.parsed_data
            if data.get("phones"):
                existing_phones = set(target.phones or [])
                for p in data["phones"]:
                    if p not in existing_phones:
                        target.phones = list(existing_phones | {p})
            if not target.occupation and data.get("occupation"):
                target.occupation = data["occupation"]
            if not target.upazila_id and data.get("upazila_id"):
                target.upazila_id = data["upazila_id"]
                target.district_id = data.get("district_id")
                target.division_id = data.get("division_id")
            if not target.birth_year and data.get("birth_year"):
                target.birth_year = data["birth_year"]

            merged_count += 1
            continue

        if item.action == "create":
            create_data = PersonCreate(
                full_name=item.parsed_data["full_name"],
                surname=item.parsed_data.get("surname"),
                gender=item.parsed_data.get("gender", "unknown"),
                phones=item.parsed_data.get("phones", []),
                occupation=item.parsed_data.get("occupation"),
                birth_year=item.parsed_data.get("birth_year"),
                address_detail=item.parsed_data.get("address_detail"),
                division_id=item.parsed_data.get("division_id"),
                district_id=item.parsed_data.get("district_id"),
                upazila_id=item.parsed_data.get("upazila_id"),
                para_village=item.parsed_data.get("para_village"),
                is_self=False,
            )
            person = create_person(create_data, db)
            created_count += 1
            created_ids.append(person.id)

    db.commit()
    return BulkImportCommitResponse(
        created_count=created_count,
        merged_count=merged_count,
        skipped_count=skipped_count,
        created_ids=created_ids,
    )
