
from app.core.logging_config import logger
from datetime import date
from sqlalchemy.orm import Session

from app.enums.attandance_status import AttendanceStatus
from app.db.database import SessionLocal
from models import Organisation, Employee, Branch, Organisation, Attendance, LeaveRequest, EmployeeSalaryStructure
from uuid import UUID
from models.organisation_payroll_rule import OrganisationPayrollRule
from schemas import employee_salary_structure_schema


def get_active_organisation(
):
    db = SessionLocal()
    organisation_branch= (db.query(Branch).join(OrganisationPayrollRule).filter(
        Branch.is_active == True,
        Branch.organisation_id == OrganisationPayrollRule.organisation_id,
    ).first())
    if not organisation_branch:
        raise Exception("No active organisation found")
    return organisation_branch,db



def get_active_employees(
        organisation_id: UUID,
        branch_id: UUID,
        db : Session):


    employees = db.query(Employee.id).filter(
        Employee.organisation_id == organisation_id,
        Employee.branch_id == branch_id,
        Employee.is_active == True,
        Employee.is_deleted == False,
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
        Attendance.date >= start_date,
        Attendance.date <= end_date,
    ).count()

    logger.info(f"for {employee_id}, in organisation branch_id {branch_id} employee attendance :- {employee_present_days}")

    if not employee_present_days:
        raise Exception("No employee attendance found")

    employee_absences = db.query(Attendance).filter(
        Attendance.employee_id == employee_id,
        Attendance.organisation_id == organisation_id,
        Attendance.branches == branch_id,
        Attendance.status == AttendanceStatus.ABSENT,
        Attendance.is_deleted == False,
        Attendance.date >= start_date,
        Attendance.date <= end_date,
    ).count()
    if not employee_absences:
        raise Exception("No employee absence found")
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


    




    return None

def calculate_payroll(
        organisation: Organisation,
        employee: Employee,
    branch: Branch,):
    return None
def create_payslip(
        organisation: Organisation,
        employee: Employee,
        branch: Branch,
):
    return None

def send_payslip_email(
        organisation: Organisation,
        employee: Employee,
):
    return None
