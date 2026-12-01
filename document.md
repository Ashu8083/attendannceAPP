# Runamarga HRMS — Comprehensive Project Documentation

**Runamarga HRMS (`attendance-app`)** is a multi-tenant Software-as-a-Service (SaaS) Human Resource Management System and Biometric/Geofenced Attendance backend built with **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL**, **Redis**, **Celery**, and **InsightFace**.

> **Related Documentation**: For client/UI integration specifications, see [FRONTEND_REQUIREMENTS.md](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/FRONTEND_REQUIREMENTS.md) and [README.md](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/README.md).

---

## Table of Contents

1. [System Overview & Core Capabilities](#1-system-overview--core-capabilities)
2. [Technology Stack](#2-technology-stack)
3. [Architecture & Request Lifecycle](#3-architecture--request-lifecycle)
4. [Directory & Module Reference](#4-directory--module-reference)
5. [Database Schema & Data Models](#5-database-schema--data-models)
6. [Authentication, Device Tracking & RBAC](#6-authentication-device-tracking--rbac)
7. [Core Business Workflows](#7-core-business-workflows)
8. [API Endpoints Reference](#8-api-endpoints-reference)
9. [Background Tasks, Email & Storage](#9-background-tasks-email--storage)
10. [Configuration, Seeding, Migrations & Deployment](#10-configuration-seeding-migrations--deployment)
11. [Testing & Logging](#11-testing--logging)
12. [Known Gaps & Technical Debt](#12-known-gaps--technical-debt)

---

## 1. System Overview & Core Capabilities

Runamarga HRMS separates platform-wide administration from tenant-scoped operations using `AccountType` (`SYSTEM` vs `ORGANISATION`):

- **Multi-Tenant Organisation Management**: Onboard tenant organisations with auto-generated organisation codes (`{PREFIX}-{6HEX}`), branch locations, subscriptions, and seeded default roles.
- **Passwordless OTP Authentication & Device Binding**: 6-digit OTP sent via SMTP email, exchanged for HS256 JWT access tokens (15 min) and rotating refresh tokens (7 days) bound to a client `UserDeviceDetails` record (`android`, `ios`, `web`).
- **Biometric Face Recognition**: Uses InsightFace (`buffalo_l` on `CPUExecutionProvider`) via OpenCV to extract normalized 512-D face embeddings (`EmployeeFaceModel`) and verify live selfies with cosine similarity (`threshold > 0.65`).
- **Geofenced Attendance Tracking**: Validates WFO (Work From Office) check-in/check-out coordinates against organisation coordinates and `allowed_radius` using `geopy.distance.geodesic`, while saving photographic evidence (`AttendanceEvidence`) to disk.
- **Employee, Department, Team & Leave Lifecycle**: Employee onboarding with auto-generated codes (`EMP001`), profile picture uploads, department/team structures, and leave application/approval workflows.
- **Granular RBAC**: Dual-scope permissions (`SYSTEM` and `ORGANISATION`) mapped to `SystemRoles` and `OrganisationRoles`.
- **Automated Payroll Worker (Celery + Redis)**: Background beat scheduler and task workers for calculating attendance-adjusted salaries and generating `PaySlip` records.

---

## 2. Technology Stack

| Layer | Technology | Version / Details (`requirements.txt`) |
| :--- | :--- | :--- |
| **Web Framework** | FastAPI | `0.138.0` (with Uvicorn `0.49.0`) |
| **Language** | Python | `3.11` (Docker base `python:3.11-slim`) |
| **ORM & Migrations** | SQLAlchemy / Alembic | `2.0.51` / `1.18.4` |
| **Database** | PostgreSQL | `psycopg2-binary 2.9.12`, `asyncpg 0.31.0`, `pgvector 0.5.0` |
| **Validation & Settings** | Pydantic / Pydantic-Settings | `2.13.4` / `2.14.2` |
| **Cache & Message Broker** | Redis / Celery | `redis 6.2.0`, `celery 5.6.3` |
| **Auth & Security** | python-jose, PyJWT, passlib, bcrypt | `python-jose 3.5.0`, `PyJWT 2.13.0`, `bcrypt 5.0.0` |
| **Face Recognition** | InsightFace, ONNX Runtime, OpenCV | `insightface 1.0.1`, `onnxruntime 1.23.2`, `opencv-python 5.0.0.93` |
| **Geolocation** | GeoPy | `geopy 2.4.1` |
| **Email** | FastAPI-Mail / Jinja2 | `fastapi-mail 1.6.5`, `aiosmtplib 5.1.2` |
| **Testing** | Pytest | `pytest 9.1.1` |

---

## 3. Architecture & Request Lifecycle

The application implements a **Layered Architecture** (**API Routers → Services → Repositories → SQLAlchemy Models**) with FastAPI dependency injection (`app/dependancy/`) and an explicit `UnitOfWork` context manager (`app/db/UnitOfWork.py`) for transaction commit/rollback control.

```mermaid
flowchart LR
    Client["Web / Mobile Client"] --> MW["RequestMiddleware (UUID request_id + timing)"]
    MW --> AuthDep["get_current_auth (JWT + DB AuthContext)"]
    AuthDep --> PermDep["PermissionChecker (RBAC guard)"]
    PermDep --> Router["FastAPI Router (app/api/*)"]
    Router --> Service["Service Layer (app/service/*)"]
    Service --> Repo["Repository Layer (app/repo/*)"]
    Repo --> DB[("PostgreSQL")]
    Service --> Face["InsightFace / OpenCV"]
    Service --> Storage["LocalFileService (/uploads)"]
    Service --> Mail["FastAPI-Mail (BackgroundTasks)"]
```

### Application Startup & Middleware ([main.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/main.py))
1. **Lifespan**: Verifies PostgreSQL connectivity (`SELECT 1`) and runs `Base.metadata.create_all(bind=engine)` for development table initialization.
2. **CORS**: Enabled with `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]`.
3. **`RequestMiddleware`**: Assigns a UUID `request_id` (`request.state.request_id` and `request_id_ctx` contextvar) and logs request duration.
4. **Global Exception Handlers** ([exception_handaler.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/exceptions/exception_handaler.py)):
   - `AppException` → `{"success": false, "error": {"code": ..., "message": ...}}`
   - `RequestValidationError` (422) → `{"success": false, "error": {"code": "VALIDATION_ERROR", "details": ...}}`
   - `HTTPException` → `{"success": false, "error": {"code": "HTTP_ERROR", "message": ...}}`
   - `Exception` (500) → `{"success": false, "error": {"code": "INTERNAL_SERVER_ERROR", "message": "Something went wrong."}}`
5. **Static Mount & Response Envelope**:
   - `/uploads` serves local files from the `uploads/` directory.
   - Mounted routers default to `CommonJSONResponse` (`{"success": true, "message": "...", "data": ...}`), except endpoints returning `JSONResponse` directly (such as `/auth/*`).

---

## 4. Directory & Module Reference

```text
attendance-app/
├── main.py                         # FastAPI app, lifespan, middleware, router mounting
├── Dockerfile                      # Python 3.11-slim + OpenCV libs + uvicorn entrypoint
├── compose.yaml                    # Docker Compose web service (port 8000)
├── alembic.ini                     # Alembic configuration
├── migrations/                     # Alembic env.py & 17 versioned migration scripts
├── requirements.txt                # Pinned Python dependencies
├── app/
│   ├── api/                        # FastAPI routers
│   │   ├── __init__.py             # Aggregates active `all_router` list
│   │   ├── auth_api.py             # OTP login, OTP verify, token refresh, logout
│   │   ├── team_api.py             # Team CRUD & search
│   │   ├── organisation_calendar.api.py # (Unmounted) Calendar, holidays, work schedule
│   │   ├── testemailrouter.py      # SMTP test route
│   │   ├── organisation_admin_api/ # Org-admin endpoints (employees, attendance, leaves, depts, roles, unmounted shifts)
│   │   ├── organisation_user_api/  # Employee self-service (attendance, profile/face, leaves)
│   │   ├── role_permission_apis/   # Permission creation route
│   │   └── system_admin_api/       # Platform admin (organisations, org admins, users, system roles, damage control)
│   ├── auth/                       # `AuthContext` & `PermissionChecker`
│   ├── core/                       # `Settings`, rotating file logger, OTP generator, `CommonJSONResponse`, request context
│   ├── db/                         # SQLAlchemy engine/session (`get_db`), `UnitOfWork`, `TimestampMixin`
│   ├── dependancy/                 # `get_current_auth` & service factory dependencies
│   ├── email_service/              # FastAPI-Mail SMTP config, `EmailService`, HTML templates
│   ├── enums/                      # Domain enumerations (status, roles, scopes, payroll, subscriptions, etc.)
│   ├── exceptions/                 # `AppException`, domain exception classes, global handlers
│   ├── face_model/                 # InsightFace `buffalo_l` singleton, embedding extraction, cosine matcher
│   ├── helperFunction/             # GeoPy distance calculator (`get_distance`) & flexible date parser
│   ├── middleware/                 # `RequestMiddleware`
│   ├── models/                     # SQLAlchemy 2.0 ORM models
│   ├── redis_config/               # Async Redis client & `publish_payroll_task` stream producer
│   ├── repo/                       # Data-access repositories
│   ├── schemas/                    # Pydantic v2 request/response DTOs
│   ├── security/                   # JWT creation/decoding (`HS256`)
│   ├── seeder/                     # `main_seeder.py` (full system seed) & `employee_face_seeder.py`
│   ├── service/                    # Business logic services
│   ├── tasks/                      # Celery worker (`payroll_worker.py`) & beat scheduler (`scheduler.py`)
│   ├── test/                       # Pytest unit tests & fixtures
│   └── utils/                      # `FileService` interface & `LocalFileService`
└── uploads/                        # Local storage for attendance images & profile pictures
```

---

## 5. Database Schema & Data Models

All models inherit `Base` (`app/db/database.py`) and most include `TimestampMixin` (`created_at`, `updated_at`).

### 5.1 Multi-Tenancy & Organisational Structure
- **`Organisation`** (`organisation`): Tenant root (`id`, `name`, `organisation_code`, `status`, `organisation_email`, `address`, `phone_number`, `latitude`, `longitude`, `allowed_radius` default `100`, `number_of_employee`).
- **`Subscription`** (`subscriptions`): One-to-one with `Organisation`; tracks `subscription_type` (`FREEMIUM`, `BASIC`, `PREMIMUM`), `subscription_duration` (`UNDFIND`, `YEARLY`, `MONTHLY`), `starting_date`, `ending_date`, `subscription_status`.
- **`Branch`** (`branches`): Sub-locations under an organisation with `address`, `city`, `state`, `zip_code`, `latitude`, `longitude`, `geofencing`, `grace_period`, `total_number_of_paid_leaves`, `is_verified`, `status`.
- **`DepartmentModel`** (`department`): Unique `(organisation_id, name)`; links `department_head` (`employees.id`), `branch_id`, and `department_status` (`ACTIVATE`, `DEACTIVATE`, `DELETED`).
- **`Team`** (`teams`): Belongs to `DepartmentModel`; tracks `name`, `team_head` (`employees.id`), `description`, `is_activated`, `delete_at`.
- **`Shift`** (`shift`): Belongs to `Organisation` and `Branch`; defines `start_time`, `end_time`, `grace_minutes`, `break_time_minutes`, `break_type`.
- **`OrganisationCalendar`**, **`OrganisationWorkSchedule`**, **`Holidays`**: Financial year calendar, weekly working-day schedule, and holiday entries (`NATIONAL`, `ORGANIZATION`, `OTHER`).

### 5.2 Users, Auth & RBAC
- **`User`** (`user`): `id`, `organisation_id` (nullable for `SYSTEM` users), `full_name`, `email` (unique), `profile_image`, `password_hash`, `account_type` (`SYSTEM`, `ORGANISATION`), `status` (`ACTIVE`, `SUSPENDED`, `DELETED`).
- **`UserDeviceDetails`** (`userdevice`): Unique per `(user_id, device_type, device_unique_id)`; tracks `firebase_fcm_token`, `last_login`, `logout_time`, `is_login`.
- **`Token`** (`tokens` / `token_repo`): Stores `refresh_token`, `device_id`, `is_revoked`, `expires_at`.
- **`TempOtpStorage`**: Temporary OTP storage per `user_id` (`otp`, `date`, `expire_time`, `is_expired`).
- **RBAC Tables**:
  - `Permission` (`name`, `description`, `scope`: `ORGANISATION` | `SYSTEM`, `assignable`)
  - `SystemRoles` ↔ `SystemRolePermissions` ↔ `UserRole` (for `SYSTEM` users)
  - `OrganisationRoles` ↔ `OrganisationLevelRolePermissions` ↔ `EmployeeRoles` (for `ORGANISATION` employees)

### 5.3 Employees, Attendance & Leaves
- **`Employee`** (`employees`): Unique `(organisation_id, employee_code)`; links `user_id`, `department_id`, `team_id`, `organisation_branch_id`, `supervisor`, `shift_id`, `designation`, `employee_status` (`ACTIVE`, `SUSPENDED`, `DELETE`), `join_date`, `work_mode` (`WFO`, `WFH`).
- **`EmployeeDetails`**: 1:1 profile (`employee_profile_image`, `full_name`, `dob`, `gender`, `marital_status`, `address`, `city`, `state`).
- **`EmployeeDocuments`**: `photo_url`, `aadhaar_document_url`, `pan_document_url`, `resume_url`.
- **`EmployeeFaceModel`**: Stores face embedding vector (`list[float]`) per employee.
- **`Attendance`** (`attendance_records`): Unique per `(employee_id, attendance_date)`; stores `branches`, `is_punchin`, `punchin_time`, `is_punchout`, `punchout_time`, `status` (`PRESENT`, `ABSENT`, `LEAVE`), `work_mode`.
- **`AttendanceEvidence`** (`attendance_record_evidence`): Stores `face_match_score`, `type` (`CHECKIN`, `CHECKOUT`), and `face_profile_url`.
- **`AttendanceLog`** (`attendance_log`): Audit log tying `attendance_records_id`, `device_id`, `log`, `is_success`.
- **`LeaveRequest`** (`leave_requests`): `start_date`, `end_date`, `status` (`PENDING`, `APPROVED`, `REJECTED`), `reason`, `approved_by`, `approved_at`, `is_paid`.

### 5.4 Payroll & Compensation
- **`EmployeeSalaryStructure`** (`employee_salary_stucture`): `basic_salary`, `hra`, `conveyance`, `effective_from`, `effective_to`, `is_active`.
- **`SalaryComponent`** (`salary_component`): `component_name`, `component_type` (`DEDUCTION`, `EARRING`), `amount`, `is_taxable`, `is_active`.
- **`OrganisationPayrollRule`** (`organisation_payroll_rule`): `payroll_day`, `payroll_period`, `processing_time`, `timezone` (default `Asia/Kolkata`), `next_run_at`, `auto_generate`, `need_hr_approval`, `auto_generate_payslip`, `is_active`.
- **`PayRoll`** (`payroll`): Unique per `(organisation_branch_id, payroll_month, payroll_year)`; tracks `status` (`DRAFT`..`REJECTED`), `total_employees`, `total_gross_salary`, `total_net_salary`, `approval_date`, `approved_by`.
- **`PaySlip`** (`payslip`): Unique per `(payroll_id, employee_id)`; stores `total_working_days`, `paid_days`, `lop_days`, `gross_salary`, `total_earnings`, `total_deductions`, `net_salary`, `pdf_url`.

---

## 6. Authentication, Device Tracking & RBAC

1. **OTP Generation & Email Delivery**: `POST /auth/otp-login` generates a cryptographically random 6-digit OTP via `secrets.choice` ([otpgenerate.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/core/otpgenerate.py)) and schedules `email_service.send_otp` via FastAPI `BackgroundTasks`.
2. **OTP Verification & Session Issuance**: `POST /auth/otp-verify` validates the OTP, gathers permissions from `EmployeeRoles` (for `ORGANISATION`) or `UserRole` (for `SYSTEM`), creates/updates `UserDeviceDetails`, revokes prior tokens on that device, issues a new JWT access + refresh token pair, and returns `AuthResponse`.
3. **JWT Configuration** ([jwt_handler.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/security/jwt_handler.py)):
   - Algorithm: `HS256` signed with `settings.SECRET_KEY`
   - `ACCESS_TOKEN_EXPIRE_MINUTES = 15`
   - `REFRESH_TOKEN_EXPIRE_DAYS = 7`
   - Payload claims: `user_id`, `system_role`, `organisation_id`, `employee_id`, `token_type`, `exp`
4. **Request Authentication**: `get_current_auth` ([auth_dependency.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/dependancy/auth_dependency.py)) decodes the Bearer token, reloads the user & permissions from PostgreSQL, and attaches `AuthContext` (`user_id`, `organisation_id`, `system_role`, `employee_id`, `permissions`) to `request.state.auth`.

---

## 7. Core Business Workflows

### 7.1 Biometric & Geofenced Attendance Punch-In / Punch-Out
1. Employee captures a live portrait (`face_image`) and GPS coordinates (`employee_latitude`, `employee_longitude`).
2. `AttendanceService` ([attendance_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/attendance_service.py)) loads the employee and checks:
   - **Geofencing**: If `employee.work_mode == WorkMode.WFO`, computes geodesic distance against `employee.organisation.latitude/longitude` and checks against `employee.organisation.allowed_radius`.
   - **Duplicate Check**: Ensures no existing punch-in (or punch-out) exists for `date.today()`.
   - **Face Extraction & Matching**: `extract_face_embedding_db` decodes image bytes with OpenCV, runs InsightFace `buffalo_l`, picks the largest bounding-box face, L2-normalizes the 512-D embedding, and runs `arcface_match` cosine similarity against `EmployeeFaceModel`.
   - **Persistence**: If `face_similarity > 0.65`, writes `Attendance`, saves the image via `LocalFileService.save_attendance_image(...)`, and records `AttendanceEvidence` inside `UnitOfWork`.

### 7.2 Organisation Onboarding & Employee Creation
- **Tenant Creation** (`OrganisationService.create_oranisation`): Generates `organisation_code` (`{first_3_letters}-{6_hex}`), persists `Organisation`, and invokes `DefaultRolePermissionService.create_default_roles` to create default roles (`Admin`, `HR`, `Manager`, `Employee`).
- **Employee Creation** (`EmployeeService.create_employee_service`): Verifies unique email, resolves `department` name to ID, creates both `User` (`AccountType.ORGANISATION`) and `Employee` + `EmployeeDetails` inside `UnitOfWork`, and sends a welcome email via `email_service.send_welcome_email`.

---

## 8. API Endpoints Reference

### 8.1 Active Mounted Routers (`app/api/__init__.py` → `all_router`)

| Router / Prefix | Auth / Scope | Key Endpoints |
| :--- | :--- | :--- |
| **Root** | Public | `GET /` (health check) |
| **`/auth`** ([auth_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/auth_api.py)) | Public (except `/logout`) | `POST /otp-login`, `POST /otp-verify`, `PUT /refresh-access-token`, `POST /logout` |
| **`/employee/attendance`** ([attendance_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/attendance_api.py)) | Org Employee | `POST /punch-in`, `POST /punch-out`, `GET /today`, `GET /today-attendance`, `GET /self-attendance`, `GET /employee/month-attendance` |
| **`/organisation-user`** ([employee_self_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/employee_self_api.py)) | Org Employee | `GET /employee`, `GET /employee-profile-image`, `POST /employee-profile-image`, `POST /employee-face-register`, `POST /employee-face-verify` |
| **`/leave-request`** ([leave_related_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/leave_related_api.py)) | Org Employee | `POST /request-leave`, `GET /leave-list` |
| **`/employees`** ([employee_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/employee_api.py)) | Org Admin | `GET /create-employee-employeecode`, `POST /create-employee`, `GET /get-employee`, `GET /get-all-employees`, `PUT /update-employee-details/{employee_code}`, `PUT /update-employee-status/{employee_code}`, `DELETE /delete-employee/{employee_code}` *(stub)*, `POST /assign-role-to-employee` |
| **`/attendance-manage`** ([attendance_relate_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/attendance_relate_api.py)) | Org Admin | `PATCH /update`, `GET /abesent-list`, `POST /mark-absent`, `DELETE /delete-attendance` *(stub)* |
| **`/leave-management`** ([leave_request_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/leave_request_api.py)) | Org Admin | `GET /leave-approval/pending`, `GET /leave-approval/pending/{employee_code}`, `GET /leave-approval/{department_name}`, plus stubbed approve/reject/update routes |
| **`/department`** ([department_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/department_api.py)) | Org Admin | `GET /get-department/{department_name}`, `POST /create-department}`, `PUT /department`, `GET /get-all-department` |
| **`/team`** ([team_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/team_api.py)) | Org Admin | `GET /` (get by ID & search filter), `POST /`, `PUT /` |
| **`/organisation-role-management`** ([organisation_role_management.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/organisation_role_management.py)) | Org Admin | `POST /create-role`, `GET /get-all-role`, `GET /get-role-by-name/{role_name}`, `POST /assign-permission-role/{role_name}/permissions`, `GET /roles/{role_name}/permissions`, `GET /get-all-permissions` |
| **`/role`** ([role_permission_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/role_permission_apis/role_permission_api.py)) | Auth Required | `POST /create-permission` |
| **`/organisation`** ([organigastion_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/organigastion_api.py)) | System Admin | `POST /create`, `GET /get_organisation/{organisation_code}`, `PATCH /update_organisation/{organisation_code}`, `PATCH /update_organisation_subcription` *(stub)* |
| **`/organisation_admin`** ([organisation_admin_manager.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/organisation_admin_manager.py)) | System Admin | `POST /create-organisation-admin/{organisation_code}`, `PUT /assign-admin/{organisation_id}`, `POST /create-employee-existing-user` *(stub)* |
| **`/user`** ([user_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/user_api.py)) | System Admin | `POST /create-user`, `GET /get-user/{user_email}`, `GET /get-user-by-account-scope`, `POST /assign-user-role`, plus stubbed update/status/permissions routes |
| **`/system-roles`** ([system_role_permission_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/system_role_permission_api.py)) | System Admin | `POST /create-role`, `GET ""`, `GET /{role_name}`, `DELETE /{role_name}`, `POST /{role_name}/permissions`, `GET /{role_name}/permissions`, `GET /permissions/all`, `POST /assign-role-system-level` *(stub)* |
| **`/damage_controll`** ([employee_API.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/employee_API.py)) | System Admin | `POST /add-exiting-employee`, `POST /generate-employee-code` |
| **`/email_service`** ([testemailrouter.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/testemailrouter.py)) | Auth Required | `GET /test` |

### 8.2 Implemented but Unmounted Routers
- **`/shifts`** ([shift_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/shift_api.py)): Shift CRUD (`POST /`, `GET /`, `GET /{shift_id}`, `GET /organisation/{organisation_id}`, `PUT /{shift_id}`, `DELETE /{shift_id}`) — not imported into `all_router`.
- **`/organisation-calendar`** ([organisation_calendar.api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_calendar.api.py)): Calendar, Holidays, and Work Schedule endpoints — not imported into `all_router`.

---

## 9. Background Tasks, Email & Storage

### 9.1 Celery & Redis Payroll Automation
- **Broker & Backend** ([celery_app.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/celery_app.py)): Configured on `redis://{REDIS_HOST}:{REDIS_PORT}/0` (broker) and `/1` (result backend) with timezone `Asia/Kolkata`.
- **Beat Schedule**: Runs `app.tasks.scheduler.get_active_organisation` every 5 minutes (`minute="*/5"`).
- **Task Chain**:
  1. `get_active_organisation` queries active `Branch` records joined with `OrganisationPayrollRule` and dispatches `process_organisation_payroll.delay(org_id, branch_id)`.
  2. `process_organisation_payroll` fans out a Celery `group` of `process_employee_payroll` tasks for active employees.
  3. `process_employee_payroll` counts present/absent attendance, evaluates `EmployeeSalaryStructure` + `SalaryComponent` (`EARRING` vs `DEDUCTION`), and creates a `PaySlip` record.
- **Redis Streams**: `publish_payroll_task` in [redis_config.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/redis_config/redis_config.py) pushes events to stream `payroll_tasks`.

### 9.2 Email Service
- Implemented with `fastapi-mail` (`EmailService` in [app/email_service/service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/email_service/service.py)) and HTML templates in `app/email_service/templates/` (`otp.html`, `welcome.html`, `leaveapprove.html`, `leaveReject.html`, `test.html`).

### 9.3 File Storage
- `LocalFileService` ([loacl_storage_implementation.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/utils/loacl_storage_implementation.py)) writes files under `uploads/` and returns relative paths served via `/uploads`.

---

## 10. Configuration, Seeding, Migrations & Deployment

### 10.1 Environment Variables ([config.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/core/config.py))
Required `.env` variables:
- **Database**: `DATABASE_URL`
- **Security**: `SECRET_KEY`
- **SMTP Email**: `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM`, `MAIL_PORT`, `MAIL_SERVER`, `MAIL_FROM_NAME`, `MAIL_STARTTLS`, `MAIL_SSL_TLS`, `USE_CREDENTIALS`, `VALIDATE_CERTS`
- **Redis**: `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB`

### 10.2 Database Migrations & Seeding
- **Migrations**: Managed via Alembic (`migrations/versions/` with 17 migration scripts). Run `alembic upgrade head`.
- **Master Seeder** ([main_seeder.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/seeder/main_seeder.py)): Seeds 14 system permissions, 22 organisation permissions, `SYSTEM_ADMIN`/`SYSTEM_MANAGER`/`SYSTEM_ACCOUNTANT`, default System Admin user, `ORG001` (`Default Organisation`) with `PREMIMUM` subscription, `Main HQ Branch`, `Morning Shift`, `FY 2026-2027 Calendar`, Mon–Fri work schedule, Christmas holiday, org roles (`ORGANISATION_ADMIN`, `HR_MANAGER`, `MANAGER`, `EMPLOYEE`), `EMP001`, `Management` department, `Leadership Team`, sample face embedding, device/OTP/token records, leave, and attendance.
- **Attendance Seeder** ([employee_face_seeder.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/seeder/employee_face_seeder.py)): CLI seeder for populating historical monthly attendance & face evidence records.

### 10.3 Running Locally & with Docker
- **Local FastAPI Server**:
  ```bash
  uvicorn main:app --reload --host 0.0.0.0 --port 8000
  ```
- **Celery Worker & Beat** (in separate terminals when running payroll tasks):
  ```bash
  celery -A app.celery_app.celery_app worker --loglevel=info
  celery -A app.celery_app.celery_app beat --loglevel=info
  ```
- **Docker** ([Dockerfile](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/Dockerfile) & [compose.yaml](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/compose.yaml)):
  ```bash
  docker compose up --build
  ```
  Builds Python 3.11 container (`HSRM`) with OpenCV system dependencies (`libglib2.0-0`, `libgl1`, `libxcb1`) and exposes port `8000`.

---

## 11. Testing & Logging

- **Automated Tests**: Located under `app/test/unit_test/` using `pytest` with `MagicMock` repository/session fixtures ([conftest.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/test/unit_test/conftest.py)), covering `AttendanceService` ([test_attendance_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/test/unit_test/services/test_attendance_service.py)) and `AuthService` token verification ([test_verify_token_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/test/unit_test/services/test_verify_token_service.py)).
  ```bash
  pytest -v
  ```
- **Logging** ([logging_config.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/core/logging_config.py)): Writes rotating 10 MB logs (5 backups) to `logs/app.log` (`INFO+`) and `logs/error.log` (`ERROR+`).

---

## 12. Known Gaps & Technical Debt

Codebase inspection identified several defects and incomplete areas to resolve before production release:

1. **RBAC Enforcement (`PermissionChecker`)**: [permission_check.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/auth/permission_check.py) references `request.state.auth.account_scope` (missing on `AuthContext`, which defines `system_role`) and has an inverted equality check (`if self.account_scope == account_scope: raise 403`).
2. **Permission Naming Divergence**: `DefaultRolePermissionService` ([defult_role_permission.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/role_services/defult_role_permission.py)) uses colons (`employee:view`) whereas `main_seeder.py` and route guards use dots (`employee.view`).
3. **DI & Route Wiring Bugs**:
   - `get_organisation_role_service` in [service_dependancy.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/dependancy/service_dependancy.py#L131-L135) returns `OrganisationService(organisation_repo)` instead of `OrganisationRolePermissionService`.
   - Attribute typos (`request.state.auth.oranisation_id`, `request.state.organisation_id`, `request.state.oganisation_id`) in `employee_api.py`, `department_api.py`, `leave_request_api.py`, and `team_api.py`.
   - Path typos: `/department/create-department}` (trailing `}`), `/attendance-manage/abesent-list`, and duplicate `GET /team/` routes.
   - `LeaveRequest.employee_code` accesses `self.employee.code` instead of `employee_code`; `apply_leave` route omits `organisation_id`.
4. **Geofencing Distance Comparison**: `get_distance(...)` returns a `geopy.distance.Distance` object compared directly with integer `allowed_radius` rather than `.meters` in `AttendanceService`.
5. **JWT & Refresh Token Metadata**: `AuthResponse.expires_in` reports `3600` while `ACCESS_TOKEN_EXPIRE_MINUTES = 15`; `create_refresh_token` sets `refresh_token_expiration_time` with `timedelta()` (0 offset) for DB `expires_at`; `employee_id` passed as `None` when minting tokens during OTP verify/refresh.
6. **Payroll Worker vs Models/Args**: `process_organisation_payroll` calls `process_employee_payroll.s(...)` without `month`/`year` arguments, filters on non-existent `Employee.branch_id`/`is_active`/`is_deleted` fields, and `calculate_salary` deducts `employee_present_days` instead of absences.
7. **Unexposed Modules**: Branches, Payroll/Payslips, Employee Documents, and Subscriptions (`subscription_manager_api.py` is empty) lack active API routers; `shift_api.py` and `organisation_calendar.api.py` are not registered in `all_router`.
