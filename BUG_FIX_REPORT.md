# HRMS Attendance App — Comprehensive Bug Fix Report

## Executive Summary

All critical, high, and medium bugs identified across authentication/RBAC, exception handling, transaction management, SQLAlchemy ORM models, face recognition & local storage, API routers/schemas, domain services, Celery payroll tasks, email templates, and database seeding have been resolved and verified.

### Verification Summary (Post-Final Edit)

| Check | Command | Outcome | Notes |
| --- | --- | --- | --- |
| Bytecode compilation | `./.venv/bin/python -m compileall -q app/` | **Passed** | Exit code `0` across all `app/` modules |
| Static type check | `./.venv/bin/pyrefly check --python-interpreter-path .venv/bin/python --search-path . app/` | **Passed** | `INFO 0 errors` |
| Repository architecture audit | AST scan across all 27 files in `app/repo/` | **Passed** | `0` references to `BaseRepo` / `base_repo` |
| Unit & route test suite | `./.venv/bin/python -c "... pytest.main(['-v', 'app/test'])"` | **Passed (48/48)** | `insightface` & `insightface.app` mocked in sandbox test runner (`~/.insightface/models` outside sandbox) |
| FastAPI OpenAPI & Celery smoke check | Import `app.main` & `app.celery_app`, build `app.openapi()` | **Passed** | `97` OpenAPI paths generated cleanly; Celery beat schedules `app.tasks.get_active_organisation` |

---

## 1. Critical Authentication, Security & Infrastructure Fixes

### 1.1 Exceptions & Error Responses
- **[exception.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/exceptions/exception.py)**: Added `super().__init__(message)` in `AppException.__init__` so `str(exc)` and logger formatting preserve the error message.
- **[custom_exception.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/exceptions/custom_exception.py)**:
  - Fixed missing `self` in `RoleAlreadyExist.__init__`.
  - Fixed `RolePermissionNotFound` inheritance (`AppException`) so exception handlers return JSON `404` instead of raising `TypeError`.
  - Fixed `RoleNotFound` missing `else` clause when `role_name` is `None`.
  - Swapped mismatched `error_code` values on `PermissionAlreadyExist` and `PermissionNotFound`.
  - Fixed empty message on `AttendanceNotFound` (`"Attendance record not found"`).
  - Normalized `TokenInValid` (`401`, `"TOKEN_INVALID"`), `AccessTokenExpired` (`"ACCESS_TOKEN_EXPIRED"`), `PermissionDenied` (`403`, `"FORBIDDEN"`), and `FaceDoseNotMatch` (`401`, `"FACE_MISMATCH"`).

### 1.2 Transaction Safety, Redis & App Lifecycle
- **[UnitOfWork.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/db/UnitOfWork.py)**: Wrapped `commit()` in `try/except` to invoke `rollback()` before re-raising in both `__exit__` and `__aexit__`.
- **[redis_config.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/redis_config/redis_config.py)**: Cast `organisation_id` to `str(organisation_id)` before `redis_client.xadd("payroll_tasks", ...)` and added `close_redis_client()`.
- **[config.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/core/config.py)** & **[main.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/main.py)**:
  - Replaced wildcard CORS configuration with `settings.CORS_ORIGINS` (`settings.allowed_cors_origins`).
  - Added `Path("uploads").mkdir(parents=True, exist_ok=True)` prior to mounting `StaticFiles(directory="uploads")` so cold starts without an existing `uploads/` directory do not fail.
  - Closed Redis client in `lifespan` shutdown.

### 1.3 Authentication, JWT, OTP & RBAC
- **[auth_cntx.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/auth/auth_cntx.py)**: Updated `AuthContext.organisation_id` to `UUID | None = None` so `SYSTEM` users do not fail Pydantic validation.
- **[permission_check.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/auth/permission_check.py)**:
  - Fixed `AttributeError` (`request.state.auth.account_scope` -> `auth.system_role`), inverted scope check (`!=`), `UnboundLocalError`, and made `__call__` async with `"*"` wildcard support.
- **[jwt_handler.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/security/jwt_handler.py)**:
  - Preserved `None` instead of `"None"` for `organisation_id=None` and `employee_id=None`.
  - Fixed `create_refresh_token` returning actual 7-day naive UTC expiry (`expire.replace(tzinfo=None)`) instead of immediate `datetime.now()`.
  - Raised `TokenInValid` on `JWTError` instead of `cryptography.fernet.InvalidToken`.
