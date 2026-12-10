# Runamarga HRMS — Comprehensive Project Documentation

**Runamarga HRMS (`attendance-app`)** is a multi-tenant Software-as-a-Service (SaaS) Human Resource Management System and Biometric/Geofenced Attendance backend built with **FastAPI**, **Async SQLAlchemy 2.0 (`asyncpg`)**, **PostgreSQL**, **Redis**, **Celery**, **InsightFace**, and **Prometheus**.

> **Related Documentation**: For client/UI integration specifications, see [FRONTEND_REQUIREMENTS.md](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/FRONTEND_REQUIREMENTS.md), [BUG_FIX_REPORT.md](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/BUG_FIX_REPORT.md), and [README.md](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/README.md).

---

## Table of Contents

1. [System Overview & Core Capabilities](#1-system-overview--core-capabilities)
2. [Technology Stack](#2-technology-stack)
3. [Architecture & Request Lifecycle](#3-architecture--request-lifecycle)
4. [Directory & Module Reference](#4-directory--module-reference)
5. [Database Schema, Indexes & Data Models](#5-database-schema-indexes--data-models)
6. [Authentication, Device Tracking & RBAC](#6-authentication-device-tracking--rbac)
7. [Core Business Workflows](#7-core-business-workflows)
8. [API Endpoints Reference](#8-api-endpoints-reference)
9. [Background Tasks, Email & Storage](#9-background-tasks-email--storage)
10. [Configuration, Seeding, Migrations & Deployment](#10-configuration-seeding-migrations--deployment)
11. [Testing, Load Testing & Logging](#11-testing-load-testing--logging)
12. [Remaining Gaps & Integration Notes](#12-remaining-gaps--integration-notes)

---

## 1. System Overview & Core Capabilities

Runamarga HRMS separates platform-wide administration from tenant-scoped operations using `AccountType` (`SYSTEM` vs `ORGANISATION`):

- **Multi-Tenant Organisation & Branch Management**: Onboard tenant organisations with auto-generated organisation codes (`{PREFIX}-{6HEX}`), full multi-branch CRUD (`Branch`) with per-branch geofencing/paid leaves/status/verification/restore, subscriptions, and seeded default roles.
- **Passwordless OTP & Stateless JWT Auth**: 6-digit OTP sent via SMTP email, exchanged for HS256 JWT access tokens (`15 min`, carrying embedded `permissions`, `system_role`, `organisation_id`, and `employee_id`) and single-use rotating refresh tokens (`7 days`) bound to `UserDeviceDetails` (`android`, `ios`, `web`).
- **Biometric Face Recognition**: Uses InsightFace (`buffalo_l` on `CPUExecutionProvider`) via OpenCV to extract L2-normalized 512-D embeddings (`EmployeeFaceModel`) and verify live selfies via cosine similarity (`threshold > 0.65`).
- **Branch-Aware Geofenced Attendance**: Computes live distance (`GET /employee/attendance/distance`) and enforces `WFO` geofencing on punch-in/out using `geopy.distance.geodesic(...).meters`, checking assigned `Branch` coordinates/radius first before falling back to `Organisation` coordinates, while saving photographic `AttendanceEvidence`.
- **Employee, Documents, Department, Team, Shift, Calendar & Leave Lifecycles**: Employee onboarding (`EMP001`), KYC/profile document locker (`photo`, `aadhaar`, `pan`, `resume`), shifts, organisation holiday calendars/work schedules, departments/teams, attendance regularization, and leave workflows.
- **Granular RBAC**: Dual-scope permissions (`SYSTEM` and `ORGANISATION`) mapped to `SystemRoles` and `OrganisationRoles` with wildcard `"*"` support.
- **Automated Payroll Worker (Celery + Redis) & Observability**: Background beat scheduler/workers computing attendance-adjusted `PaySlip` records, plus Prometheus (`/metrics`), Loki, and Grafana Alloy monitoring in `compose.yaml`.

---

## 2. Technology Stack

| Layer | Technology | Version / Details (`requirements.txt`) |
| :--- | :--- | :--- |
| **Web Framework** | FastAPI / Starlette | `fastapi 0.141.1`, `starlette 1.6.0`, `uvicorn 0.52.4` |
| **Language & Runtime** | Python | `3.12` (Docker base `python:3.12-slim`) |
| **Async ORM & Migrations** | SQLAlchemy / Alembic | `SQLAlchemy 2.0.52`, `alembic 1.19.1` |
| **PostgreSQL Drivers** | asyncpg / psycopg2 / psycopg | `asyncpg 0.32.0`, `psycopg2-binary 2.9.13`, `psycopg 3.3.2`, `pgvector 0.5.1` |
| **Validation & Settings** | Pydantic / Pydantic-Settings | `pydantic 2.13.4`, `pydantic-settings 2.15.0` |
| **Cache & Task Queue** | Redis / Celery | `redis 8.1.0`, `celery 5.7.0` |
| **Auth & Security** | python-jose, PyJWT, cryptography | `python-jose 3.5.0`, `PyJWT 2.10.1`, `cryptography 50.0.2` |
| **Face Recognition & Media** | InsightFace, ONNX Runtime, OpenCV, Pillow | `insightface 1.0.1`, `onnxruntime 1.23.2`, `opencv-python 5.0.0.93`, `pillow 12.0.0` |
| **Geolocation & Metrics** | GeoPy / Prometheus Instrumentator | `geopy 2.5.0`, `prometheus-fastapi-instrumentator 8.1.0` |
| **Email** | FastAPI-Mail | `fastapi-mail 1.6.8` |
| **Testing & Load Benchmarking** | Pytest / k6 | `pytest 9.2.0` + external `k6` scripts (`load_tests/`) |

---

## 3. Architecture & Request Lifecycle

The application implements an **Async Layered Architecture** (**API Routers → Services → Independent Repositories → SQLAlchemy Models**) with FastAPI dependency injection (`app/dependancy/`) and `UnitOfWork` (`app/db/UnitOfWork.py`) for transaction commit/rollback safety. Repositories handle SQL exceptions independently without a shared base class, logging internal tracebacks while raising `DatabaseInternalError()`.

```mermaid
flowchart LR
    Client["Web / Mobile Client"] --> MW["RequestMiddleware (UUID request_id + timing)"]
    MW --> AuthDep["get_current_auth (Stateless JWT / DB Fallback)"]
    AuthDep --> PermDep["PermissionChecker (system_role + permission / '*')"]
    PermDep --> Router["FastAPI Router (app/api/*)"]
    Router --> Service["Service Layer (app/service/*)"]
    Service --> Repo["Independent Async Repositories (app/repo/*)"]
    Repo --> DB[("PostgreSQL (asyncpg pool)")]
    Service --> Face["InsightFace / OpenCV"]
    Service --> Storage["LocalFileService (/uploads)"]
    Service --> Mail["FastAPI-Mail (BackgroundTasks)"]
```

### Application Startup & Middleware ([app/main.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/main.py) & [main.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/main.py))
1. **Lifespan**: Verifies PostgreSQL connectivity (`SELECT 1`), runs `Base.metadata.create_all` during startup, and disposes both `redis_client` and `async_engine` cleanly on shutdown.
2. **CORS**: Uses `settings.allowed_cors_origins` parsed from `CORS_ORIGINS` (`localhost`/`127.0.0.1` ports `3000` and `5173` by default), with `allow_credentials=True`.
3. **Observability & Middleware**: Exposes `GET /metrics` via `Instrumentator().instrument(app).expose(app)` and applies `RequestMiddleware` (`request.state.request_id` + duration logging).
4. **Global Exception Handlers** ([exception_handaler.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/exceptions/exception_handaler.py)):
   - `AppException` → `{"success": false, "error": {"code": ..., "message": ...}}`
   - `RequestValidationError` (422) → `{"success": false, "error": {"code": "VALIDATION_ERROR", "details": ...}}`
   - `HTTPException` → `{"success": false, "error": {"code": "HTTP_ERROR", "message": ...}}`
   - `Exception` (500) → `{"success": false, "error": {"code": "INTERNAL_SERVER_ERROR", "message": "Something went wrong."}}`
5. **Static Uploads**: Ensures `uploads/` exists at startup and mounts `/uploads`. Mounted routers default to `CommonJSONResponse` (`{"success": true, "message": "...", "data": ...}`), except endpoints returning `JSONResponse`, `FileResponse`, or direct Pydantic/JSON values.

---

## 4. Directory & Module Reference

```text
attendance-app/
├── main.py                              # Compatibility re-export shim from app.main
├── Dockerfile                           # Python 3.12-slim + OpenCV libs + non-root appuser + uvicorn app.main:app
├── compose.yaml                         # Web, Prometheus (9091), Loki (3100), Grafana Alloy (12345), TZ=Asia/Kolkata
├── alembic.ini                          # Alembic configuration
├── migrations/versions/                 # 18 Alembic migration scripts
├── monitoring/                          # Prometheus, Loki, and Grafana Alloy configs
├── load_tests/                          # Multi-org seeder + k6 punch & API capacity ramp scripts
├── requirements.txt                     # Pinned Python dependencies
├── app/
│   ├── main.py                          # FastAPI app, lifespan, CORS, Prometheus /metrics, routers
│   ├── api/                             # FastAPI routers
│   │   ├── __init__.py                  # Aggregates 20 active routers in `all_router`
│   │   ├── auth_api.py                  # OTP login, OTP verify, token refresh, logout
│   │   ├── employee_document_api.py     # Self-service & HR employee KYC/document CRUD + downloads
│   │   ├── organisation_calendar_api.py # Mounted calendar, paginated holidays & work schedules
│   │   ├── team_api.py                  # Team CRUD & filtered search (`/team/search`)
│   │   ├── testemailrouter.py           # Unmounted SMTP test route
│   │   ├── organisation_admin_api/      # Branches, employees, attendance, leaves, departments, shifts, roles
│   │   ├── organisation_user_api/       # Self attendance + `/distance`, profile/face, leaves
│   │   ├── role_permission_apis/        # System-scoped `/role/create-permission`
│   │   └── system_admin_api/            # Organisations, org admins, users, system roles, damage control, empty subscription file
│   ├── auth/                            # `AuthContext` & async `PermissionChecker`
│   ├── core/                            # `Settings`, rotating file logger, OTP generator, `CommonJSONResponse`
│   ├── db/                              # Async/sync engines (`database.py`), `UnitOfWork`, `TimestampMixin`
│   ├── dependancy/                      # Stateless/fallback `get_current_auth` & async service dependencies
│   ├── email_service/                   # FastAPI-Mail SMTP config, `EmailService`, Jinja2 templates
│   ├── enums/                           # Domain enumerations (including `EmployeeDocumentType`)
│   ├── exceptions/                      # `AppException`, `DatabaseInternalError`, custom domain exceptions, handlers
│   ├── face_model/                      # Thread-safe InsightFace `buffalo_l` loader, embedding extractor, cosine matcher
│   ├── helperFunction/                  # GeoPy `get_distance` & `parse_flexible_date`
│   ├── middleware/                      # `RequestMiddleware`
│   ├── models/                          # SQLAlchemy 2.0 ORM models + composite/FK indexes
│   ├── redis_config/                    # Async Redis client & `publish_payroll_task` stream producer
│   ├── repo/                            # Independent async repositories (per-method error logging/rollback)
│   ├── schemas/                         # Pydantic v2 request/response DTOs
│   ├── security/                        # HS256 JWT creation (`permissions` claim) & decoding
│   ├── seeder/                          # `main_seeder.py` & `employee_face_seeder.py`
│   ├── service/                         # Async business logic services
│   ├── tasks/                           # Celery payroll worker (`payroll_worker.py`) & beat scheduler
│   ├── test/                            # Pytest suite (`app/test/unit_test/`) & fixtures
│   └── utils/                           # `FileService`, `LocalFileService`, image compression utilities
└── uploads/                             # Local storage for attendance snapshots, profiles & documents
```

---

## 5. Database Schema, Indexes & Data Models

All models inherit `Base` (`app/db/database.py`) and most include `TimestampMixin` (`created_at`, `updated_at`). `database.py` provides both `async_engine` (`pool_pre_ping=True`, `pool_size=20`, `max_overflow=30`, `pool_timeout=30`, `pool_recycle=300`) for FastAPI and sync `engine` for Alembic/Celery/CLI seeders.

### 5.1 Multi-Tenancy & Organisational Structure
- **`Organisation`** (`organisation`): Tenant root (`id`, `name`, `organisation_code`, `status`, `organisation_email`, `address`, `phone_number`, `latitude`, `longitude`, `allowed_radius` default `100`, `number_of_employee`).
- **`Subscription`** (`subscriptions`): One-to-one with `Organisation`; tracks `subscription_type`, `subscription_duration`, `starting_date`, `ending_date`, `subscription_status`.
- **`Branch`** (`branches`): Sub-locations with `address`, `city`, `state`, `zip_code`, `latitude`, `longitude`, `geofencing`, `grace_period`, `total_number_of_paid_leaves`, `is_verified`, `status`.
- **`DepartmentModel`** (`department`): Unique `(organisation_id, name)` + `idx_department_org_name`; nullable `department_head`, `branch_id`, and `department_status`.
- **`Team`** (`teams`): Belongs to `DepartmentModel`; tracks `name`, `branch_id`, `team_head`, `description`, `is_activated`, `delete_at`.
- **`Shift`** (`shift`): Belongs to `Organisation` and `Branch`; defines `start_time`, `end_time`, `grace_minutes`, `break_time_minutes`, `break_type`.
- **`OrganisationCalendar`**, **`OrganisationWorkSchedule`**, **`Holidays`**: Financial calendar, weekly schedule, and holidays (`ondelete="CASCADE"` on holiday calendar FK).

### 5.2 Users, Auth & RBAC
- **`User`** (`user`): `id`, `organisation_id` (nullable for `SYSTEM`), `full_name`, `email` (unique), `profile_image`, `password_hash`, `account_type`, `status` (`idx_user_email`, `idx_user_organisation_id`).
- **`UserDeviceDetails`** (`userdevice`): Unique `(user_id, device_type, device_unique_id)`, `idx_user_device`.
- **`Token`** (`token`): `refresh_token`, `device_id`, `is_revoked`, `expires_at`.
- **`TempOtpStorage`**: Temporary OTP storage per `user_id` (`otp`, `date`, `expire_time`, `is_expired`).
- **RBAC Tables**: `Permission`, `SystemRoles` ↔ `SystemRolePermissions` ↔ `UserRole`, `OrganisationRoles` ↔ `OrganisationLevelRolePermissions` ↔ `EmployeeRoles` (`idx_employee_role_employee_id`).

### 5.3 Employees, Face, Attendance & Documents
- **`Employee`** (`employees`): Unique `(organisation_id, employee_code)`, `idx_employee_id`, `idx_employee_status`, `idx_user_id`; links `user_id`, `department_id`, `team_id`, `organisation_branch_id`, `supervisor`, `shift_id`, `designation`, `employee_status`, `join_date`, `work_mode`.
- **`EmployeeDetails`** (`employee_details`): 1:1 profile with composite indexes `idx_employee_identity`, `idx_city`, `idx_employee_profile_image`.
- **`EmployeeDocuments`** (`employee_documents`): Unique `employee_id` (`employee_id_idx`); stores relative paths for `photo_url`, `aadhaar_document_url`, `pan_document_url`, `resume_url`.
- **`EmployeeFaceModel`** (`employee_face`): Indexed by `idx_employee_face_id` `(employee_id, id)`; stores 512-D `embedding` (`JSONB`).
- **`Attendance`** (`attendance_records`): Unique `(employee_id, attendance_date)` (`uq_employee_attendance_date`), `idx_attendance_date`, `idx_attendance_status`; nullable `punchin_time`.
- **`AttendanceEvidence`** (`attendance_record_evidence`): Indexed by `idx_attendance_evidence_record_id` `(attendance_record_id)`; stores `face_match_score`, `type` (`CHECKIN`, `CHECKOUT`), and `face_profile_url`.
- **`AttendanceLog`** & **`LeaveRequest`**: Attendance audit log and leave requests (`approved_by` and `approved_at` nullable).

### 5.4 Payroll & Compensation
- **`EmployeeSalaryStructure`**, **`SalaryComponent`** (`uq_employee_salary_component` includes `component_name`), **`OrganisationPayrollRule`**, **`PayRoll`**, and **`PaySlip`**.

---

## 6. Authentication, Device Tracking & RBAC

1. **OTP Generation & Delivery**: `POST /auth/otp-login` generates a 6-digit OTP via `secrets.choice` ([otpgenerate.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/core/otpgenerate.py)) and emails it via `BackgroundTasks`.
2. **OTP Verification & Token Rotation**: Validates active user & OTP (`TempOtpStorage.date > datetime.now()`), collects permissions, upserts/reactivates `UserDeviceDetails`, revokes prior device refresh tokens, and returns `AuthResponse` (`expires_in = 900`). Refresh tokens validate JWT signature, `token_type == "refresh"`, active user status, DB revocation state, and `+7 days` expiry.
3. **JWT Configuration** ([jwt_handler.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/security/jwt_handler.py)):
   - `HS256`, `ACCESS_TOKEN_EXPIRE_MINUTES = 15`, `REFRESH_TOKEN_EXPIRE_DAYS = 7`
   - Claims: `user_id`, `system_role`, `organisation_id`, `employee_id`, `permissions` (sorted list), `token_type`, `exp`
4. **Stateless Request Auth & Fallback** ([auth_dependency.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/dependancy/auth_dependency.py)):
   - `get_current_auth` verifies the JWT signature and builds `AuthContext` directly in memory when `permissions` and `system_role` are embedded (**zero DB queries per request**). Tokens missing embedded claims fall back cleanly to DB lookup via `AuthService.verify_access_token`.
   - `PermissionChecker` validates `auth.system_role == account_scope` and `"*" in permissions or required_permission in permissions`.

---

## 7. Core Business Workflows

### 7.1 Biometric & Branch-Aware Geofenced Attendance
1. Optional client pre-check calls `GET /employee/attendance/distance` to show meters/kilometers and `within_geofence` before capture.
2. On `/punch-in` or `/punch-out`:
   - Route validates image MIME/size (`<= 5 MB`) and checks today's `Attendance` record (`joinedload` single query) to reject duplicate punches (`409`) or missing punch-in (`400`) early.
   - `AttendanceService` loads `Employee` + `Branch` + `Organisation` in a single `joinedload` query, evaluates geofencing for `WFO` (`Branch` location/geofencing radius first, `Organisation` fallback, raising `403 OUT_OF_OFFICE_PREMISES` with distance meters), verifies registered `EmployeeFaceModel` embedding exists (`FaceNotFound`), runs InsightFace `buffalo_l` extraction, matches cosine similarity (`> 0.65`, raising `401 FACE_MISMATCH`), writes `Attendance` + saves image + writes `AttendanceEvidence` inside `UnitOfWork`.

### 7.2 Organisation Onboarding, Branch Sync & Employee Documents
- **Organisations & Default Roles**: `OrganisationService` creates `{PREFIX}-{6HEX}` code and runs `DefaultRolePermissionService` (`Admin: ["*"]`, `HR`, `Manager`, `Employee` dot-delimited permissions).
- **Branches**: Linked across employees, departments, teams, shifts, attendance, and payroll; supports full CRUD, verification, geofence updates, overview stats, soft delete, and restore.
- **Employee Documents**: Supports self-service and HR bulk/single uploads, `/download` (`FileResponse` with traversal guards), and cleanup on replacement or deletion.

---

## 8. API Endpoints Reference

### 8.1 Mounted Routers (`app/api/__init__.py` → `all_router` + Root/Metrics)

| Router / Prefix | Auth / Scope | Key Endpoints |
| :--- | :--- | :--- |
| **Root & Metrics** | Public | `GET /`, `GET /metrics` (Prometheus) |
| **`/auth`** ([auth_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/auth_api.py)) | Public (Bearer required on `/logout`) | `POST /otp-login`, `POST /otp-verify`, `PUT /refresh-access-token`, `POST /logout` |
| **`/employee/attendance`** ([attendance_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/attendance_api.py)) | Org Employee | `GET /distance`, `POST /punch-in`, `POST /punch-out`, `GET /today`, `GET /today-attendance`, `GET /self-attendance`, `GET /month-attendance` *(deprecated `/employee/month-attendance`)* |
| **`/organisation-user`** ([employee_self_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/employee_self_api.py)) | Org Employee | `GET /employee`, `GET /employee-profile-image`, `POST /employee-profile-image`, `POST /employee-face-register`, `POST /employee-face-verify` |
| **Employee Documents** ([employee_document_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/employee_document_api.py)) | Org Employee & Admin | `/organisation-user/documents*` (`upload`, `{type}`, `GET`, `{type}/download`, `DELETE {type}`) and `/employees/{employee_code}/documents*` |
| **`/leave-request`** ([leave_related_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/leave_related_api.py)) | Org Employee (`leave.self.request`) | `POST /request-leave`, `GET /leave-list` |
| **`/branch`** ([branch_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/branch_api.py)) | Org Auth | `POST /create-branch`, `GET /get-all-branches`, `GET /get-branch/{branch_id}`, `GET /overview/{branch_id}`, `PUT /update-branch/{branch_id}`, `PATCH /update-branch-status/{branch_id}`, `PATCH /verify-branch/{branch_id}`, `PATCH /update-geofencing/{branch_id}`, `PATCH /restore-branch/{branch_id}`, `DELETE /delete-branch/{branch_id}` |
| **`/shifts`** ([shift_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/shift_api.py)) | Org / System RBAC | `POST /`, `GET /`, `GET /{shift_id}`, `GET /organisation/{organisation_id}`, `PUT /{shift_id}`, `DELETE /{shift_id}` |
| **`/organisation-calendar`** ([organisation_calendar_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_calendar_api.py)) | Org / System RBAC | Calendar `POST`/`GET`/`PATCH /{organisation_id}`, Holidays `POST`/`GET`/`PATCH`, Work Schedule `POST`/`GET`/`PATCH` |
| **`/employees`** ([employee_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/employee_api.py)) | Org Admin (`employee.*`, `role.manager`) | `GET /create-employee-employeecode`, `POST /create-employee`, `GET /get-employee`, `GET /get-all-employees`, `PUT /update-employee-details/{employee_code}`, `PUT /update-employee-status/{employee_code}`, `DELETE /delete-employee/{employee_code}`, `POST /assign-role-to-employee` |
| **`/attendance-manage`** ([attendance_relate_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/attendance_relate_api.py)) | Org Admin (`attendance.*`) | `PATCH /update`, `GET /absent-list` *(deprecated `/abesent-list`)*, `POST /mark-absent`, `DELETE /delete-attendance` |
| **`/leave-management`** ([leave_request_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/leave_request_api.py)) | Org Admin (`leave.*`) | `GET /leave-approval/pending`, `pending/{employee_code}`, `approve/{department}`, `rejected`, `{department_name}`; `PUT /leave-update/{employee_code}`, `leave-approval/{employee_code}`, `leave-rejection/{employee_code}` |
| **`/department`** & **`/team`** | Org Admin (`department`, `department.view`) | Dept `GET`/`POST`/`PUT` (`/create-department` fixed); Team `GET /`, `POST /`, `PUT /`, `GET /search` |
| **`/organisation-role-management`** & **`/role`** | Org RBAC / System Perm | Org role CRUD & permission assignment; System `POST /role/create-permission` (`permission.create`) |
| **`/organisation`**, **`/organisation_admin`**, **`/user`**, **`/system-roles`**, **`/damage_controll`** | System Admin (`SYSTEM`) | Tenant onboarding/subscription patch, org-admin assignment, system user CRUD/status/role permissions, system roles & permissions CRUD, recovery tools |

### 8.2 Unmounted / Incomplete Modules
- **`subscription_manager_api.py`**: Empty file (no HTTP routes yet; only `PATCH /organisation/update_organisation_subcription` exists).
- **Payroll & Payslips HTTP APIs**: Handled asynchronously via Celery (`app/tasks/payroll_worker.py`); HTTP management/download routes are not yet exposed.
- **`testemailrouter.py`**: Removed from `all_router` in production mounts.

---

## 9. Background Tasks, Email & Storage

- **Celery & Redis Payroll** ([celery_app.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/celery_app.py), [payroll_worker.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/tasks/payroll_worker.py)): Broker `/ {REDIS_DB}`, beat schedule `"app.tasks.get_active_organisation"` every 5 minutes (`Asia/Kolkata`), computing LOP from absences and upserting `PayRoll`/`PaySlip` records; `publish_payroll_task` pushes stringified events to Redis stream `payroll_tasks`.
- **Email Service**: `fastapi-mail` (`EmailService`) with templates under `app/email_service/templates/` (`otp.html`, `welcome.html`, `leaveapprove.html`, `leaveReject.html`, `test.html`).
- **File Storage**: `LocalFileService` ([loacl_storage_implementation.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/utils/loacl_storage_implementation.py)) writes files safely under `uploads/` with path-traversal protection (`is_relative_to`) and resolves paths for authenticated `/download` responses.

---

## 10. Configuration, Seeding, Migrations & Deployment

### 10.1 Environment Variables ([config.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/core/config.py))
- **Database**: `DATABASE_URL` (automatically converted to `postgresql+asyncpg://` + async SSL `connect_args` for `async_engine`)
- **Security & CORS**: `SECRET_KEY`, `CORS_ORIGINS` (comma-separated origins)
- **SMTP Email**: `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM`, `MAIL_PORT`, `MAIL_SERVER`, `MAIL_FROM_NAME`, `MAIL_STARTTLS`, `MAIL_SSL_TLS`, `USE_CREDENTIALS`, `VALIDATE_CERTS`
- **Redis**: `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB`

### 10.2 Migrations & Seeding
- Run migrations: `alembic upgrade head` (18 versions in `migrations/versions/`).
- Master seeder: `python -m app.seeder.main_seeder` (plus `employee_face_seeder.py`).

### 10.3 Running Locally & with Docker
- **Local Server**: `uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`
- **Celery Worker & Beat**:
  - `celery -A app.celery_app.celery_app worker --loglevel=info`
  - `celery -A app.celery_app.celery_app beat --loglevel=info`
- **Docker Compose**: `docker compose up --build` starts `web` (`python:3.12-slim` non-root `appuser` running `uvicorn app.main:app`), `prometheus` (`9091`), `loki` (`3100`), and `alloy` (`12345`).

---

## 11. Testing, Load Testing & Logging

- **Unit & Route Tests** (`app/test/unit_test/`): 60+ pytest tests using mocked repositories/sessions covering auth, stateless JWT fast path, RBAC, geofencing, branches, documents, repo error logging, and Celery payroll logic (mock `insightface` if `~/.insightface/models` is sandbox-restricted).
- **Load Testing (`load_tests/`)**:
  - `seed_multi_org_load_data.py`: Seeds multi-org users (`LOAD_ORG_1`, `LOAD_ORG_2`, `LOAD_ORG_3`), exports stateless JWT tokens to `load_tests/test_users.json`, and supports `--cleanup-attendance` / `--reset`.
  - `run_option1_load_test.sh` & `run_capacity_test.sh`: Drive `k6` scripts `punch_load.js` (`p50`/`p95`/`p99` tracked) and `api_capacity_ramp.js` (`10 -> 150 VUs` on `/employee/attendance/distance`), capturing Prometheus `/metrics` before and after runs.
- **Logging**: Rotating 10 MB logs (`logs/app.log` `INFO+`, `logs/error.log` `ERROR+`, 5 backups) via [logging_config.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/core/logging_config.py).

---

## 12. Remaining Gaps & Integration Notes

1. **Missing `PermissionChecker` on Branch Routes**: [branch_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/branch_api.py) enforces JWT auth and `organisation_id` scoping, but route decorators do not yet require `branch.manage`.
2. **Unimplemented Endpoints**: `GET /organisation/list`, `/subscription/*` routes (`subscription_manager_api.py`), and HTTP endpoints for Payroll runs / PaySlips PDF downloads are not yet exposed.
3. **Stateless JWT Revocation Window**: `get_current_auth` trusts signed access JWTs for their 15-minute lifetime without hitting Postgres; permission or deactivation updates apply on next refresh or re-login.
4. **Remote DB Latency & InsightFace CPU**: Standard `/distance` scales to ~140 req/s peak across 150 VUs, while concurrent `/punch-in` CPU load (~1.8s CPU/request) safely handles ~20 VUs (`0%` error) without horizontal CPU scaling or releasing DB sessions prior to ONNX inference.
