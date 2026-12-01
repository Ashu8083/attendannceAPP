# Runamarga HRMS — Missing Implementations, Unfinished Work & Codebase Gap Audit

> **Purpose**: Actionable engineering audit of all unimplemented modules, stubbed endpoints/methods, broken wiring, schema/model mismatches, and technical debt identified in `attendance-app`.

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Missing Modules & Empty Placeholder Files](#2-missing-modules--empty-placeholder-files)
3. [Unmounted Routers & Stubbed Endpoints](#3-unmounted-routers--stubbed-endpoints)
4. [Critical Runtime Bugs & Broken Wiring (P0)](#4-critical-runtime-bugs--broken-wiring-p0)
5. [Domain & Module Defects (P1)](#5-domain--module-defects-p1)
6. [Background Tasks, Payroll Models, Redis & Email Gaps (P1/P2)](#6-background-tasks-payroll-models-redis--email-gaps-p1p2)
7. [Configuration, Security Hygiene & Testing Gaps](#7-configuration-security-hygiene--testing-gaps)
8. [Recommended Remediation Roadmap](#8-recommended-remediation-roadmap)

---

## 1. Executive Summary

While the core authentication (OTP + JWT), attendance check-in/out (face recognition + geofencing), and basic employee/department/role structures are partially implemented, significant portions of the backend are either **unimplemented**, **unmounted**, or **broken due to attribute/model mismatches**.

| Category | Count / Scope | Impact |
| :--- | :--- | :--- |
| **Unimplemented Feature Modules** | 4 major modules (Branches, Payroll/Payslips, Subscriptions, Employee Documents) | Features exist in DB models/schemas only; no API routes |
| **Unmounted Routers** | 2 routers (`shift_api.py`, `organisation_calendar.api.py`) | Implemented endpoints unreachable at runtime |
| **Empty (0-byte) Implementation Files** | 9 non-`__init__.py` files | Planned utilities/services/routers with zero code |
| **Stubbed Endpoints & Methods** | 25+ API/service/repo methods | Return `None`, empty model instances, or `pass` |
| **P0 Runtime Blockers** | RBAC `PermissionChecker`, DI factories, `UserRepo`, `OrgRoleRepo`, `Leave`, `JWT` | Crashes (`AttributeError`, `TypeError`, `500`) on active endpoints |

---

## 2. Missing Modules & Empty Placeholder Files

### 2.1 Unimplemented Feature Modules

| Module | Existing Assets | Missing Work |
| :--- | :--- | :--- |
| **Subscriptions Management** | `Subscription` model (`app/models/subcription_model.py`), `subscription_schema.py`, enums | `app/api/system_admin_api/subscription_manager_api.py` is **0 bytes**; all 8 methods in `app/repo/subscription_repo.py` (`create_subscription`, `update_organisation_subscription`, `suspend_organisation_subscription`, `expire_organisation_subscription`, `get_subscribe`, etc.) are empty `return` stubs; `update_organisation_subscription` in `organigastion_api.py` & `organisation_service.py` returns `None`. |
| **Payroll, Salary & Payslips** | `PayRoll`, `PaySlip`, `EmployeeSalaryStructure`, `SalaryComponent`, `OrganisationPayrollRule`, `OrganisationPayrollLogs` models & schemas; `PayrollRepo`, `PayslipRepo`, `EmployeeSalaryRepo`; `PayRollService`, `EmployeeSalaryService` | **No API routers** exist; `app/service/payroll_services/payslip_service.py` is **0 bytes**; `SalaryCalculationService` (`app/service/payroll_services/salary_calculation.py`) contains only `pass`/`return`; Celery worker `app/tasks/payroll_worker.py` has stubbed `calculate_payroll` and `send_payslip_email` returning `None`. |
| **Branches & Multi-Location Geofencing** | `Branch` model (`app/models/branches.py`), `branch_schema.py`, `branch_repo.py` | **No service or API router** exists. `AttendanceService` still checks geofencing against `employee.organisation` coordinates rather than `employee.branch`. `BranchRepo.get_branch_by_filter` returns `query.all` (uncalled method reference). |
| **Employee Documents** | `EmployeeDocuments` model (`app/models/employee_documents_model.py`), `CreateEmployeeDocument` / `CreateEmployeeDocumentResponse` schemas | **No repository, service, or file-upload/download API routes** exist for Aadhaar, PAN, photo, or resume documents. |

### 2.2 Empty (0-Byte) Non-Package Files

| File Path | Intended Purpose |
| :--- | :--- |
| `app/api/system_admin_api/subscription_manager_api.py` | System Admin subscription management API router |
| `app/service/payroll_services/payslip_service.py` | Payslip generation / PDF export business logic |
| `app/dependancy/permission_check_dependency.py` | Permission-checking FastAPI dependency |
| `app/email_service/background.py` | Background email worker helpers |
| `app/email_service/utils.py` | Email utility helpers |
| `app/exceptions/sql_exception.py` | SQLAlchemy exception wrapper/handlers |
| `app/schemas/commonResponse.py` | Shared response schema definitions |
| `app/security/dependency.py` | Security dependencies |
| `app/security/password.py` | Password hashing/verification helpers |
| `app/tasks/email_system.py` | Celery async email tasks |

---

## 3. Unmounted Routers & Stubbed Endpoints

### 3.1 Implemented Routers Not Registered in `all_router` (`app/api/__init__.py`)
- **Shifts** (`app/api/organisation_admin_api/shift_api.py`): Defines `/shifts/` CRUD (`POST /`, `GET /`, `GET /{shift_id}`, `GET /organisation/{organisation_id}`, `PUT /{shift_id}`, `DELETE /{shift_id}`), but `router` is never imported or added to `all_router`.
- **Organisation Calendar, Holidays & Work Schedule** (`app/api/organisation_calendar.api.py`): Defines `/organisation-calendar/*` routes, but is not added to `all_router`.

### 3.2 Stubbed API Endpoints & Methods

| File | Symbol / Route | Current Behavior |
| :--- | :--- | :--- |
| `app/api/organisation_admin_api/attendance_relate_api.py` | `DELETE /attendance-manage/delete-attendance` | Empty `return` (`None`); `AttendanceRepo.delete_attendance()` also returns `None`. |
| `app/api/organisation_admin_api/employee_api.py` | `DELETE /employees/delete-employee/{employee_code}` | Calls `employee_service.delete_employee_service()`, which does **not exist** on `EmployeeService` (`AttributeError`). |
| `app/api/organisation_admin_api/leave_request_api.py` | `GET /leave-approval/approve/{department}`, `GET /leave-approval/rejected`, `PUT /leave-update/{employee_code}`, `PUT /leave-approval/{employee_code}` | All 4 return an empty `LeaveRequest()` without invoking `LeaveService`. |
| `app/api/system_admin_api/organisation_admin_manager.py` | `POST /organisation_admin/create-employee-existing-user` | Empty `return` stub (`None`). |
| `app/api/system_admin_api/organigastion_api.py` | `PATCH /organisation/update_organisation_subcription` | Empty `return` stub (`None`). |
| `app/api/system_admin_api/user_api.py` | `PUT /user/update-user`, `GET /user/user-status`, `POST /user/get_user_role_permissions` | Empty `return` stubs (`None`). |
| `app/api/system_admin_api/system_role_permission_api.py` | `POST /system-roles/assign-role-system-level` | Empty `return` stub (`None`); `SystemRoleService.assign_sytem_role_permission` validates role/user but never assigns anything. |
| `app/service/department_service.py` & `app/repo/department_repo.py` | `update_department`, `suspend_department` | Empty `return` stubs (`None`). |
| `app/security/jwt_handler.py` | `verify_refresh_token`, `verify_access_token` | Empty `return` stubs (`None`). |
| `app/repo/user_device_repo.py` | `user_fcm_token` | Empty `return` stub (`None`). |

---

## 4. Critical Runtime Bugs & Broken Wiring (P0)

### 4.1 RBAC `PermissionChecker` Fails on Every Protected Route
- **File**: `app/auth/permission_check.py` (lines 16–28) vs `app/auth/auth_cntx.py`
- **Issues**:
  1. Reads `request.state.auth.account_scope`, which does **not exist** on `AuthContext` (field is named `system_role`), causing an `AttributeError` (`500`).
  2. Inverted scope check: `if self.account_scope == account_scope: raise HTTPException(403)` rejects matching scopes instead of mismatched ones.
  3. Uses a `finally:` block to evaluate `if self.permission not in permissions:`, which masks exceptions raised in `try`.
- **Related Mismatch**: `DefaultRolePermissionService` (`app/service/role_services/defult_role_permission.py`) seeds colon-delimited permission names (`employee:view`), whereas `main_seeder.py` and API routes check dot-delimited names (`employee.view`).

### 4.2 Dependency Injection Failure for Organisation Roles
- **File**: `app/dependancy/service_dependancy.py` (lines 131–135)
- **Issue**: `get_organisation_role_service` instantiates `OrganisationService(organisation_repo)` (missing `defultOrganisationRole` argument and returning the wrong service class) instead of `OrganisationRolePermissionService(OrganisationLevelRolePermissionsRepo(db))`.
- **Impact**: Every endpoint in `/organisation-role-management/*` fails at dependency resolution.

### 4.3 Organisation Role Repo Uses Wrong Column/Attribute Names
- **File**: `app/repo/RolePermissionRepo/organisation_role_permission.py` vs `app/models/organisation_role.py` & `app/models/permission_model.py`
- **Issues**:
  - Queries `OrganisationRoles.name` and `OrganisationRoles.organization_id`, whereas the model defines `role_name` and `organisation_id`.
  - `get_role_permission` reads `rp.permission.permission_name`, whereas `Permission` defines `name`.
  - `EmployeeRoles.id` (`app/models/employee_role.py`) has no `default=uuid.uuid4`.
  - `EmployeeRepo.assign_admin`, `remove_admin`, and `assign_role_repo` (`app/repo/employee_repo.py`, lines 232–261) set `employee.employee_roles.role_id`, but `employee_roles` is a `list[EmployeeRoles]` relationship and its FK is `organisation_roles_id`.

### 4.4 Employee Onboarding Calls Non-Existent `UserRepo` Method
- **File**: `app/service/employee_services.py` (lines 110, 126, 146) vs `app/repo/user_repo.py`
- **Issue**: `EmployeeService.create_employee_service` and `create_admin_service` call `self.userRepo.create_user_as_employee(...)`, which does **not exist** in `UserRepo` (which defines `create_organisation_user`, and that method hardcodes `account_type = AccountType.SYSTEM`).
- **Additional Issue in `create_admin_service`** (line 129): Calls `self.organisation_role_repo.create_role()` with zero arguments (method requires `data` and `organisation_id`) and does not add/commit the returned `admin` record.

### 4.5 JWT & Refresh Token Defects
- **Files**: `app/security/jwt_handler.py`, `app/service/auth_service.py`
- **Issues**:
  1. `verify_otp` and `refresh_access_token` keep `employee_id = None` when calling `create_access_token(...)` (so JWT `employee_id` claim is always `null`, though `verify_access_token` compensates by querying `user.employee.id` from DB on every request).
  2. `AuthResponse.expires_in` is hardcoded to `3600` (1 hour), while `ACCESS_TOKEN_EXPIRE_MINUTES = 15` (900 seconds).
  3. `create_refresh_token` sets `refresh_token_expiration_time = datetime.now(timezone.utc) + timedelta()` (zero offset!), persisting an immediately expired timestamp in `Token.expires_at`.
  4. `AuthService.verify_refresh_token` (lines 274–334) has outdated references (`user_repo.get_user`, `user.employee.employee_id`, `refresh_token[1]`) and hardcoded placeholders (`device_type="app"`, `device_unique_id="letter will add"`).

---

## 5. Domain & Module Defects (P1)

### 5.1 Employee & Department Router/Service Typos
- `app/api/organisation_admin_api/employee_api.py`:
  - Uses `request.state.auth.oranisation_id` (missing `g`) on lines 44, 58, 68.
  - `assign_role_to_employee` (lines 90–103) references `request.state.auth.organisation_id` without declaring `request: Request` as a parameter.
  - `update_employee_service` and `update_employee_status_service` (`employee_services.py`, lines 157–178) call `EmployeeRepo` methods with mismatched parameter names/counts (`update_employee_details` expects `(employee_code, organisation_id, employee_details)`).
- `app/api/organisation_admin_api/department_api.py`:
  - Route typo on line 17: `@department_router.post("/create-department}")` (trailing `}`).
  - Line 23 uses `request.state.auth.oranisation_id` and passes `oranisation_id=` kwarg to `soft_delete_department(department_name, organisation_id=...)`.
- `app/repo/department_repo.py` (lines 67–70): `soft_delete_department` executes `department = department.department_status = DepartmentStatusEnum.DELETED` then calls `self.db.refresh(department)` on an enum.

### 5.2 Leave Module Wiring & Logic Bugs
- `app/api/organisation_user_api/leave_related_api.py`:
  - `create_leave_request` calls `leave_service.apply_leave(leave_request_schema, employee_id=...)` without `organisation_id`, while `LeaveRepo.apply_leave` requires `(leave, employee_id, organisation_id)`.
  - `get_employee_leave_list` passes `request.state.auth.employee_id` (UUID) into `LeaveService.get_employee_leave(employee_code: str, ...)` and declares `response_model=LeaveResponse` instead of `LeaveRecordResponseList`.
- `app/api/organisation_admin_api/leave_request_api.py`:
  - Calls `leave_record_service.get_pending_leaves(...)`, but `LeaveService` defines `get_pending_leave(...)` (singular).
  - Line 18 accesses `request.state.organisation_id` instead of `request.state.auth.organisation_id`.
  - Line 28 checks permission `"leave.veiw"` (typo for `"leave.view"`).
- `app/models/leave_record_model.py` (line 62): `LeaveRequest.employee_code` property accesses `self.employee.code` instead of `self.employee.employee_code` (same `.code` bug in `LeaveService.get_employee_pending_leave`).
- `app/repo/leave_repo.py` (line 138): `canceled_leave` sets `LeaveStatus.CANCELLED` (not defined in `LeaveStatus` enum); `LeaveService.cancel_leave` calls `self.leave_repo.cancel_leave` (method is named `canceled_leave`).

### 5.3 Attendance & Geofencing Bugs
- **Geofencing Type Comparison** (`app/service/attendance_service.py`, lines 54–61 & 117–124): `get_distance(...)` returns a `geopy.distance.Distance` object, which is compared directly (`>`) with integer `allowed_radius` instead of `distance.meters > ...`.
- **Route Typo**: `app/api/organisation_admin_api/attendance_relate_api.py` (line 37) exposes `/abesent-list`.
- **Absent Marking Response**: `AttendanceService.marked_absent_employee` returns `None` while the route specifies `response_model=AttendanceResponse`.

### 5.4 Team, Shift & Calendar Bugs
- **Team API & Repo** (`app/api/team_api.py`, `app/repo/team_repo.py`):
  - Two conflicting `GET /team/` routes defined on the same path.
  - `create_team` passes `request` instead of `data` to `service.create_team_service(...)` (which expects `CreateTeam` and passes it straight to `TeamRepo.create(team: Team)` without converting to a `Team` ORM model).
  - `get_team_filter_search` reads `request.state.oganisation_id` and `request.state.branch_id` (neither exists) and logs `"Team {team.id} deleted"` on a list response.
  - `TeamRepo.search_team_by_filter` joins on `DepartmentModel.department_id` (column is `DepartmentModel.id`).
- **Shift Schema vs Model** (`app/schemas/shift_schema.py` vs `app/models/shift_model.py`): `ShiftCreate` omits `branch_id`, `break_time_minutes`, and `break_type` which are `nullable=False` in `Shift`.
- **Organisation Calendar** (`app/api/organisation_calendar.api.py` & `app/repo/organisation_calender_repo.py`):
  - Imports `from core.response_helper import CommonJSONResponse` (missing `app.` prefix).
  - `create_calendar` declares `service: OrganisationCalendarService = Depends(get_db)`.
  - `OrganisationCalendarService.create_holiday` calls `self.repo.create_organisation_holiday_calender` (repo defines `calendar`).
  - `OrganisationCalendarRepo.get_holidays_by_month_and_year` overwrites the `year` parameter with `date.today().year`, computes `end_date = date(year, month, 2)` instead of month end, and calls `date(year + 1, 1)` missing the day argument.

### 5.5 Device, Organisation & Exception Bugs
- **UserDeviceDetailRepo** (`app/repo/user_device_repo.py`, line 5): Imports `from dns import update` instead of SQLAlchemy `update`, breaking `logout_device` and `logout_all_devices`.
- **Organisation API & Repo** (`app/api/system_admin_api/organigastion_api.py`, `app/repo/organisation_repo.py`):
  - `create` passes `(organisation, defult_role_permission)` tuple into `organisation.json()`.
  - `update_organisation_details` has `JSONResponse(...)` without `return` in `except`; `OrganisationRepo.update_organisation` queries without `.first()` and loops `for feild in data.model_dump().items(): setattr(organisation, feild, data)`.
- **Custom Exceptions** (`app/exceptions/custom_exception.py`, lines 190–232):
  - `RoleAlreadyExist.__init__()` is missing `self`.
  - `RolePermissionNotFound` does not inherit from `AppException`.
  - `PermissionAlreadyExist` uses `error_code="PERMISSION_NOT_FOUND"`; `PermissionNotFound` uses `error_code="DULICATE_RECORD"`.

---

## 6. Background Tasks, Payroll Models, Redis & Email Gaps (P1/P2)

### 6.1 Celery Payroll Worker (`app/tasks/payroll_worker.py`)
1. `process_organisation_payroll` queries `Employee.branch_id`, `Employee.is_active`, `Employee.is_deleted` (none exist on `Employee`—fields are `organisation_branch_id` and `employee_status`) and schedules `process_employee_payroll.s(employee_id, organisation_id, branch_id)` without required `month` and `year` args.
2. `process_employee_payroll` calls `get_employee_attendance(...)` without required `day` arg, and `get_employee_attendance` filters on `Attendance.date` and `Attendance.is_deleted` (model has `attendance_date` and no `is_deleted`).
3. `calculate_salary` queries `EmployeeSalaryStructure.effective_to <= date.today()` (inverted—selects expired structures), computes `net_salary - ((net_salary / 30) * employee_present_days)` (deducts present days instead of LOP/absent days!), and omits `"total_deduction"` from its returned dict even though `process_employee_payroll` reads `salary["total_deduction"]`.

### 6.2 Payroll Models & Repos
- `PaySlip` (`app/models/payslip_model.py`, line 95): Defines `relationship("Employees")` (typo for `"Employee"`).
- `Employee` (`app/models/employee_models.py`, line 149) vs `EmployeeSalaryStructure` (`app/models/employee_salary_stucture_model.py`, line 62): `back_populates` mismatch (`basic_salary_structure` vs `employee_salary_structure`).
- `OrganisationPayrollLogs` (`app/models/organisation_payroll_logs.py`): Uses `ForeignKey("organisations.id")` (table name is `organisation`), `UniqueConstraint("organisation_brnach_id", ...)`, and `Decimal(0)` as a SQLAlchemy column type.
- `PayrollRepo.get_payroll_row` (`app/repo/payroll_repo.py`, line 29) filters on `PayRoll.payroll_id` (column is `id`) and omits `.first()`.
- `PayslipRepo.update_payslip` (`app/repo/payslip_repo.py`, line 32) calls `schema.model_dump.items()` without `()`.
- `EmployeeSalaryRepo.update_payroll_roll` (`app/repo/EmployeeSalaryRepo.py`, lines 33–37) passes the `EmployeeSalaryStructure` class instead of `model` to `self.db.add(...)` and `get_employee_salary_roll` filters `EmployeeSalaryStructure.id == employee_id` instead of `employee_id`.

### 6.3 Redis & Email Gaps
- **Redis** (`main.py`, `app/redis_config/redis_config.py`): Redis connection check in `lifespan` is commented out; OTP storage still uses PostgreSQL `TempOtpStorage` instead of Redis; `publish_payroll_task` passes raw `UUID` objects to `redis_client.xadd`.
- **Email Templates** (`app/email_service/service.py`, line 71): `send_leave_request_email` renders `"leave request.html"`, which does not exist (`templates/` has `leaveapprove.html` and `leaveReject.html`).

---

## 7. Configuration, Security Hygiene & Testing Gaps

1. **Hardcoded Database Credentials in `alembic.ini`**: Line 89 of `alembic.ini` contains a live PostgreSQL connection string with username/password instead of reading `DATABASE_URL` dynamically from environment settings.
2. **Development `create_all` in `main.py`**: `Base.metadata.create_all(bind=engine)` runs unconditionally on startup alongside Alembic migrations.
3. **Incomplete Unit Tests**:
   - `app/test/api_tests/` and `app/test/integreted_test/` are completely empty.
   - `TestAuthService.test_verify_token_access_token` (`app/test/unit_test/services/test_verify_token_service.py`) mocks `user_repo.get_user` while `AuthService.verify_access_token` calls `user_repo.get_user_by_id`, and never asserts `result == expected_result`.

---

## 8. Recommended Remediation Roadmap

| Phase | Priority | Key Actions |
| :--- | :--- | :--- |
| **Phase 1: Unblock Core Auth & APIs** | **P0** | Fix `PermissionChecker` (`system_role` & inverted equality), standardize permission naming (dot vs colon), fix `get_organisation_role_service` DI, fix `UserRepo.create_user_as_employee`, fix `OrganisationLevelRolePermissionsRepo` column names, fix `AuthService` token `employee_id` & `expires_at` / `expires_in`, and remove hardcoded DB URL from `alembic.ini`. |
| **Phase 2: Repair Active Org & Employee Flows** | **P1** | Fix all router/service typos (`oranisation_id`, `/create-department}`, `/abesent-list`, `leave.*`, `team_api.py`, `get_distance().meters`), wire `LeaveService` approve/reject/cancel endpoints, implement `delete_employee_service`, and fix `UserDeviceDetailRepo` `sqlalchemy.update` import. |
| **Phase 3: Complete Unmounted & Missing Modules** | **P1/P2** | Mount and fix `shift_api.py` and `organisation_calendar.api.py`; implement Branch CRUD & branch-based geofencing; implement Subscription CRUD, Employee Document upload/download, and Payroll/Payslip APIs; fix `payroll_worker.py` queries and salary calculation formula. |
| **Phase 4: Testing & Hardening** | **P2** | Fix existing unit tests, add API/integration tests in `app/test/api_tests/` and `app/test/integreted_test/`, migrate OTPs to Redis TTL storage, and align email templates. |
