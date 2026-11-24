from models import Organisation, Employee, Branch
from uuid import UUID

def get_active_organisation(
        organisation_id: int,
):
    return None

def get_active_employee(
        employee_id: UUID,organisation_id: UUID,branch_id: UUID, ):
    return None

def get_employee_attendance(
        employee_id: UUID,
        organisation_id: UUID,
        branch_id: UUID,
):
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
