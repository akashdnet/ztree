from sqlalchemy import Boolean, CheckConstraint, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class RelationType(Base):
    """Reference relation types catalog (§5.1, §6.1)."""

    __tablename__ = "relation_types"
    __table_args__ = (
        CheckConstraint(
            "category IN ('family', 'social', 'power', 'business', 'conflict')",
            name="check_relation_category",
        ),
        CheckConstraint(
            "family_kind IS NULL OR family_kind IN ('blood', 'marital')",
            name="check_relation_family_kind",
        ),
        CheckConstraint(
            "sign IN (1, -1)",
            name="check_relation_sign",
        ),
    )

    code: Mapped[str] = mapped_column(String(50), primary_key=True)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    label_bn: Mapped[str] = mapped_column(String(100), nullable=False)
    label_en: Mapped[str] = mapped_column(String(100), nullable=False)
    inverse_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_symmetric: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    family_kind: Mapped[str | None] = mapped_column(String(20), nullable=True)
    sign: Mapped[int] = mapped_column(SmallInteger, default=1, nullable=False)
