from datetime import date, datetime
from decimal import Decimal
from uuid import UUID
import logging
import time

from celery import chord, shared_task
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.logging_config import setup_logging
from app.db.database import SessionLocal
from app.enums.attandance_status import AttendanceStatus
from app.enums.employee_status import EmployeeStatus
from app.enums.pay_roll_eums import PayrollStatus
from app.enums.salary_component_enum import SalaryComponentEnum
from app.models import (
    Attendance,
    Branch,
    Employee,
    EmployeeSalaryStructure,
    Organisation,
    PayRoll,
    PaySlip,
    SalaryComponent,
)
from app.tasks.payroll_window import (
    is_within_payroll_window,
    normalize_utc,
    schedule_rule_next_window_resume,
)

logger = logging.getLogger("celery.tasks")


@shared_task(name="app.tasks.finalize_branch_payroll")
def finalize_branch_payroll(
    branch_id: str,
    month: int,
    year: int,
    expected_employees: int | None = None,
):
    """Aggregate generated payslips and mark PROCESSED, or PENDING if paused after 6 AM."""
    db = SessionLocal()
    try:
        branch_uuid = UUID(branch_id)
        payroll = _get_or_create_payroll(
            db=db,
            branch_id=branch_uuid,
            month=month,
            year=year,
        )

        totals = (
            db.query(
                func.count(PaySlip.id),
                func.coalesce(func.sum(PaySlip.gross_salary), 0),
                func.coalesce(func.sum(PaySlip.net_salary), 0),
            )
            .filter(PaySlip.payroll_id == payroll.id)
            .one()
        )

        generated_count = int(totals[0] or 0)
        payroll.total_employees = generated_count
        payroll.total_gross_salary = Decimal(str(totals[1] or 0))
        payroll.total_net_salary = Decimal(str(totals[2] or 0))

        if expected_employees is not None and generated_count < expected_employees:
            payroll.status = PayrollStatus.PENDING
            schedule_rule_next_window_resume(db=db, branch_id=branch_uuid)
            db.commit()
            logger.info(
                "Branch payroll %s (%s/%s) paused with %s/%s payslips; scheduled resume for next 1 AM window",
                branch_id,
                month,
                year,
                generated_count,
                expected_employees,
            )
            return {
                "status": "paused_for_next_window",
                "payroll_id": str(payroll.id),
                "branch_id": branch_id,
                "month": month,
                "year": year,
                "generated_employees": generated_count,
                "expected_employees": expected_employees,
            }

        payroll.status = PayrollStatus.PROCESSED
        db.commit()

        return {
            "status": "processed",
            "payroll_id": str(payroll.id),
            "branch_id": branch_id,
            "month": month,
            "year": year,
            "total_employees": payroll.total_employees,
        }
    except Exception:
        db.rollback()
        logger.exception(f"Failed finalizing branch payroll {branch_id} ({month}/{year})")
        raise
    finally:
        db.close()


@shared_task(name="app.tasks.mark_branch_payroll_failed")
def mark_branch_payroll_failed(*_args, branch_id: str, month: int, year: int):
    """Mark branch PayRoll FAILED if a child employee payroll task raises."""
    db = SessionLocal()
    try:
        payroll = (
            db.query(PayRoll)
            .filter(
                PayRoll.organisation_branch_id == UUID(branch_id),
                PayRoll.payroll_month == month,
                PayRoll.payroll_year == year,
            )
            .first()
        )
        if payroll is not None:
            payroll.status = PayrollStatus.FAILED
            db.commit()
    except Exception:
        db.rollback()
        logger.exception(f"Failed marking branch payroll FAILED {branch_id} ({month}/{year})")
    finally:
        db.close()


