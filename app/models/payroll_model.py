import uuid
from datetime import date

from sqlalchemy import ForeignKey, UUID, Date, Integer, Double, UniqueConstraint,Index
from sqlalchemy import  Enum as SqlEnum
from sqlalchemy.orm import relationship , Mapped , mapped_column

from app.db.database import Base
from app.db.timestamp import  TimestampMixin
from app.enums.pay_roll_eums import PayrollStatus



class PayRoll(Base,TimestampMixin):
    __tablename__ = 'payroll'

    __table_args__ = (
        Index("organisation_branch_idx", "organisation_branch_id"),
        Index("payroll_month_idx", "payroll_month"),
        UniqueConstraint(
            "organisation_branch_id",
            "payroll_month",
            "payroll_year",
        )
    )

    id: Mapped[uuid.UUID]= mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    organisation_branch_id : Mapped[uuid.UUID]= mapped_column(
        UUID(as_uuid=True),
        ForeignKey("branches.id"),
    )
    payroll_month:Mapped[int]= mapped_column(
        Integer,
        column_name="payroll_month",
    )

    payroll_year:Mapped[int]= mapped_column(
        Integer,
        column_name="payroll_year",
    )

    status : Mapped[PayrollStatus] = mapped_column(
        SqlEnum(PayrollStatus),
        column_name="status",
        default=PayrollStatus.DRAFT,
    )

    total_employees : Mapped[ int] = mapped_column(
        Integer,
        column_name="total_employees",
        nullable=True,
        default=0,
    )

    total_gross_salary : Mapped[float] = mapped_column(
        Double,
        column_name = "total_gross_salary",
        default=0.0,
    )
    total_net_salary : Mapped[float] = mapped_column(
        Double,
        default= 0.0,
        column_name="total_net_salary",
    )
    approval_date : Mapped[date] = mapped_column(
        Date,
        column_name="approval_date",
        nullable=True,
    )
    approved_by : Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id"),
        nullable=True,
    )












