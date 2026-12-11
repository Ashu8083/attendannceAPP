from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.redis_config.redis_config import face_embedding_cache
from app.repo.AuthRepo import AuthRepo
from app.repo.RolePermissionRepo.organisation_role_permission import (
    OrganisationLevelRolePermissionsRepo,
)
from app.repo.RolePermissionRepo.role_repo import RolePermissionRepo
from app.repo.RolePermissionRepo.system_role_permission_repo import SystemRoleRepo
from app.repo.attendance_evidance_repo import AttendanceEvidenceRepo
from app.repo.attendance_record_repo import AttendanceRepo
from app.repo.branch_repo import BranchRepo
from app.repo.department_repo import DepartmentRepo
from app.repo.employee_document_repo import EmployeeDocumentRepo
from app.repo.employee_face_repo import EmployeeFaceRepo
from app.repo.employee_repo import EmployeeRepo
from app.repo.leave_repo import LeaveRepo
from app.repo.organisation_calender_repo import OrganisationCalendarRepo
from app.repo.organisation_repo import OrganisationRepo
from app.repo.subscription_repo import SubscriptionRepo
from app.repo.team_repo import TeamRepo
from app.repo.token_repo import TokenRepo
from app.repo.user_device_repo import UserDeviceDetailRepo
from app.repo.user_repo import UserRepo
from app.service.TeamService import TeamService
from app.service.attendance_service import AttendanceService
from app.service.auth_service import AuthService
from app.service.branch_service import BranchService
from app.service.department_service import DepartmentService
from app.service.employee_document_service import EmployeeDocumentService
from app.service.employee_face_service import EmployeeFaceService
from app.service.employee_services import EmployeeService
from app.service.leave_service import LeaveService
from app.service.organisation_calender import OrganisationCalendarService
from app.service.organisation_service import OrganisationService
from app.service.role_services.defult_role_permission import DefaultRolePermissionService
from app.service.role_services.organisation_role_permission_service import (
    OrganisationRolePermissionService,
)
from app.service.role_services.permission_service import RoleService
from app.service.role_services.system_role_permission_service import SystemRoleService
from app.service.user_device_service import UserDeviceAndTokenService
from app.service.user_service import UserService
from app.utils.loacl_storage_implementation import LocalFileService


def get_organaistion_service(db: AsyncSession = Depends(get_db)):
    repo = OrganisationRepo(db)
    organaistion_deful_role = DefaultRolePermissionService(db)
    subscription_repo = SubscriptionRepo(db)
    return OrganisationService(repo, organaistion_deful_role, subscription_repo)


def get_user_service(db: AsyncSession = Depends(get_db)):
    user_repo = UserRepo(db)
    organisation_repo = OrganisationRepo(db)
    system_role_repo = SystemRoleRepo(db)
    return UserService(user_repo, organisation_repo, system_role_repo, db=db)


def get_employee_service(db: AsyncSession = Depends(get_db)):
    employee_repo = EmployeeRepo(db)
    user_repo = UserRepo(db)
    organisation_repo = OrganisationRepo(db)
    organisation_role_repo = OrganisationLevelRolePermissionsRepo(db)
    department_repo = DepartmentRepo(db)
    fileService = LocalFileService("uploads")
    return EmployeeService(
        employee_repo=employee_repo,
        user_repo=user_repo,
        organisation_repo=organisation_repo,
        db=db,
        organisation_role_repo=organisation_role_repo,
        department_repo=department_repo,
        fileService=fileService,
    )


def get_attendance_service(db: AsyncSession = Depends(get_db)):
    file_serviece = LocalFileService("uploads")
    attendance_evidance_repo = AttendanceEvidenceRepo(db)
    attendance_repo = AttendanceRepo(db)
    employee_repo = EmployeeRepo(db)
    employee_face_repo = EmployeeFaceRepo(db)
    return AttendanceService(
        db=db,
        attendance_record_repo=attendance_repo,
        employee_repo=employee_repo,
        employee_face_repo=employee_face_repo,
        file_service=file_serviece,
        attendance_evidence_repo=attendance_evidance_repo,
        face_cache=face_embedding_cache,
    )


def get_department_service(db: AsyncSession = Depends(get_db)):
    department_repo = DepartmentRepo(db)
    return DepartmentService(department_repo)


def get_auth_service(db: AsyncSession = Depends(get_db)):
    auth_repo = AuthRepo(db)
    user_repo = UserRepo(db)
    user_device_repo = UserDeviceDetailRepo(db)
    token_repo = TokenRepo(db)
    organisation_role = OrganisationLevelRolePermissionsRepo(db)
    system_role = SystemRoleRepo(db)
    user_device_and_token_service = UserDeviceAndTokenService(
        token_repo=token_repo,
        user_device_repo=user_device_repo,
    )
    return AuthService(
        db=db,
        auth_repo=auth_repo,
        user_repo=user_repo,
        system_role_repo=system_role,
        org_role_repo=organisation_role,
        user_device_and_token_service=user_device_and_token_service,
        token_repo=token_repo,
        user_device_repo=user_device_repo,
    )


def get_leave_service(db: AsyncSession = Depends(get_db)):
    leave_repo = LeaveRepo(db)
    employee_repo = EmployeeRepo(db)
    return LeaveService(leave_repo=leave_repo, employee_repo=employee_repo)


def get_role_system_role_service(db: AsyncSession = Depends(get_db)):
    system_role_repo = SystemRoleRepo(db)
    user_repo = UserRepo(db)
    return SystemRoleService(system_role_repo, user_repo)


def get_organisation_role_service(db: AsyncSession = Depends(get_db)):
    org_role_repo = OrganisationLevelRolePermissionsRepo(db)
    return OrganisationRolePermissionService(org_role_repo)


def get_permission_service(db: AsyncSession = Depends(get_db)):
    permission_repo = RolePermissionRepo(db)
    return RoleService(permission_repo)


def get_employee_face_service(db: AsyncSession = Depends(get_db)):
    employee_repo = EmployeeRepo(db)
    employee_face_repo = EmployeeFaceRepo(db)
    return EmployeeFaceService(
        db=db,
        employee_repo=employee_repo,
        employee_face_repo=employee_face_repo,
        face_cache=face_embedding_cache,
    )


def get_user_device_token_service(db: AsyncSession = Depends(get_db)):
    user_device_repo = UserDeviceDetailRepo(db)
    token_repo = TokenRepo(db)
    return UserDeviceAndTokenService(user_device_repo, token_repo)


def get_organisation_calendar_service(db: AsyncSession = Depends(get_db)):
    organisation_calendar_repo = OrganisationCalendarRepo(db)
    return OrganisationCalendarService(db, organisation_calendar_repo)


def get_team_service(db: AsyncSession = Depends(get_db)):
    team_repo = TeamRepo(db)
    return TeamService(team_repo, db)


def get_branch_service(db: AsyncSession = Depends(get_db)) -> BranchService:
    branch_repo = BranchRepo(db)
    organisation_repo = OrganisationRepo(db)
    return BranchService(branch_repo=branch_repo, organisation_repo=organisation_repo)


def get_employee_document_service(
    db: AsyncSession = Depends(get_db),
) -> EmployeeDocumentService:
    document_repo = EmployeeDocumentRepo(db)
    employee_repo = EmployeeRepo(db)
    file_service = LocalFileService("uploads")
    return EmployeeDocumentService(
        document_repo=document_repo,
        employee_repo=employee_repo,
        file_service=file_service,
    )
