import time
import uuid

from app.utils.mentions import extract_mentions, rewrite_mentions, to_plain
from app.utils.uuid7 import uuid7


def test_uuid7_monotonic_and_format():
    u1 = uuid7()
    time.sleep(0.002)
    u2 = uuid7()

    assert u1.version == 7
    assert u2.version == 7
    # RFC 9562 UUIDv7 ordering
    assert u1 < u2
    assert isinstance(u1, uuid.UUID)


def test_mentions_extraction_and_plain():
    u1 = uuid.uuid4()
    u2 = uuid.uuid4()
    body = f"মিটিং উইথ @[করিম মিয়া](p:{u1}) এবং @[রহিম সাহেব](p:{u2}) আর আবার @[করিম মিয়া](p:{u1})."

    extracted = extract_mentions(body)
    assert extracted == [u1, u2]  # De-duplicated, preserving first order

    plain = to_plain(body)
    assert plain == "মিটিং উইথ @করিম মিয়া এবং @রহিম সাহেব আর আবার @করিম মিয়া."


def test_mentions_rewrite():
    old_id = uuid.uuid4()
    new_id = uuid.uuid4()
    body = f"আলোচনা হলো @[করিম](p:{old_id}) এর সাথে।"

    rewritten = rewrite_mentions(body, {old_id: new_id})
    assert rewritten == f"আলোচনা হলো @[করিম](p:{new_id}) এর সাথে।"

