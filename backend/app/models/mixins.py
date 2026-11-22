import uuid
from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.utils.uuid7 import uuid7


class SyncMixin:
    """Universal entity convention mixin (§3.2).

    All synced entities share:
    - id: UUID PK (UUIDv7 client- or server-generated)
    - created_at: timestamptz (UTC)
    - updated_at: timestamptz (UTC, LWW sync basis)
    - deleted_at: timestamptz null (soft delete)
    - sync_seq: bigint (monotonically assigned by trigger from sync_seq_global)
    """

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid7,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    sync_seq: Mapped[int] = mapped_column(
        BigInteger,
        server_default=text("nextval('sync_seq_global')"),
        index=True,
        nullable=False,
    )
