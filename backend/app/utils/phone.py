import re

from app.utils.bn_text import normalize

# BD mobile regex: +8801 followed by 3-9 and 8 more digits (§7.3)
BD_MOBILE_REGEX = re.compile(r"^\+8801[3-9]\d{8}$")


def normalize_phone(raw_phone: str) -> str:
    """Normalize a phone number according to §7.3.

    1. Convert Bengali digits to ASCII.
    2. Strip spaces, dashes, dots, parentheses.
    3. Format BD numbers:
       - 01XXXXXXXXX -> +8801XXXXXXXXX
       - 8801XXXXXXXXX -> +8801XXXXXXXXX
       - 008801XXXXXXXXX -> +8801XXXXXXXXX
    4. Other numbers (landline/international): keep cleaned digits with leading '+'.
    """
    if not raw_phone:
        return ""

    # Convert Bengali digits
    cleaned = normalize(raw_phone)

    # Check for leading '+'
    has_plus = cleaned.strip().startswith("+")

    # Remove all characters except digits
    digits_only = re.sub(r"\D", "", cleaned)

    if not digits_only:
        return ""

    # Check BD mobile formats:
    # 1. 008801...
    if digits_only.startswith("008801") and len(digits_only) == 15:
        return f"+{digits_only[2:]}"

    # 2. 8801...
    if digits_only.startswith("8801") and len(digits_only) == 13:
        return f"+{digits_only}"

    # 3. 01... (11 digits: 013 - 019)
    if digits_only.startswith("01") and len(digits_only) == 11:
        return f"+88{digits_only}"

    # 4. If leading '+' was present originally or international prefix
    if has_plus:
        return f"+{digits_only}"

    return digits_only


def is_valid_bd_mobile(phone: str) -> bool:
    """Check if normalized phone number is a valid Bangladeshi mobile number (§7.3)."""
    return bool(BD_MOBILE_REGEX.match(phone))


def normalize_phones(phones: list[str] | None) -> list[str]:
    """Normalize a list of phone numbers, dropping empties and de-duplicating preserving order."""
    if not phones:
        return []

    seen = set()
    result = []
    for p in phones:
        norm = normalize_phone(p)
        if norm and norm not in seen:
            seen.add(norm)
            result.append(norm)
    return result