@shared_task(name="app.tasks.process_organisation_payroll")
def process_organisation_payroll(
    organisation_id: str,
    branch_id: str,
    month: int | None = None,
    year: int | None = None,
    reference_utc: datetime | None = None,
    enforce_window: bool = True,
):
    now_utc = normalize_utc(reference_utc)
    in_window, now_local = is_within_payroll_window(now_utc)
    target_month = month or now_local.month
    target_year = year or now_local.year

    db = SessionLocal()
    payroll = None
    try:
        org_uuid = UUID(organisation_id)
        branch_uuid = UUID(branch_id)

        if enforce_window and not in_window:
            payroll = (
                db.query(PayRoll)
                .filter(
                    PayRoll.organisation_branch_id == branch_uuid,
                    PayRoll.payroll_month == target_month,
                    PayRoll.payroll_year == target_year,
                )
                .first()
            )
            if payroll is not None and payroll.status == PayrollStatus.PROCESSING:
                payroll.status = PayrollStatus.PENDING
            schedule_rule_next_window_resume(db=db, branch_id=branch_uuid, now_utc=now_utc)
            db.commit()
            return {
                "status": "paused_outside_window",
                "branch_id": branch_id,
                "month": target_month,
                "year": target_year,
            }

        employees = (
            db.query(Employee.id)
            .filter(
                Employee.organisation_id == org_uuid,
                Employee.organisation_branch_id == branch_uuid,
                Employee.employee_status == EmployeeStatus.ACTIVE,
            )
            .all()
        )
        employee_ids = [str(row[0]) for row in employees]
        if not employee_ids:
            payroll = (
                db.query(PayRoll)
                .filter(
                    PayRoll.organisation_branch_id == branch_uuid,
                    PayRoll.payroll_month == target_month,
                    PayRoll.payroll_year == target_year,
                )
                .first()
            )
            if payroll is not None and payroll.status == PayrollStatus.PROCESSING:
                payroll.total_employees = 0
                payroll.total_gross_salary = Decimal("0")
                payroll.total_net_salary = Decimal("0")
                payroll.status = PayrollStatus.PROCESSED
                db.commit()
            return {
                "status": "no_employees",
                "branch_id": branch_id,
            }

        # Ensure the monthly branch PayRoll row exists and is locked as PROCESSING before fan-out.
        payroll = _get_or_create_payroll(
            db=db,
            branch_id=branch_uuid,
            month=target_month,
            year=target_year,
        )
        payroll.status = PayrollStatus.PROCESSING
        db.commit()

        existing_employee_ids = {
            str(row[0])
            for row in db.query(PaySlip.employee_id)
            .filter(PaySlip.payroll_id == payroll.id)
            .all()
        }
        remaining_employee_ids = [
            emp_id for emp_id in employee_ids if emp_id not in existing_employee_ids
        ]
        if not remaining_employee_ids:
            result = finalize_branch_payroll(
                branch_id,
                target_month,
                target_year,
                len(employee_ids),
            )
            return result

        employee_tasks = [
            process_employee_payroll.s(
                employee_id,
                organisation_id,
                branch_id,
                target_month,
                target_year,
            )
            for employee_id in remaining_employee_ids
        ]

        callback = finalize_branch_payroll.si(
            branch_id,
            target_month,
            target_year,
            len(employee_ids),
        ).on_error(
            mark_branch_payroll_failed.s(
                branch_id=branch_id,
                month=target_month,
                year=target_year,
            )
        )

        result = chord(employee_tasks)(callback)
        return {
            "status": "employees_scheduled",
            "branch_id": branch_id,
            "total_employees": len(employee_ids),
            "scheduled_employees": len(remaining_employee_ids),
            "month": target_month,
            "year": target_year,
            "group_id": result.id,
        }
    except Exception:
        db.rollback()
        if payroll is not None and payroll.id is not None:
            try:
                existing = (
                    db.query(PayRoll)
                    .filter(PayRoll.id == payroll.id)
                    .first()
                )
                if existing is not None:
                    existing.status = PayrollStatus.FAILED
                    db.commit()
            except Exception:
                db.rollback()
        logger.exception(f"Organisation payroll fan-out failed for branch {branch_id}")
        raise
    finally:
        db.close()


def _get_or_create_payroll(
    db: Session,
    branch_id: UUID,
    month: int,
    year: int,
) -> PayRoll:
    payroll = (
        db.query(PayRoll)
        .filter(
            PayRoll.organisation_branch_id == branch_id,
            PayRoll.payroll_month == month,
            PayRoll.payroll_year == year,
        )
        .first()
    )
    if payroll is not None:
        return payroll

    payroll = PayRoll(
        organisation_branch_id=branch_id,
        payroll_month=month,
        payroll_year=year,
        status=PayrollStatus.DRAFT,
    )
    try:
        with db.begin_nested():
            db.add(payroll)
            db.flush()
        return payroll
    except IntegrityError:
        existing = (
            db.query(PayRoll)
            .filter(
                PayRoll.organisation_branch_id == branch_id,
                PayRoll.payroll_month == month,
                PayRoll.payroll_year == year,
            )
            .first()
        )
        if existing is None:
            raise
        return existing


