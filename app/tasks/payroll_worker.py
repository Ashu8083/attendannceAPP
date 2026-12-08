from celery import shared_task,group

from app.core.logging_config import logger
from datetime import date
from sqlalchemy.orm import Session


from app.enums.attandance_status import AttendanceStatus
from app.enums.employee_status import EmployeeStatus
from app.enums.salary_component_enum import SalaryComponentEnum
from app.db.database import SessionLocal
from app.models import Organisation, Employee, Branch, Organisation, Attendance, LeaveRequest, EmployeeSalaryStructure,SalaryComponent
from app.models.organisation_payroll_rule import OrganisationPayrollRule

from uuid import UUID

from app.models import PaySlip




# def get_active_organisation(
# ):
#     db = SessionLocal()
#     organisation_branch= (db.query(Branch).join(OrganisationPayrollRule).filter(
#         Branch.is_active == True,
#         Branch.organisation_id == OrganisationPayrollRule.organisation_id,
#     ).first())
#     if not organisation_branch:
#         raise Exception("No active organisation found")
#     return organisation_branch,db



@shared_task(name="app.tasks.process_organisation_payroll")
def process_organisation_payroll(
    organisation_id: str,
    branch_id: str
):

    db = SessionLocal()
    try:
        employees = (
            db.query(Employee.id)
            .filter(
                Employee.organisation_id == organisation_id,
                Employee.organisation_branch_id == branch_id,
                Employee.employee_status == EmployeeStatus.ACTIVE,
            )
            .all()
        )
        employee_ids = [str(row[0]) for row in employees]
        if not employee_ids:
            return {
                "status": "no_employees",
                "branch_id": branch_id
            }

        # Create one task signature per employee
        employee_tasks = group(
            process_employee_payroll.s(
                employee_id,
                organisation_id,
                branch_id
            )
            for employee_id in employee_ids
        )

        # Execute employee tasks in parallel
        result = employee_tasks.apply_async()
        return {
            "status": "employees_scheduled",
            "branch_id": branch_id,
            "total_employees": len(employee_ids),
            "group_id": result.id
        }
    finally:
        db.close()

@shared_task(name="app.tasks.process_employee_payroll")
def process_employee_payroll(
    employee_id: str,
    organisation_id: str,
    branch_id: str,
    month: int,
    year: int
):

    db = SessionLocal()

    try:
        attendance = get_employee_attendance(
            employee_id=UUID(employee_id),
            organisation_id=UUID(organisation_id),
            month=month,
            year=year,
            branch_id=UUID(branch_id),
            db=db
        )

        salary = calculate_salary(
            employee_id=UUID(employee_id),
            branch_id=UUID(branch_id),
            organisation_id=UUID(organisation_id),
            employee_absences=attendance["employee_absences"],
            employee_present_days=attendance["employee_present_days"],
            db=db
        )

        pay_slip = create_payslip(
            employee_id=UUID(employee_id),
            total_present_days=attendance["employee_present_days"],
            gross_salary=salary["total_salary"],
            total_deduction=salary["total_deduction"],
            net_salary=salary["net_salary"],
            total_absent=attendance["employee_absences"],
            db=db
        )

        db.commit()

        return {
            "status": "success",
            "employee_id": employee_id,
            "payslip_id": str(pay_slip.id)
        }

    except Exception:
        db.rollback()
        logger.exception(
            f"Payroll processing failed for employee {employee_id}"
        )
        raise

    finally:
        db.close()


def get_active_employees(
        organisation_id: UUID,
        branch_id: UUID,
        db : Session):


    employees = db.query(Employee.id).filter(
        Employee.organisation_id == organisation_id,
        Employee.organisation_branch_id == branch_id,
        Employee.employee_status == EmployeeStatus.ACTIVE,
    ).all()

    if not employees:
        logger.error("No active employees found")
        raise Exception("No active employee found")

    logger.info(f"employees :- {employees}")
    return employees