- **[AuthRepo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/AuthRepo.py)**: Updated `get_active_otp` to compare `TempOtpStorage.date > datetime.now()` to prevent midnight rollover failures.
- **[user_device_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/user_device_service.py)**: Reactivated existing `(user_id, device_unique_id)` records on re-login (`is_login=True`, `logout_time=None`, updated `last_login`) instead of hitting `UniqueConstraint`, and raised `TokenInValid` instead of `ValueError`.
- **[auth_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/auth_service.py)** & **[auth_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/auth_api.py)**:
  - Enforced `UserStatus.ACTIVE` (`_ensure_user_active`), normalized device schemas, stored real OTP expiration timestamp, passed `name=user.full_name` to `send_otp`, validated refresh JWT signature/type/`expires_at`/UUID device ID, returned `expires_in = ACCESS_TOKEN_EXPIRE_MINUTES * 60` (`900`), enforced `token_type == "access"` in `verify_access_token`, and authenticated Bearer token before logout.

---

## 2. Face Recognition, Storage, Location & Attendance Fixes

- **[face_embedding.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/face_model/face_embedding.py)**: Replaced eager import-time model loading and duplicate `_load_model` calls with lazy thread-safe CPU initialization, removed double BGR->RGB channel swap (InsightFace models call `cv2.dnn.blobFromImage(..., swapRB=True)` natively on BGR), added zero-norm guard, and raised `FaceDetectionNotFound`.
- **[face_matcher.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/face_model/face_matcher.py)**: Added `None` guard (`FaceNotFound`), 1D/equal-shape/zero-norm guards (`FaceDoseNotMatch`), and normalized cosine similarity scoring.
- **[file_upload.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/face_model/file_upload.py)** & **[loacl_storage_implementation.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/utils/loacl_storage_implementation.py)**: Added bounded file reads, path-traversal checks (`is_relative_to`), `.value` enum formatting (`_safe_segment`), and removed stray `app/face_model/dd.py`.
- **[date_parser.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/helperFunction/date_parser.py)**: Checked `isinstance(value, datetime)` before `isinstance(value, date)`.
- **[employee_face_repo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/employee_face_repo.py)** & **[attendance_record_repo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/attendance_record_repo.py)**: Replaced `.scalar_one_or_none()` with `.scalars().first()` in `get_embedding_by_employee_id` and added optional `year` filter to `get_attendance_by_month`.
- **[attendance_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/attendance_service.py)**:
  - Guarded `distance_info is None` (`OfficeLocationNotConfigured`), missing embeddings (`FaceNotFound`), punch-out on `is_punchin=False` (`NotPunchIn`), pre-existing today `ABSENT` rows during punch-in, missing attendance on updates (`AttendanceNotFound`), `EmployeeStatus.ACTIVE` filtering in `absent_employee`, duplicate absent marking (`TodayAttendanceAlreadyTaken`), and added `delete_employee_attendance`.
- **[attendance_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/attendance_api.py)**, **[employee_self_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/employee_self_api.py)**, & **[attendance_relate_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/attendance_relate_api.py)**:
  - Enforced employee context checks, image MIME/size limits, normalized `/uploads/` URLs, `409` on duplicate punch-in/out, fixed `media_type="image/jpeg"` on JSON responses, added `/month-attendance` & `/absent-list` routes alongside deprecated aliases, and implemented `delete_attendance`.

---

## 3. SQLAlchemy ORM Models, Schemas & Repositories