@shared_task(name="app.tasks.process_employee_payroll")
def process_employee_payroll(
    employee_id: str,
    organisation_id: str,
    branch_id: str,
    month: int,
    year: int,
    reference_utc: datetime | None = None,
    enforce_window: bool = True,
):
    now_utc = normalize_utc(reference_utc)
    in_window, _ = is_within_payroll_window(now_utc)
    if enforce_window and not in_window:
        logger.info(
            "Paused payroll generation for employee %s outside 1 AM - 6 AM window",
            employee_id,
        )
        return {
            "status": "paused_outside_window",
            "employee_id": employee_id,
        }

    db = SessionLocal()
    try:
        emp_uuid = UUID(employee_id)
        org_uuid = UUID(organisation_id)
        branch_uuid = UUID(branch_id)

        attendance = get_employee_attendance(
            employee_id=emp_uuid,
            organisation_id=org_uuid,
            month=month,
            year=year,
            branch_id=branch_uuid,
            db=db,
        )

        salary = calculate_salary(
            employee_id=emp_uuid,
            branch_id=branch_uuid,
            organisation_id=org_uuid,
            employee_absences=attendance["employee_absences"],
            employee_present_days=attendance["employee_present_days"],
            db=db,
        )

        payroll = _get_or_create_payroll(
            db=db,
            branch_id=branch_uuid,
            month=month,
            year=year,
        )

        pay_slip = create_payslip(
            payroll_id=payroll.id,
            employee_id=emp_uuid,
            total_present_days=attendance["employee_present_days"],
            gross_salary=salary["total_salary"],
            total_earnings=salary["total_earnings"],
            total_deduction=salary["total_deduction"],
            net_salary=salary["net_salary"],
            total_absent=attendance["employee_absences"],
            db=db,
        )

        db.commit()
        db.refresh(pay_slip)

        return {
            "status": "success",
            "employee_id": employee_id,
            "payslip_id": str(pay_slip.id),
        }

    except Exception:
        db.rollback()
        logger.exception(f"Payroll processing failed for employee {employee_id}")
        raise

    finally:
        db.close()


def get_active_employees(
    organisation_id: UUID,
    branch_id: UUID,
    db: Session,
):
    employees = (
        db.query(Employee.id)
        .filter(
            Employee.organisation_id == organisation_id,
            Employee.organisation_branch_id == branch_id,
            Employee.employee_status == EmployeeStatus.ACTIVE,
        )
        .all()
    )

    if not employees:
        logger.error("No active employees found")
        raise Exception("No active employee found")

    logger.info(f"employees :- {employees}")
    return employees


def get_employee_attendance(
    db: Session,
    employee_id: UUID,
    organisation_id: UUID,
    month: int,
    year: int,
    branch_id: UUID,
    day: int = 1,
):
    start_date = date(year=year, month=month, day=day)
    if month == 12:
        end_date = date(year + 1, 1, 1)
    else:
        end_date = date(year, month + 1, 1)

    employee_present_days = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == employee_id,
            Attendance.organisation_id == organisation_id,
            Attendance.branches == branch_id,
            Attendance.status == AttendanceStatus.PRESENT,
            Attendance.attendance_date >= start_date,
            Attendance.attendance_date < end_date,
        )
        .count()
    )

    employee_absences = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == employee_id,
            Attendance.organisation_id == organisation_id,
            Attendance.branches == branch_id,
            Attendance.status == AttendanceStatus.ABSENT,
            Attendance.attendance_date >= start_date,
            Attendance.attendance_date < end_date,
        )
        .count()
    )

    return {
        "employee_absences": employee_absences,
        "employee_present_days": employee_present_days,
    }