def get_employee_attendance(
        db : Session,
        employee_id: UUID,
        organisation_id: UUID,
        day: int,
        month : int,
        year : int,
        branch_id: UUID,
):

    start_date = date(year=year, month=month, day=day)
    if month == 12:
        end_date = date(year + 1, 1, day)
    else:
        end_date = date(year, month + 1, day)

    employee_present_days = db.query(Attendance).filter(
        Attendance.employee_id == employee_id,
        Attendance.organisation_id == organisation_id,
        Attendance.branches == branch_id,
        Attendance.status == AttendanceStatus.PRESENT,
        Attendance.attendance_date >= start_date,
        Attendance.attendance_date <= end_date,
    ).count()

    logger.info(f"for {employee_id}, in organisation branch_id {branch_id} employee attendance :- {employee_present_days}")

    if not employee_present_days:
        logger.info("No employee attendance found")

    employee_absences = db.query(Attendance).filter(
        Attendance.employee_id == employee_id,
        Attendance.organisation_id == organisation_id,
        Attendance.branches == branch_id,
        Attendance.status == AttendanceStatus.ABSENT,
        Attendance.attendance_date >= start_date,
        Attendance.attendance_date <= end_date,
    ).count()
    if not employee_absences:
        logger.info("No employee absence found")
    logger.info(f"employee attendance :- {employee_absences}")

    # employee_leave = db.query(Attendance).filter(
    #     Attendance.employee_id == employee_id,
    #     Attendance.organisation_id == organisation_id,
    #     Attendance.branches == branch_id,
    #     Attendance.status == AttendanceStatus.LEAVE,
    #     Attendance.is_deleted == False,
    #     Attendance.date >= start_date,
    #     Attendance.date <= end_date,
    # ).count()

    # employee_leave = db.query(LeaveRequest).filter(
    #     LeaveRequest.employee_id == employee_id,
    #     LeaveRequest.date >= start_date,
    #     LeaveRequest.date <= end_date,
    # )
    #
    # if not employee_leave:
    #     logger.info(f"employee attendance :- {employee_leave}")



    return {
        "employee_absences": employee_absences,
        "employee_present_days": employee_present_days,
    }


def calculate_salary(
        employee_id: UUID ,
        branch_id: UUID,
        organisation_id: UUID,
        employee_absences: int,
        employee_present_days: int,
        db : Session,
        ) :

    employee_salary_structure_model = db.query(EmployeeSalaryStructure).filter(
        EmployeeSalaryStructure.employee_id == employee_id,
        EmployeeSalaryStructure.organisation_id == organisation_id,
        EmployeeSalaryStructure.is_active == True ,
        EmployeeSalaryStructure.effective_to <= date.today(),
    ).first()

    if not employee_salary_structure_model:
        raise Exception("No employee salary structure found")

    deduction = db.query(SalaryComponent).filter(
        SalaryComponent.employee_id == employee_id,
        SalaryComponent.employee_structure_id == employee_salary_structure_model.id,
        SalaryComponent.component_type == SalaryComponentEnum.DEDUCTION,
    ).all()

    if not deduction:
        logger.info("employee deduction not found")

    deduction_amount = 0
    deduction_amount = sum(x.amount for x in deduction)


    bonus  = db.query(SalaryComponent).filter(
        SalaryComponent.employee_id == employee_id,
        SalaryComponent.employee_structure_id == employee_salary_structure_model.id,
        SalaryComponent.component_type == SalaryComponentEnum.EARRING,
        SalaryComponent.is_active == True).all()

    if not bonus:
        logger.info("employee bonus not found")

    bonus_amount = 0
    bonus_amount = sum(x.amount for x in bonus)

    total_salary = (
        employee_salary_structure_model.basic_salary
        + employee_salary_structure_model.hra
        + employee_salary_structure_model.conveyance
        + bonus_amount
    )

    net_salary = total_salary - deduction_amount
    # lop_deduction = (net_salary / Decimal("30")) * De

    net_salary =  net_salary- ((net_salary / 30) * employee_present_days)

    return {
        "employee_absences": employee_absences,
        "employee_present_days": employee_present_days,
        "total_salary": total_salary,
        "net_salary": net_salary,
    }


    return None

def calculate_payroll(
        organisation: Organisation,
        employee: Employee,
    branch: Branch,):
    return None
def create_payslip(
        employee_id: UUID,
        total_present_days: int,
        gross_salary: float,
        total_deduction: float,
        net_salary: float,
        total_absent: int,
        db: Session,
):


        pay_slip_model = PaySlip(
            employee_id = employee_id,
            total_working_days = total_present_days,
            paid_days = 0 ,
            lop_days = total_absent,
            gross_salary = gross_salary,
            total_earning = 0,
            total_deduction = total_deduction,
            net_salary = net_salary
        )

        db.add(pay_slip_model)
        db.commit()
        db.refresh(pay_slip_model)

        return pay_slip_model

def send_payslip_email(
        organisation: Organisation,
        employee: Employee,
):
    return None
