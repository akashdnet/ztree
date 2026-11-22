import os
import time
import uuid


def uuid7() -> uuid.UUID:
    """Generate a UUIDv7 (time-ordered UUID) per RFC 9562.

    Field layout:
    - 48 bits: Unix timestamp in milliseconds
    - 4 bits: version (0111 = 7)
    - 12 bits: counter / random
    - 2 bits: variant (10)
    - 62 bits: random
    """
    nanoseconds = time.time_ns()
    timestamp_ms = nanoseconds // 1_000_000

    # 48 bits of timestamp
    time_high = (timestamp_ms >> 16) & 0xFFFFFFFF
    time_mid = timestamp_ms & 0xFFFF

    # 4 bits version (7) + 12 bits random
    rand_a = int.from_bytes(os.urandom(2), byteorder="big") & 0x0FFF
    time_hi_and_version = 0x7000 | rand_a

    # 2 bits variant (2) + 62 bits random
    rand_b = int.from_bytes(os.urandom(8), byteorder="big")
    clock_seq_hi_variant = 0x80 | ((rand_b >> 56) & 0x3F)
    clock_seq_low = (rand_b >> 48) & 0xFF
    node = rand_b & 0xFFFFFFFFFFFF

    return uuid.UUID(
        fields=(
            time_high,
            time_mid,
            time_hi_and_version,
            clock_seq_hi_variant,
            clock_seq_low,
            node,
        )
    )
