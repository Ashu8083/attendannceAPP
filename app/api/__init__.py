from app.api.auth_api import auth_router
from app.api.employee_document_api import employee_document_router
from app.api.organisation_admin_api.attendance_relate_api import attendance_manager
from app.api.organisation_admin_api.branch_api import branch_router
from app.api.organisation_admin_api.department_api import department_router
from app.api.organisation_admin_api.employee_api import employee_router
from app.api.organisation_admin_api.leave_request_api import leave_manage_router
from app.api.organisation_admin_api.organisation_role_management import (
    role_management_router,
)
from app.api.organisation_admin_api.shift_api import router as shift_router
from app.api.organisation_calendar_api import router as calendar_router
from app.api.organisation_user_api.attendance_api import attendance_router
from app.api.organisation_user_api.employee_self_api import employee_self_router
from app.api.organisation_user_api.leave_related_api import leave_request_router
from app.api.role_permission_apis.role_permission_api import permission_router
from app.api.system_admin_api.employee_API import damage_router
from app.api.system_admin_api.organigastion_api import organisation_router
from app.api.system_admin_api.organisation_admin_manager import admin_employee_route
from app.api.system_admin_api.system_role_permission_api import system_role_router
from app.api.system_admin_api.user_api import user_router
from app.api.team_api import team_router

all_router = [
    organisation_router,
    user_router,
    team_router,
    employee_router,
    employee_document_router,
    attendance_router,
    role_management_router,
    system_role_router,
    department_router,
    branch_router,
    shift_router,
    calendar_router,
    auth_router,
    attendance_manager,
    employee_self_router,
    leave_request_router,
    leave_manage_router,
    admin_employee_route,
    damage_router,
    permission_router,
]