def calculate_salary(
    employee_id: UUID,
    branch_id: UUID,
    organisation_id: UUID,
    employee_absences: int,
    employee_present_days: int,
    db: Session,
):
    today = date.today()
    employee_salary_structure_model = (
        db.query(EmployeeSalaryStructure)
        .join(Employee, Employee.id == EmployeeSalaryStructure.employee_id)
        .filter(
            EmployeeSalaryStructure.employee_id == employee_id,
            Employee.organisation_id == organisation_id,
            EmployeeSalaryStructure.is_active == True,
            EmployeeSalaryStructure.effective_from <= today,
            or_(
                EmployeeSalaryStructure.effective_to.is_(None),
                EmployeeSalaryStructure.effective_to >= today,
            ),
        )
        .first()
    )

    if not employee_salary_structure_model:
        raise Exception("No employee salary structure found")

    deductions = (
        db.query(SalaryComponent)
        .filter(
            SalaryComponent.employee_id == employee_id,
            SalaryComponent.employee_structure_id == employee_salary_structure_model.id,
            SalaryComponent.component_type == SalaryComponentEnum.DEDUCTION,
            SalaryComponent.is_active == True,
        )
        .all()
    )
    deduction_amount = sum(
        (Decimal(str(x.amount or 0)) for x in deductions),
        Decimal("0.00"),
    )

    bonuses = (
        db.query(SalaryComponent)
        .filter(
            SalaryComponent.employee_id == employee_id,
            SalaryComponent.employee_structure_id == employee_salary_structure_model.id,
            SalaryComponent.component_type == SalaryComponentEnum.EARRING,
            SalaryComponent.is_active == True,
        )
        .all()
    )
    bonus_amount = sum(
        (Decimal(str(x.amount or 0)) for x in bonuses),
        Decimal("0.00"),
    )

    base_total = (
        Decimal(str(employee_salary_structure_model.basic_salary or 0))
        + Decimal(str(employee_salary_structure_model.hra or 0))
        + Decimal(str(employee_salary_structure_model.conveyance or 0))
    )
    total_salary = (base_total + bonus_amount).quantize(Decimal("0.01"))

    daily_rate = total_salary / Decimal("30")
    lop_deduction = (daily_rate * Decimal(employee_absences)).quantize(Decimal("0.01"))
    total_deduction = (deduction_amount + lop_deduction).quantize(Decimal("0.01"))
    net_salary = max(
        Decimal("0.00"),
        (total_salary - total_deduction).quantize(Decimal("0.01")),
    )

    return {
        "employee_absences": employee_absences,
        "employee_present_days": employee_present_days,
        "total_salary": float(total_salary),
        "total_earnings": float(total_salary),
        "total_deduction": total_deduction,
        "net_salary": float(net_salary),
    }


def calculate_payroll(
    organisation: Organisation,
    employee: Employee,
    branch: Branch,
):
    return None


def create_payslip(
    payroll_id: UUID,
    employee_id: UUID,
    total_present_days: int,
    gross_salary: float,
    total_deduction: Decimal | float,
    net_salary: float,
    total_absent: int,
    db: Session,
    total_earnings: float | None = None,
):
    earnings_value = gross_salary if total_earnings is None else total_earnings
    deduction_decimal = Decimal(str(total_deduction)).quantize(Decimal("0.01"))

    existing = (
        db.query(PaySlip)
        .filter(
            PaySlip.payroll_id == payroll_id,
            PaySlip.employee_id == employee_id,
        )
        .first()
    )
    if existing is not None:
        existing.total_working_days = total_present_days
        existing.paid_days = total_present_days
        existing.lop_days = total_absent
        existing.gross_salary = gross_salary
        existing.total_earnings = earnings_value
        existing.total_deductions = deduction_decimal
        existing.net_salary = net_salary
        db.add(existing)
        db.flush()
        return existing

    pay_slip_model = PaySlip(
        payroll_id=payroll_id,
        employee_id=employee_id,
        total_working_days=total_present_days,
        paid_days=total_present_days,
        lop_days=total_absent,
        gross_salary=gross_salary,
        total_earnings=earnings_value,
        total_deductions=deduction_decimal,
        net_salary=net_salary,
    )
    db.add(pay_slip_model)
    db.flush()
    return pay_slip_model


def send_payslip_email(
    organisation: Organisation,
    employee: Employee,
):
    return None
