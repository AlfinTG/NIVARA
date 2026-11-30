import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)
    district_scope: Mapped[str | None] = mapped_column(String, nullable=True)
    department_scope: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("departments.id"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "role IN ('officer', 'supervisor', 'admin')",
            name="ck_users_role",
        ),
        CheckConstraint(
            "(role = 'officer' AND district_scope IS NOT NULL AND department_scope IS NULL) OR "
            "(role = 'supervisor' AND department_scope IS NOT NULL AND district_scope IS NULL) OR "
            "(role = 'admin' AND district_scope IS NULL AND department_scope IS NULL)",
            name="ck_users_role_scope",
        ),
    )