- **Model fixes**:
  - [organisation_calendar.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/organisation_calendar.py): Fixed `default=uuid.uuid4()` -> `default=uuid.uuid4`, `Mapped[Date]` -> `Mapped[date]`, and `holidays` `back_populates`.
  - [organisation_holidays.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/organisation_holidays.py): Added `ondelete="CASCADE"` on `organisation_calender_id` and typed `HolidayType`/`HolidayStatus` mappings.
  - [leave_record_model.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/leave_record_model.py): Made `approved_by` and `approved_at` nullable (`nullable=True`).
  - [attendance_record_model.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/attendance_record_model.py): Made `punchin_time` nullable (`nullable=True`).
  - [department_model.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/department_model.py): Made `department_head` nullable (`nullable=True`) and fixed `Index("idx_department_org_name", "organisation_id", "name")`.
  - [employee_role.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/employee_role.py): Added `default=uuid.uuid4` on `id`.
  - [user_models.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/user_models.py): Removed duplicate `device` relationship definition.
  - [employee_details_model.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/employee_details_model.py): Fixed missing commas in `__table_args__` index definitions (`idx_employee_identity`, `idx_city`, `idx_employee_profile_image`).
  - [salary_component.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/salary_component.py): Included `"component_name"` in `uq_employee_salary_component`.
  - Fixed type annotations in [attendance_record_evidance.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/attendance_record_evidance.py), [employee_face_model.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/employee_face_model.py), [employee_models.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/employee_models.py), [token.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/token.py), [organisations.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/organisations.py), [payslip_model.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/payslip_model.py), and [temp_otp_storage.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/temp_otp_storage.py).
- **Schema fixes**:
  - Updated [department_schema.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/schemas/department_schema.py), [organisation_schema.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/schemas/organisation_schema.py) (`id: Optional[UUID] = None`), [user.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/schemas/user.py), [role_schema.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/schemas/role_schema.py), [employee_schema_update.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/schemas/employee_schema_update.py) (fixed `shift_id` from `uuid.UUID` to `int`), [employee_salary_structure_schema.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/schemas/employee_salary_structure_schema.py), [shift_schema.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/schemas/shift_schema.py), [team_schema.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/schemas/team_schema.py) (added `TeamResponse`), and [organisation_calendar.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/schemas/organisation_calendar.py) (added response schemas).
- **Repository fixes**:
  - Updated [user_repo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/user_repo.py), [EmployeeSalaryRepo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/EmployeeSalaryRepo.py), [team_repo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/team_repo.py) (added `department_belongs_to_organisation`), [organisation_role_permission.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/RolePermissionRepo/organisation_role_permission.py) (added `get_permission_by_name`, `create_role_permissions_bulk`), [system_role_permission_repo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/RolePermissionRepo/system_role_permission_repo.py) (added `get_user_role`, `assign_user_role`), [employee_repo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/employee_repo.py) (numeric code generation, tenant-scoped name lookup, idempotent `assign_employee_role`, `remove_specific_employee_roles`), [shift_repo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/shift_repo.py) (tenant-filtered `get_by_id`, `branch_belongs_to_organisation`), [organisation_calender_repo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/organisation_calender_repo.py) (tenant-scoped getters), [leave_repo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/leave_repo.py) (added `get_by_organisation_and_status`), and **[subscription_repo.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/repo/subscription_repo.py)** (fixed `ImportError` on nonexistent `SubscriptionStatus` -> `SubscriptionStatusORG` and wrong column `subscription.status` -> `subscription.subscription_status`).

---

## 4. Services & API Router Fixes

### 4.1 Domain Services
- **[salary_calculation.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/payroll_services/salary_calculation.py)**, **[department_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/department_service.py)**, **[employee_salary_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/employee_salary_service.py)**, **[defult_role_permission.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/role_services/defult_role_permission.py)**: Fixed model imports, exception handling, and domain validations.
- **[organisation_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/organisation_service.py)** & **[service_dependancy.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/dependancy/service_dependancy.py)**: Wired `SubscriptionRepo` cleanly into `update_organisation_subscription`.
- **[user_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/user_service.py)**: Added `get_user_role_and_permissions` and returned JSON-safe dict in `assign_role_user`.
- **[permission_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/role_services/permission_service.py)**: Replaced `ValueError` with `PermissionAlreadyExist`.
- **[employee_services.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/employee_services.py)**:
  - Synced `user.organisation_id` / `user.account_type` inside `UnitOfWork` when adding existing user.
  - Wrapped `email_service.send_welcome_email` in non-fatal `try/except`.
  - Replaced `ValueError` with `EmployeeNotFound` / `AppException`.
  - Added `"Admin"` role fallback in `assign_admin`, and scoped `remove_admin` to only remove admin roles rather than wiping all employee roles.
  - Validated `employee.employee_details` prior to saving profile image and added rollback handling on DB commit failure.
