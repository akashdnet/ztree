import uuid

from app.core.errors import NotFoundError, format_error_response
from app.core.pagination import decode_cursor, encode_cursor


def test_cursor_encode_decode():
    item_id = str(uuid.uuid4())
    sort_value = "2026-11-22T10:00:00Z"
    cursor = encode_cursor(sort_value, item_id)
    assert isinstance(cursor, str)
    assert len(cursor) > 0

    k, decoded_id = decode_cursor(cursor)
    assert k == sort_value
    assert decoded_id == item_id


def test_custom_app_exceptions():
    exc = NotFoundError("Person not found", details={"id": "123"})
    assert exc.status_code == 404
    assert exc.code == "not_found"
    assert exc.message == "Person not found"
    assert exc.details == {"id": "123"}

    response = format_error_response(exc.status_code, exc.code, exc.message, exc.details)
    assert response.status_code == 404
