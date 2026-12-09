
import uuid
from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.db.timestamp import TimestampMixin


class EmployeeFaceModel(Base, TimestampMixin):
    __tablename__ = "employee_face"
    __table_args__ = (
        Index("idx_employee_face_id", "employee_id", "id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("employees.id"),
    )
    embedding: Mapped[list[float]] = mapped_column(
        JSONB,
        nullable=False,
    )
    employee = relationship("Employee",
                            back_populates="employee_face",
                          )