- **[leave_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/leave_service.py)**: Validated `start_date <= end_date`, added `get_employee_leave_by_id`, `get_approved_leaves`, `get_rejected_leaves`, `update_employee_leave`, verified tenant ownership on `get_leave_by_id` and approvals/rejections, and fixed `get_pending_leave_by_department` return type (`List[LeaveResponseWithEmployeeCode]` instead of unserializable `set[...]`).
- **[organisation_calender.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/organisation_calender.py)**: Added date-range checks, tenant ownership checks on calendar/holiday/work-schedule create and update, and structured `AppException` errors.
- **[shift_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/shift_service.py)**: Passed required non-null `branch_id`, `break_time_minutes`, and `break_type` into `Shift(...)`, verified `branch_belongs_to_organisation`, added `organisation_id` scoping across CRUD, and updated all fields in `update_shift`.
- **[TeamService.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/TeamService.py)**: Verified department ownership on creation and `organisation_id` ownership on get/update.
- **[organisation_role_permission_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/role_services/organisation_role_permission_service.py)** & **[system_role_permission_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/role_services/system_role_permission_service.py)**: Implemented missing `assign_permissions` on `OrganisationRolePermissionService`; enforced `system_only=True` and completed `UserRole` assignment in `SystemRoleService.assign_sytem_role_permission`.

### 4.2 API Routers
- **[department_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/department_api.py)**: Fixed typo route `"/create-department}"` -> `"/create-department"` and wrapped `get_all_departments` in `ListOfDepartment`.
- **[employee_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/employee_api.py)**: Fixed response models (`EmployeeResponse` / `EmployeeDetailsResponce`), added `_require_org_id` + `_serialize_employee`, protected role/employee mutations with `PermissionChecker`, and implemented soft delete in `delete_employee`.
- **[leave_related_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/leave_related_api.py)** & **[leave_request_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/leave_request_api.py)**: Added employee/org guards, fixed `LeaveRecordResponseList` and list response schemas, wired `get_approved_leave`, `get_rejected_leave`, `update_leave`, `approve_leave`, and added `reject_leave` in place of empty `LeaveRequest()` stubs.
- **[organigastion_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/organigastion_api.py)**, **[organisation_admin_manager.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/organisation_admin_manager.py)**, **[user_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/user_api.py)**, **[system_role_permission_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/system_role_permission_api.py)**, **[employee_API.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/employee_API.py)**, **[role_permission_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/role_permission_apis/role_permission_api.py)**: Added `SYSTEM`-level `PermissionChecker` guards, fixed `"/assign-admin/{organisation_code}"` path parameter mismatch, wired all previously stubbed `None` routes (`update_organisation_subscription`, `create_employee`, `update_user`, `get_user_status`, `update_user_status`, `get_user_role_permissions`, `assign_role_employee`), and serialized responses cleanly.
- **[organisation_role_management.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/organisation_role_management.py)**, **[shift_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/shift_api.py)**, **[team_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/team_api.py)**: Serialized `PermissionResponse` / `TeamResponse`, enforced `PermissionChecker` and `organisation_id` scoping.
- **[organisation_calendar_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_calendar_api.py)** & **[__init__.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/__init__.py)**: Renamed invalid dotted filename `organisation_calendar.api.py` -> `organisation_calendar_api.py`, enforced RBAC and tenant scoping, mounted both `shift_router` and `calendar_router` into `all_router`, and removed the debug `router_email` (`testemailrouter`) from `all_router`.

---

## 5. Celery Payroll Worker, Email Service & Seeder Fixes

- **[celery_app.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/celery_app.py)**: Fixed beat task name (`"app.tasks.get_active_organisation"`), included `"app.tasks.payroll_worker"` in `imports`, and used `settings.REDIS_DB` for broker/backend URLs.
- **[payroll_worker.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/tasks/payroll_worker.py)**:
  - Passed `month` and `year` in `process_organisation_payroll` -> `process_employee_payroll.s(...)`.
  - Defaulted `day: int = 1` in `get_employee_attendance` and fixed month-end range (`< end_date` of next month).
  - Fixed `calculate_salary` querying nonexistent `EmployeeSalaryStructure.organisation_id` (joined `Employee`) and inverted `effective_to <= date.today()` condition (`effective_from <= today` and `effective_to IS NULL OR effective_to >= today`).
  - Converted mixed `Decimal`/`float` arithmetic cleanly to `Decimal`, fixed LOP formula to deduct for `employee_absences` (instead of `employee_present_days`), and included `"total_earnings"` and `"total_deduction"`.
  - Added `_get_or_create_payroll(...)` and fixed `PaySlip` creation (`payroll_id`, `total_earnings`, `total_deductions`, idempotent upsert, single commit).
