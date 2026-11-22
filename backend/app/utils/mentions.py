import re
import uuid

# Pattern: @[Display Name](p:UUID)
MENTION_REGEX = re.compile(
    r"@\[([^\]]+)\]\(p:([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\)"
)


def extract_mentions(body: str) -> list[uuid.UUID]:
    """Extract list of referenced person UUIDs from note body (§8.4).

    De-duplicates while preserving order.
    """
    if not body:
        return []

    seen = set()
    result = []
    for match in MENTION_REGEX.finditer(body):
        raw_uuid = match.group(2)
        try:
            parsed = uuid.UUID(raw_uuid)
            if parsed not in seen:
                seen.add(parsed)
                result.append(parsed)
        except ValueError:
            continue
    return result


def to_plain(body: str) -> str:
    """Convert mention tokens @[Name](p:UUID) into plain @Name text (§8.4)."""
    if not body:
        return ""
    return MENTION_REGEX.sub(r"@\1", body)


def rewrite_mentions(body: str, id_map: dict[uuid.UUID, uuid.UUID]) -> str:
    """Rewrite target person UUIDs in note body (used for merging profiles)."""
    if not body or not id_map:
        return body

    str_map = {str(src_id).lower(): str(dst_id) for src_id, dst_id in id_map.items()}

    def replace_match(m: re.Match) -> str:
        name = m.group(1)
        uid_str = m.group(2).lower()
        new_uid = str_map.get(uid_str, uid_str)
        return f"@[{name}](p:{new_uid})"

    return MENTION_REGEX.sub(replace_match, body)