- **[email_config.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/email_service/email_config.py)**, **[service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/email_service/service.py)**, & **[test.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/email_service/test.py)**: Resolved `TEMPLATE_FOLDER` via `Path(__file__).resolve().parent / "templates"`, passed `name` to `otp.html` and `login_url`/`name` to `welcome.html`, switched `send_leave_request_email` from nonexistent `"leave request.html"` to `"leaveapprove.html"`/`"leaveReject.html"`, added exception logging, and wrapped `test.py` top-level `await` in `asyncio.run(main())`.
- **[main_seeder.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/seeder/main_seeder.py)**: Fixed invalid `Employee` kwargs (`department`, `organisation_branch` -> `organisation_branch_id`, assigning `department_id` after `DepartmentModel` flush) and CLI argument mismatch (`args.email` -> `args.email_service`).

---

## 6. Required PostgreSQL Schema / Alembic Migrations (Existing Databases)

If deploying against an **existing** PostgreSQL database created prior to these fixes (`Base.metadata.create_all()` will not alter existing tables or constraints), apply the following schema updates via Alembic or manual DDL:

1. **`leave_requests`** (`app/models/leave_record_model.py`):
   ```sql
   ALTER TABLE leave_requests
     ALTER COLUMN approved_by DROP NOT NULL,
     ALTER COLUMN approved_at DROP NOT NULL;
   ```
2. **`attendance_records`** (`app/models/attendance_record_model.py`):
   ```sql
   ALTER TABLE attendance_records
     ALTER COLUMN punchin_time DROP NOT NULL;
   ```
3. **`department`** (`app/models/department_model.py`):
   ```sql
   ALTER TABLE department
     ALTER COLUMN department_head DROP NOT NULL;
   -- Drop any prior concatenated/legacy index on department if present, then ensure:
   CREATE INDEX IF NOT EXISTS idx_department_org_name ON department (organisation_id, name);
   ```
4. **`salary_component`** (`app/models/salary_component.py`):
   ```sql
   ALTER TABLE salary_component
     DROP CONSTRAINT IF EXISTS uq_employee_salary_component;
   ALTER TABLE salary_component
     ADD CONSTRAINT uq_employee_salary_component UNIQUE (employee_id, employee_structure_id, component_name);
   ```
5. **`employee_details`** (`app/models/employee_details_model.py`) & **`holidays_calender`** (`app/models/organisation_holidays.py`):
   - Recreate composite indexes `idx_employee_identity`, `idx_city`, `idx_employee_profile_image` if previously created with missing commas/concatenated names.
   - Update `holidays_calender.organisation_calender_id` foreign key constraint to `ON DELETE CASCADE` if created earlier without cascade.

---

## 7. Test Suite & Regression Coverage

- **[attendance_fixture.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/test/unit_test/fixture/attendance_fixture.py)**: Fixed `MagicMock` -> `MagicMock()`.
- **[test_attendance_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/test/unit_test/services/test_attendance_service.py)**: Added `get_distance` mock on `test_already_punched`, initialized `get_employee_today_attendance`, and added tests for missing face embedding (`FaceNotFound`), punch-out on absent record (`NotPunchIn`), and duplicate absent marking (`TodayAttendanceAlreadyTaken`).
- **[test_verify_token_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/test/unit_test/services/test_verify_token_service.py)**: Added `"token_type": "access"` in `test_employee_inactive` plus tests for rejecting refresh tokens as access tokens and verifying `SYSTEM` accounts.
- **[test_attendance_distance.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/test/unit_test/test_attendance_distance.py)**: Reset `get_employee_today_attendance` state cleanly between punch-in and punch-out assertions.
- **[test_bug_fixes.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/test/unit_test/test_bug_fixes.py)**: Added 11 targeted regression tests covering exceptions, `PermissionChecker`, `UnitOfWork`, JWT & device re-login, model defaults/nullability, storage/face matcher/`date_parser`, role/shift/leave services, mounted FastAPI routes & department serialization, Celery payroll salary/payslip logic, and Redis UUID + Email templates.
