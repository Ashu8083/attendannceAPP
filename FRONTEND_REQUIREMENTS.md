# Runamarga HRMS — Frontend Requirements Specification

> **Document Scope**: Comprehensive frontend functional, UI/UX, API integration, security, and data-contract requirements derived from a full static analysis of the `attendance-app` FastAPI backend codebase.
>
> **Backend Stack**: FastAPI · SQLAlchemy 2.0 · PostgreSQL · Redis · Celery · InsightFace (`buffalo_l`) · GeoPy · FastAPI-Mail

---

## Table of Contents

1. [Product Overview & User Personas](#1-product-overview--user-personas)
2. [Architecture, API Conventions & Error Handling](#2-architecture-api-conventions--error-handling)
3. [Authentication, Device Binding & RBAC](#3-authentication-device-binding--rbac)
4. [Portal & Navigation Architecture](#4-portal--navigation-architecture)
5. [Functional Requirements by Module](#5-functional-requirements-by-module)
   - [5.1 Authentication & Session Lifecycle](#51-authentication--session-lifecycle)
   - [5.2 Employee Self-Service: Profile & Face Biometrics](#52-employee-self-service-profile--face-biometrics)
   - [5.3 Employee Self-Service: Attendance & Geofencing](#53-employee-self-service-attendance--geofencing)
   - [5.4 Employee Self-Service: Leave Requests](#54-employee-self-service-leave-requests)
   - [5.5 Organisation Admin: Employee Management](#55-organisation-admin-employee-management)
   - [5.6 Organisation Admin: Attendance Management](#56-organisation-admin-attendance-management)
   - [5.7 Organisation Admin: Leave Approval Management](#57-organisation-admin-leave-approval-management)
   - [5.8 Organisation Admin: Departments & Teams](#58-organisation-admin-departments--teams)
   - [5.9 Organisation Admin: Roles & Permissions](#59-organisation-admin-roles--permissions)
   - [5.10 System Admin: Multi-Tenant Organisations, Users & System RBAC](#510-system-admin-multi-tenant-organisations-users--system-rbac)
   - [5.11 Unmounted / Partial / Planned Modules](#511-unmounted--partial--planned-modules)
6. [Data Dictionary & Exact Enum Values](#6-data-dictionary--exact-enum-values)
7. [Media, Hardware & Client Capabilities](#7-media-hardware--client-capabilities)
8. [Backend Readiness & Integration Blockers](#8-backend-readiness--integration-blockers)

---

## 1. Product Overview & User Personas

**Runamarga HRMS** is a multi-tenant SaaS Human Resource Management and Biometric/Geofenced Attendance application targeting **Web**, **Android**, and **iOS** clients (`DeviceType`: `"web"`, `"android"`, `"ios"`).

Based on `AccountType` (`SYSTEM` vs `ORGANISATION`) and seeded roles in [main_seeder.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/seeder/main_seeder.py), the frontend must serve **three distinct operational experiences**:

| Persona | Account Type | Seeded Role(s) | Primary Responsibilities |
| :--- | :--- | :--- | :--- |
| **Platform / System Admin** | `SYSTEM` | `SYSTEM_ADMIN`, `SYSTEM_MANAGER`, `SYSTEM_ACCOUNTANT` | Provision tenant organisations, assign org admins, manage system users, system roles/permissions, and tenant subscriptions. |
| **Organisation Admin / HR / Manager** | `ORGANISATION` | `ORGANISATION_ADMIN`, `HR_MANAGER`, `MANAGER`, custom org roles | Onboard/manage employees, manage departments/teams/roles, review & update attendance, mark absentees, approve/reject leaves, manage shifts/calendar/payroll (when enabled). |
| **Employee (End User)** | `ORGANISATION` | `EMPLOYEE` (or any org user with an `employee_id`) | OTP login, register face biometrics, upload profile photo, GPS + selfie punch-in/punch-out, view daily & monthly attendance, apply/track leaves, view profile. |

---

## 2. Architecture, API Conventions & Error Handling

### 2.1 Base URL, Static Media & CORS

- **Health Check**: `GET /` → returns `{"message": "FastAPI Server"}` (defined in [main.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/main.py)).
- **Static Uploads Mount**: `GET /uploads/<relative_path>` serves uploaded attendance snapshots and employee profile pictures from the `uploads/` directory.
  - Attendance images resolve to `/uploads/organisations/{organisation_id}/attendance/{YYYY}/{MM}/{DD}/{employee_code}_{attendance_id}_{CHECKIN|CHECKOUT}.jpg`
  - Profile images resolve to `/uploads/organisations/{organisation_id}/branches/employees/{employee_code}/profile/profile.{ext}`
- **CORS**: Configured in [main.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/main.py) with `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]`.
- **Public vs Protected Routers**: All routers in `all_router` except `auth_router` (`/auth/*`) and `GET /` require a valid `Authorization: Bearer <access_token>` header via `get_current_auth` ([auth_dependency.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/dependancy/auth_dependency.py)).

### 2.2 Response Envelopes (Inconsistencies to Handle in HTTP Client)

The backend uses `CommonJSONResponse` ([response_helper.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/core/response_helper.py)) as the default response class for mounted routers, **but** several endpoints explicitly return `JSONResponse` with differing top-level keys. The frontend API client must normalize these responses:

1. **Standard `CommonJSONResponse` Envelope**:
   ```json
   {
     "success": true,
     "message": "Request successful",
     "data": { }
   }
   ```
2. **Auth `/auth/otp-verify` and `/auth/refresh-access-token` (`JSONResponse`)**:
   Uses `"auth"` instead of `"data"`:
   ```json
   {
     "success": true,
     "message": "Verified",
     "auth": {
       "access_token": "...",
       "refresh_token": "...",
       "token_type": "Bearer",
       "expires_in": 3600,
       "permission_list": ["attendance.punch", "employee.view"]
     }
   }
   ```
3. **Auth `/auth/otp-login` and `/auth/logout` (`JSONResponse`)**:
   Returns `{"success": true, "message": "..."}` with no `data` field.
4. **Organisation API (`/organisation/*`) Quirk**:
   In [organigastion_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/organigastion_api.py), `CommonJSONResponse(content=organisation.json(), ...)` passes a serialized JSON string (and `create` returns a tuple `(organisation, default_role_permission)`). Frontend client should guard against stringified JSON or coordinate backend cleanup.

### 2.3 Error Response Formats

All exceptions are formatted by [exception_handaler.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/exceptions/exception_handaler.py):

| Error Type | HTTP Status | JSON Payload |
| :--- | :--- | :--- |
| **`AppException`** (domain errors) | `400`, `401`, `403`, `404`, `409` | `{"success": false, "error": {"code": "<ERROR_CODE>", "message": "<human message>"}}` |
| **`RequestValidationError`** | `422` | `{"success": false, "error": {"code": "VALIDATION_ERROR", "details": [ ...pydantic errors... ]}}` |
| **`HTTPException`** | `4xx` | `{"success": false, "error": {"code": "HTTP_ERROR", "message": "<detail>"}}` |
| **Unhandled Exception** | `500` | `{"success": false, "error": {"code": "INTERNAL_SERVER_ERROR", "message": "Something went wrong."}}` |

**Notable Domain Error Codes** ([custom_exception.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/exceptions/custom_exception.py)):
- Auth/Token: `OTP_INVALID` (401), `MISSING_BARRER_TOKEN` (401), `MISSING_AUTHORIZATION_HEADER` (401), `AccessTokenExpired` (401, empty `error_code` unless set), `TokenInValid` (403), `Forbidden` (403).
- Users/Org/Employee: `USER_NOT_FOUND` (404), `EMAIL_ALREADY_EXISTS` (409), `ORGANISATION_NOT_FOUND` (404), `ORGANISATION_ALREADY_EXIST` (409), `EMPLOYEE_NOT_FOUND` (404), `EMPLOYEE_ALREADY_EXISTS` (409), `EMPLOYEE_IS_INACTIVE` (409).
- Attendance/Location/Face: `ATTENDANCE_NOT_FOUND` (404), `ATTENDANCE_ALREDY_TAKEN` (409), `NOT_ATTENDANCE_RECORD_NOT_FOUND` (404), `ALREADY_PUNCH_IN` (409), `ALREADY_PUNCH_OUT` (409), `NOT_PUNCH_IN` (404), `EmployeeNotInOfficePremises` (401, `error_code: ""`, message `"Not in Office Premises"`), `FACE_NOT_DETECT` (404), `NOT_FOUND` (404 for `FaceNotFound` / `FaceDoseNotMatch`).
- RBAC: `ROLE_NOT_FOUND` (404), `DUPLICATE_RECORD` (409), `DULICATE_RECORD` (404 for `PermissionNotFound`), `PERMISSION_NOT_FOUND` (409 for `PermissionAlreadyExist`).

---

## 3. Authentication, Device Binding & RBAC

### 3.1 Passwordless OTP + Device Binding

The system uses **email-based 6-digit OTP authentication** (no password login endpoint is exposed):
1. User enters email → `POST /auth/otp-login` (form-encoded `email`).
2. User enters 6-digit numeric OTP → `POST /auth/otp-verify` with device metadata (`device_type`, `device_unique_id` UUID, `firebaseFCM_token`).
3. Backend returns `access_token`, `refresh_token`, and `permission_list`.

**Token Lifetimes & Client Storage Requirements** ([jwt_handler.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/security/jwt_handler.py)):
- **Access Token**: HS256 JWT with `ACCESS_TOKEN_EXPIRE_MINUTES = 15`.
  - Claims inside JWT: `user_id`, `system_role` (`"SYSTEM"` or `"ORGANISATION"`), `organisation_id`, `employee_id`, `token_type: "access"`, `exp`.
  - *Note*: `AuthResponse.expires_in` is hardcoded to `3600` in [auth_service.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/auth_service.py), even though the JWT actually expires in **15 minutes (900 seconds)**. The frontend **must** decode the JWT `exp` claim and/or reactively refresh on `401`.
- **Refresh Token**: HS256 JWT with `REFRESH_TOKEN_EXPIRE_DAYS = 7`. Single-use rotation: calling `PUT /auth/refresh-access-token` revokes the previous refresh token in DB and issues a new pair.
- **Persistent Device Identity**: Frontend must generate and persist a valid **UUIDv4** (`device_unique_id`) per browser/app installation (e.g., `localStorage` on web, Keychain/EncryptedSharedPreferences on mobile) and obtain a `firebaseFCM_token` (or non-empty fallback token on web if push notifications are declined, since `firebaseFCM_token: str` is required).

### 3.2 Role-Based Access Control (RBAC)

The frontend should drive navigation visibility, route guards, and action buttons using:
1. Decoded JWT `system_role` (`"SYSTEM"` vs `"ORGANISATION"`) and `employee_id` presence.
2. `permission_list` returned in `AuthResponse`.

**Seeded System Permissions** (`SYSTEM` scope):
- `system.all`
- `organisation.create`, `organisation.view`, `organisation.update`, `organisation.delete`
- `admin.manager`
- `system_role.create`, `system_role.view`, `system_role.delete`, `system_role.permission.assign`, `system_role.permission.view`
- `permission.create`, `permission.view`
- `subscription.manage`

**Seeded Organisation Permissions** (`ORGANISATION` scope):
- `organisation.admin`
- `employee.create`, `employee.view`, `employee.update`, `employee.delete`
- `department.create`, `department.view`, `department.update`, `department`
- `attendance.view`, `attendance.update`, `attendance.punch`
- `leave.request.view`, `leave.self.request`, `leave.view`, `leave.approve`, `leave.reject`, `leave.update`
- `role.manager`, `role.view`
- `shift.manage`, `branch.manage`

> [!WARNING]
> **Critical Backend RBAC Mismatch**:
> 1. `PermissionChecker` ([permission_check.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/auth/permission_check.py)) reads `request.state.auth.account_scope`, whereas `AuthContext` ([auth_cntx.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/auth/auth_cntx.py)) defines `system_role` (no `account_scope` attribute), causing an `AttributeError` (500) on every permission-protected endpoint until fixed on backend.
> 2. `DefaultRolePermissionService` ([defult_role_permission.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/role_services/defult_role_permission.py)) uses colon-delimited names (e.g. `employee:view`) while `main_seeder.py` and API routes use dot-delimited names (e.g. `employee.view`).

---

## 4. Portal & Navigation Architecture

```mermaid
flowchart TD
    Auth["/login (OTP Login & Verify)"] --> CheckScope{"JWT system_role?"}
    CheckScope -- "SYSTEM" --> SysDash["System Admin Portal"]
    CheckScope -- "ORGANISATION" --> OrgShell["Organisation Portal"]

    SysDash --> SysOrgs["Organisations & Subscriptions"]
    SysDash --> SysAdmins["Org Admin Provisioning"]
    SysDash --> SysUsers["System Users"]
    SysDash --> SysRoles["System Roles & Permissions"]

    OrgShell --> EmpSelf["Employee Self-Service"]
    OrgShell --> OrgAdmin["Org Management (Permission-Gated)"]

    EmpSelf --> EmpHome["Dashboard & Punch In/Out"]
    EmpSelf --> EmpHist["Attendance Calendar & History"]
    EmpSelf --> EmpLeave["My Leaves & Apply Leave"]
    EmpSelf --> EmpProfile["Profile & Face Registration"]

    OrgAdmin --> AdminEmp["Employees Directory & Onboarding"]
    OrgAdmin --> AdminAtt["Attendance Regularization & Absentees"]
    OrgAdmin --> AdminLeave["Leave Approvals"]
    OrgAdmin --> AdminDept["Departments & Teams"]
    OrgAdmin --> AdminRoles["Org Roles & Permissions"]
    OrgAdmin --> AdminFuture["Planned: Shifts, Calendar, Branches, Payroll"]
```

---

## 5. Functional Requirements by Module

### 5.1 Authentication & Session Lifecycle

**Screens / UI States**:
1. **Login Screen (Email Entry)**:
   - Email input with validation (`EmailStr`).
   - "Send OTP" CTA with loading spinner and error banner (`USER_NOT_FOUND` 404).
2. **OTP Verification Screen**:
   - Displays target email + "Change email" back link.
   - 6-digit OTP input (`otp: string`), resend OTP countdown timer (re-calls `/auth/otp-login`).
   - Collects/attaches `user_device` payload (`device_type`, `device_unique_id`, `firebaseFCM_token`).
   - On success: stores `access_token`, `refresh_token`, `permission_list`, decodes JWT claims, and routes to System or Organisation dashboard.
3. **Silent Token Refresh (Background Interceptor)**:
   - On `401` / expired JWT `exp`: queue concurrent requests, call `PUT /auth/refresh-access-token`, update stored tokens & `permission_list`, retry failed request. On refresh failure, clear session and redirect to `/login`.
4. **Logout Action**:
   - Calls `POST /auth/logout` with query params `user_email` and `device_unique`, clears local storage/session, redirects to `/login`.

**API Contracts** ([auth_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/auth_api.py)):

| Action | Method & Path | Request Payload | Response |
| :--- | :--- | :--- | :--- |
| Request OTP | `POST /auth/otp-login` | `application/x-www-form-urlencoded` or `multipart/form-data`: `email` (string) | `{"success": true, "message": "OTP sent successfully"}` |
| Verify OTP | `POST /auth/otp-verify` | JSON: `{ "otp": "123456", "user_email": "a@b.com", "user_device": { "device_type": "web", "device_unique_id": "<uuid>", "firebaseFCM_token": "<str>" } }` | `{"success": true, "message": "Verified", "auth": AuthResponse}` |
| Refresh Token | `PUT /auth/refresh-access-token` | JSON: `{ "user_email": "a@b.com", "refresh_token": "...", "device_unique_id": "<uuid>", "device_type": "web", "fcm_token": "<str>" }` | `{"success": true, "message": "Refreshed access token", "auth": AuthResponse}` |
| Logout | `POST /auth/logout` | Query: `user_email`, `device_unique` + `Bearer` token | `{"success": true, "message": "Logged out"}` |

---

### 5.2 Employee Self-Service: Profile & Face Biometrics

**User Flows & UI Requirements**:
1. **My Profile View**:
   - Displays `full_name`, `email_service` (note key typo in [employee_services.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/service/employee_services.py#L206-L234) vs `EmployeeResponse.email`), `employee_code`, `department`, `designation`, `join_date`, `dob`, `address`, `city`, `state`, and `profile_picture` loaded via `/uploads/{profile_picture}`.
2. **Profile Picture Upload**:
   - File picker restricted client-side to `.jpg`, `.jpeg`, `.png`, `.webp` (`image/jpeg`, `image/png`, `image/webp`); reject 0-byte files.
   - Uploads via `multipart/form-data` field `image`.
3. **Biometric Face Registration (Onboarding Gate)**:
   - Before an employee can punch in/out with face verification, they must enroll their face.
   - Live camera preview (WebRTC `getUserMedia` or native mobile camera) with framing guide ("Look directly at the camera, good lighting, single face only").
   - Captures JPEG/PNG snapshot and sends as `image_file` to `POST /organisation-user/employee-face-register`.
   - Handles `FACE_NOT_DETECT` / `NOT_FOUND` (404 when no face detected in image) with clear retry prompt.
4. **Face Verification Test (Optional Diagnostic / Pre-check)**:
   - Calls `POST /organisation-user/employee-face-verify` with `image_file`, displays returned `face_similarity` (`-1.0` to `1.0`) and `confidence` (`0–100%`). Threshold for attendance match is `> 0.65`.

**API Contracts** ([employee_self_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/employee_self_api.py)):

| Action | Method & Path | Request | Response |
| :--- | :--- | :--- | :--- |
| Get Self Profile | `GET /organisation-user/employee` | Bearer Auth | `CommonJSONResponse` with employee profile dict |
| Get Profile Image URL | `GET /organisation-user/employee-profile-image` | Bearer Auth | `CommonJSONResponse` with image path |
| Upload Profile Image | `POST /organisation-user/employee-profile-image` | Multipart `image` (JPG/PNG/WEBP) | `{"message": "Profile image uploaded successfully", "path": "..."}` |
| Register Face | `POST /organisation-user/employee-face-register` | Multipart `image_file` | `{"success": true, "message": "Face successfully registered"}` (201) |
| Verify Face | `POST /organisation-user/employee-face-verify` | Multipart `image_file` | `{"success": true, "data": {"face_similarity": 0.89, "confidence": 94.5}}` |

---

### 5.3 Employee Self-Service: Attendance & Geofencing

**User Flows & UI Requirements**:
1. **Today's Attendance Widget**:
   - On dashboard load, fetches `GET /employee/attendance/today` (alias `/today-attendance`).
   - **States**:
     - `404` ("No attendance record found for today") → Show **Punch In** CTA.
     - `is_punchin === true && is_punchout === false` → Show punch-in timestamp, `work_mode` badge (`WFO`/`WFH`), evidence photo thumbnail, and **Punch Out** CTA.
     - `is_punchout === true` → Show completed shift summary (in/out times, calculated duration on client, `status` badge).
2. **Punch In / Punch Out Flow**:
   - Step 1: Request browser/device GPS coordinates (`employee_latitude`, `employee_longitude`). Show permission rationale if denied.
   - Step 2: Open live camera (prefer front/selfie camera, disallow gallery upload for anti-spoofing UX) and capture `face_image`.
   - Step 3: Submit `POST /employee/attendance/punch-in` or `/punch-out`.
   - **Geofencing Rule**: If employee's `work_mode === "WFO"`, backend validates geodesic distance against organisation coordinates (`latitude`, `longitude`, `allowed_radius` default 100). On `401` ("Not in Office Premises"), show clear distance/premises warning.
   - **Face Verification Rule**: Cosine similarity must exceed `0.65`; on `404` ("face not match" / "Employee Face not Found"), prompt retry or face registration.
3. **Date Lookup**:
   - Date picker calling `GET /employee/attendance/self-attendance?attendance_date=YYYY-MM-DD` (backend accepts `YYYY-MM-DD`, `DD/MM/YYYY`, `DD-MM-YYYY`, `YYYY/MM/DD`, `MM/DD/YYYY`).
4. **Monthly Attendance History & Evidence Viewer**:
   - Month (`1–12`) & Year (`>= 2020`) selector + pagination (`page >= 1`, `page_size` `1–100`).
   - Table/calendar view showing `attendance_date`, `punchin_time`, `punchout_time`, and clickable thumbnails for `punchin_face_profile` and `punchout_face_profile` (`/uploads/{path}`).

**API Contracts** ([attendance_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/attendance_api.py)):

| Action | Method & Path | Request | Response |
| :--- | :--- | :--- | :--- |
| Punch In | `POST /employee/attendance/punch-in` | Query: `employee_latitude` (float), `employee_longitude` (float); Multipart: `face_image` | `201`: `{punchin_time, punchout_time, face_profile}` (or `400` if already punched) |
| Punch Out | `POST /employee/attendance/punch-out` | Query: `employee_latitude` (float), `employee_longitude` (float); Multipart: `face_image` | `200`: `{punchin_time, punchout_time, face_profile}` (or `400` if not punched in) |
| Today's Attendance | `GET /employee/attendance/today` (or `/today-attendance`) | Bearer Auth | `200` with `{punchin_time, punchout_time, face_profile, is_punchin, is_punchout, status, work_mode, attendance_date}` or `404` |
| Attendance by Date | `GET /employee/attendance/self-attendance` | Query: `attendance_date` (string date) | `200` with same shape as `/today` or `404` |
| Monthly Attendance | `GET /employee/attendance/employee/month-attendance` | Query: `month` (1-12), `year` (>=2020), optional `page`, `page_size` (1-100) | `EmployeeAttendanceMonthResponse`: `{data: [...], page, page_size, total}` |

---

### 5.4 Employee Self-Service: Leave Requests

**User Flows & UI Requirements**:
1. **Apply for Leave Modal/Page**:
   - Date range picker (`start_date`, `end_date`; validate `end_date >= start_date` client-side).
   - Reason textarea (`minLength=5`, `maxLength=300`).
2. **My Leave History Table**:
   - Filterable by status (`PENDING`, `APPROVED`, `REJECTED`).
   - Columns: Date Range, Reason, Status badge, Approved By, Approved At.

**API Contracts** ([leave_related_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_user_api/leave_related_api.py)):

| Action | Method & Path | Request | Response |
| :--- | :--- | :--- | :--- |
| Apply Leave | `POST /leave-request/request-leave` | JSON `LeaveCreate`: `{start_date, end_date, reason}` | `LeaveResponse`: `{id, start_date, end_date, reason, status, approved_by, approved_at}` |
| List My Leaves | `GET /leave-request/leave-list` | Bearer Auth (Permission: `leave.self.request`) | List of leave records (currently typed `response_model=LeaveResponse` on backend; see Section 8) |

---

### 5.5 Organisation Admin: Employee Management

**Required Permissions**: `employee.view`, `employee.create`, `employee.update`, `employee.delete`.

**User Flows & UI Requirements**:
1. **Employee Directory Table**:
   - Displays all organisation employees (`GET /employees/get-all-employees`), searchable/filterable client-side, with status badges (`ACTIVE`, `SUSPENDED`, `DELETE`).
2. **Employee Detail Drawer / Page**:
   - Fetches by `employee_code` (`GET /employees/get-employee?employee_code=...`).
   - Allows editing personal details (`dob`, `gender`, `marital_status`, `address`, `city`, `state`) and toggling status (`ACTIVE`, `SUSPENDED`, `DELETE`).
   - Allows assigning an organisation role (`POST /employees/assign-role-to-employee?employee_code=...&role_name=...`).
3. **Create Employee Wizard / Form**:
   - Auto-generate next `employee_code` button (`GET /employees/create-employee-employeecode`, returns e.g. `"EMP002"`).
   - Form fields (`CreateEmployee`):
     - Account & Job: `full_name`, `email`, `employee_code`, `employee_status`, `department` (string name), `designation`, `join_date` (`YYYY-MM-DD`).
     - Personal Details (`employee_details`): `dob`, `gender`, `marital_status`, `address`, `city`, `state`.
   - Submits to `POST /employees/create-employee` (triggers async welcome email).

**API Contracts** ([employee_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/employee_api.py)):

| Action | Method & Path | Request |
| :--- | :--- | :--- |
| Generate Employee Code | `GET /employees/create-employee-employeecode` | Bearer Auth |
| Create Employee | `POST /employees/create-employee` | JSON `CreateEmployee` |
| List All Employees | `GET /employees/get-all-employees` | Permission: `employee.view` |
| Get Employee Details | `GET /employees/get-employee` | Query: `employee_code`; Permission: `employee.view` |
| Update Employee Details | `PUT /employees/update-employee-details/{employee_code}` | JSON `EmployeeDetailsUpdate`; Permission: `employee.update` |
| Update Employee Status | `PUT /employees/update-employee-status/{employee_code}` | JSON `EmployeeStatusUpdate`; Permission: `employee.update` |
| Delete Employee | `DELETE /employees/delete-employee/{employee_code}` | Permission: `employee.delete` (currently unimplemented stub) |
| Assign Role to Employee | `POST /employees/assign-role-to-employee` | Query: `employee_code`, `role_name` |

---

### 5.6 Organisation Admin: Attendance Management

**Required Permissions**: `attendance.view`, `attendance.update`.

**User Flows & UI Requirements**:
1. **Daily Absentee Monitor**:
   - Date picker (`attendance_date`) calling `GET /attendance-manage/abesent-list` (note exact route spelling).
   - Displays list of `employee_code` strings who do not have a `PRESENT` record for that date.
   - Quick-action button on each row: **"Mark Absent"** (`POST /attendance-manage/mark-absent?employee_code=...&attendance_date=...`).
2. **Attendance Regularization / Correction Modal**:
   - Allows HR/Admins to update an existing attendance record for a given `employee_code` + `date`: change `status` (`PRESENT`, `ABSENT`, `LEAVE`), `punchin_time`, `punchout_time`, or `work_mode` (`WFO`, `WFH`).

**API Contracts** ([attendance_relate_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/attendance_relate_api.py)):

| Action | Method & Path | Request |
| :--- | :--- | :--- |
| Update Attendance | `PATCH /attendance-manage/update` | JSON `AttendanceUpdate`: `{employee_code, date, status?, punchin_time?, punchout_time?, work_mode?}` |
| List Absent Employees | `GET /attendance-manage/abesent-list` | Query: `attendance_date` (flexible date) |
| Mark Employee Absent | `POST /attendance-manage/mark-absent` | Query: `employee_code`, `attendance_date` |
| Delete Attendance | `DELETE /attendance-manage/delete-attendance` | Stub endpoint (returns `null`) |

---

### 5.7 Organisation Admin: Leave Approval Management

**Required Permissions**: `leave.view`, `leave.approve`, `leave.reject`, `leave.update`.

**Intended UI Screens**:
- Pending Leave Queue (org-wide, per-employee, or per-department filter).
- Approve / Reject action modal.

**API Contracts** ([leave_request_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/leave_request_api.py)):

| Action | Method & Path | Status in Backend |
| :--- | :--- | :--- |
| Get Pending Leaves (Org) | `GET /leave-management/leave-approval/pending` | Implemented (calls `get_pending_leaves` — note service method name mismatch `get_pending_leave`) |
| Get Pending Leaves (Employee) | `GET /leave-management/leave-approval/pending/{employee_code}` | Implemented (has `request.state.organisation_id` typo) |
| Get Leaves by Department | `GET /leave-management/leave-approval/{department_name}` | Implemented (permission typo `leave.veiw`) |
| Get Approved / Rejected / Update / Approve Leave | `GET .../approve/{department}`, `GET .../rejected`, `PUT /leave-update/{employee_code}`, `PUT /leave-approval/{employee_code}` | **Stubs** returning empty `LeaveRequest()` |

---

### 5.8 Organisation Admin: Departments & Teams

**Required Permissions**: `department` (for department routes); no `PermissionChecker` on team routes yet.

**API Contracts**:
- **Departments** ([department_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/department_api.py)):
  - `GET /department/get-all-department` → returns list of departments (`name`, `derpartment_status`).
  - `GET /department/get-department/{department_name}` → returns single department.
  - `POST /department/create-department}` *(note literal trailing `}` in URL path)* → body `{"name": "..."}`.
  - `PUT /department/department` (soft delete) → query `department_name`.
- **Teams** ([team_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/team_api.py)):
  - `GET /team/` → query `team_id` (UUID) — *note: collides with a second `GET /team/` search route in the same file*.
  - `POST /team/` → body `CreateTeam`: `{name, department_id, team_head, description?, is_activated}`.
  - `PUT /team/` → query `team_id`, body `UpdateTeam`.

---

### 5.9 Organisation Admin: Roles & Permissions

**Required Permissions**: `role.view`, `role.manager`.

**User Flows & UI Requirements**:
1. **Roles List & Creation**:
   - View all organisation roles (`GET /organisation-role-management/get-all-role`).
   - Create custom role (`POST /organisation-role-management/create-role` with `{name, description}`).
2. **Permission Matrix Editor**:
   - Fetch all assignable org permissions (`GET /organisation-role-management/get-all-permissions`).
   - Fetch currently assigned permissions for a role (`GET /organisation-role-management/roles/{role_name}/permissions`).
   - Checkbox matrix to assign permissions (`POST /organisation-role-management/assign-permission-role/{role_name}/permissions` with `ListOFPermissions`).
3. **Create Permission Utility** ([role_permission_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/role_permission_apis/role_permission_api.py)):
   - `POST /role/create-permission` → `{name, description, scope: "ORGANISATION" | "SYSTEM", assignable: bool}`.

---

### 5.10 System Admin: Multi-Tenant Organisations, Users & System RBAC

**Target Persona**: `AccountType.SYSTEM` (`SYSTEM_ADMIN`, `SYSTEM_MANAGER`, `SYSTEM_ACCOUNTANT`).

**User Flows & UI Requirements**:
1. **Organisation Management** ([organigastion_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/organigastion_api.py)):
   - **Onboard Organisation**: `POST /organisation/create` with `{organisation_name, organisation_code, organisation_email, organisation_status, organisation_phone, organisation_address}` (backend overrides/generates `organisation_code` as `{PREFIX}-{6HEX}` and seeds default org roles).
   - **Inspect Organisation**: `GET /organisation/get_organisation/{organisation_code}`.
   - **Update Organisation Status**: `PATCH /organisation/update_organisation/{organisation_code}`.
   - **Update Subscription**: `PATCH /organisation/update_organisation_subcription` *(stub)*.
   - *Gap*: No `GET /organisation/list` endpoint exists yet; UI must track/search by `organisation_code` until a list endpoint is added.
2. **Organisation Admin Provisioning** ([organisation_admin_manager.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/organisation_admin_manager.py)):
   - `POST /organisation_admin/create-organisation-admin/{organisation_code}` → creates admin user & employee record and sends welcome email.
   - `PUT /organisation_admin/assign-admin/{organisation_id}` → query `employee_code`, `organisation_code`.
   - `POST /organisation_admin/create-employee-existing-user` *(stub)*.
3. **System User Management** ([user_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/user_api.py)):
   - `POST /user/create-user` (`UserCreation`: `full_name`, `email`, `organisation_code?`, `role_name`, `account_type`).
   - `GET /user/get-user/{user_email}`.
   - `GET /user/get-user-by-account-scope?account_scope=SYSTEM|ORGANISATION`.
   - `POST /user/assign-user-role?user_id=...&user_role=...`.
   - `PUT /user/update-user`, `GET /user/user-status`, `POST /user/get_user_role_permissions` *(stubs)*.
4. **System Roles & Permissions** ([system_role_permission_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/system_role_permission_api.py)):
   - `GET /system-roles`, `POST /system-roles/create-role`, `GET /system-roles/{role_name}`, `DELETE /system-roles/{role_name}`.
   - `POST /system-roles/{role_name}/permissions`, `GET /system-roles/{role_name}/permissions`, `GET /system-roles/permissions/all`.
5. **Damage Control / Recovery** ([employee_API.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/employee_API.py)):
   - `POST /damage_controll/add-exiting-employee` (query `organisation_code`, `user_email` + JSON `CreateEmployeeDetails`).
   - `POST /damage_controll/generate-employee-code?organisation_code=...`.

---

### 5.11 Unmounted / Partial / Planned Modules

The database models, schemas, and background workers define **five major feature areas** that are **not yet wired into `all_router` in [app/api/__init__.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/__init__.py)**. Frontend designs/routes for these should be built behind feature flags until backend routers are completed and mounted:

| Module | Backend Assets Present | Missing / Incomplete |
| :--- | :--- | :--- |
| **Branches & Geofence Zones** | `Branch` model ([branches.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/models/branches.py)), `UpdateBranch`/`SearchFilters` schemas, `branch_repo.py` | No API router exists. Needed for multi-branch geofencing (`latitude`, `longitude`, `geofencing` radius, `grace_period`, `total_number_of_paid_leaves`). |
| **Shifts** | `Shift` model, `shift_schema.py`, `ShiftService`, [shift_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_admin_api/shift_api.py) (`/shifts/*`) | `shift_api.router` is **not** imported/added to `all_router`. Also `Shift` model requires `branch_id`, `break_time_minutes`, `break_type` which `ShiftCreate` schema omits. |
| **Organisation Calendar, Holidays & Work Schedule** | Models (`OrganisationCalendar`, `Holidays`, `OrganisationWorkSchedule`), schemas, service, [organisation_calendar.api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/organisation_calendar.api.py) | Router is **not** in `all_router` and has `Depends(get_db)`/import mismatches. |
| **Subscriptions** | `Subscription` model & enums, `subscription_schema.py` | [subscription_manager_api.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/api/system_admin_api/subscription_manager_api.py) is **empty (0 bytes)**. |
| **Payroll, Salary Structures & Payslips** | Models (`PayRoll`, `PaySlip`, `EmployeeSalaryStructure`, `SalaryComponent`, `OrganisationPayrollRule`), schemas, Celery tasks ([payroll_worker.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/tasks/payroll_worker.py), [scheduler.py](file:///Volumes/Project/RunamargaHRMS_Project%20/attendance-app/app/tasks/scheduler.py)) | **No HTTP API routers** exist yet for viewing/approving payroll runs, configuring payroll rules, managing employee salary structures/components, or downloading payslip PDFs (`pdf_url`). |
| **Employee Documents** | `EmployeeDocuments` model & `CreateEmployeeDocument` schema (`photo_url`, `aadhaar_document_url`, `pan_document_url`, `resume_url`) | No upload/download API routes exist yet. |

---

## 6. Data Dictionary & Exact Enum Values

Frontend TypeScript types / Zod schemas **must match the exact string literals** below (note intentional or legacy typos in backend enums):

| Enum | File | Exact Values |
| :--- | :--- | :--- |
| `AccountType` / `RoleScops` / `UserScope` | `scops.py`, `role_enums.py` | `"SYSTEM"`, `"ORGANISATION"` |
| `PermissionScopEnumUpdate` | `permission_scop.py` | `"ORGANISATION"`, `"SYSTEM"` |
| `DeviceType` | `device_type_enum.py` | `"android"`, `"ios"`, `"web"` |
| `UserStatus` | `user_status_enums.py` | `"ACTIVE"`, `"SUSPENDED"`, `"DELETED"` |
| `OrganizationStatus` | `organissation_status_enums.py` | `"ACTIVE"`, `"SUSPENDED"` |
| `EmployeeStatus` | `employee_status.py` | `"ACTIVE"`, `"SUSPENDED"`, `"DELETE"` *(note `DELETE`, not `DELETED`)* |
| `WorkMode` | `work_mode.py` | `"WFH"`, `"WFO"` |
| `AttendanceStatus` | `attandance_status.py` | `"PRESENT"`, `"ABSENT"`, `"LEAVE"` |
| `TypeAttendance` | `attandance_status.py` | `"CHECKIN"`, `"CHECKOUT"` |
| `LeaveStatus` | `leave_status.py` | `"PENDING"`, `"APPROVED"`, `"REJECTED"` |
| `DepartmentStatusEnum` | `departement_status.py` | `"ACTIVATE"`, `"DEACTIVATE"`, `"DELETED"` |
| `GenderEnum` | `gender_enum.py` | `"male"`, `"female"`, `"other"` *(note class inherits `(Enum, str)` in Python)* |
| `MaritalStatus` | `marital_status.py` | `"SINGLE"`, `"MARRIED"`, `"UNMARRIED"` |
| `HolidayType` | `calender_enums.py` | `"NATIONAL"`, `"ORGANIZATION"`, `"OTHER"` |
| `HolidayStatus` | `calender_enums.py` | `"CANCELED"`, `"SUSPENDED"`, `"ACTIVE"` |
| `PayrollStatus` | `pay_roll_eums.py` | `"DRAFT"`, `"PENDING"`, `"PROCESSING"`, `"PROCESSED"`, `"COMPLETED"`, `"FAILED"`, `"REJECTED"` |
| `PayRollPeriod` | `pay_roll_eums.py` | `"DAILY"`, `"WEEKLY"`, `"MONTHLY"`, `"YEARLY"`, `"UNKNOWN"` |
| `SalaryComponentEnum` | `salary_component_enum.py` | `"DEDUCTION"`, `"EARRING"` *(note spelling `EARRING`)* |
| `SubscriptionTypeORG` | `subcription_type.py` | `"FREEMIUM"`, `"BASIC"`, `"PREMIMUM"` *(note spelling `PREMIMUM`)* |
| `SubscriptionDuratioORG` | `subcription_type.py` | `"UNDFIND"`, `"YEARLY"`, `"MONTHLY"` *(note spelling `UNDFIND`)* |
| `SubscriptionStatusORG` | `subcription_type.py` | `"ACTIVE"`, `"EXPIRED"`, `"SUPRNDED"` *(note spelling `SUPRNDED`)* |

---

## 7. Media, Hardware & Client Capabilities

1. **Camera & Biometric Capture (Web & Mobile)**:
   - Require live camera stream (`navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" } })` on Web; native camera module on Android/iOS).
   - Capture high-contrast frontal portrait frames (`image/jpeg` recommended) for `/organisation-user/employee-face-register`, `/organisation-user/employee-face-verify`, `/employee/attendance/punch-in`, and `/employee/attendance/punch-out`.
   - Profile picture upload supports `image/jpeg`, `image/png`, `image/webp`.
2. **Geolocation (GPS)**:
   - Required for `WFO` punch-in and punch-out (`employee_latitude`, `employee_longitude`).
   - Request high-accuracy positioning (`enableHighAccuracy: true`) and handle denied/unavailable location states gracefully before submitting attendance.
3. **Push Notifications (FCM)**:
   - `firebaseFCM_token` is required in both `/auth/otp-verify` and `/auth/refresh-access-token`.
   - Mobile clients should integrate Firebase Cloud Messaging; Web clients should integrate Firebase Web Push or send a deterministic placeholder when notifications are unsupported/denied.
4. **Timezone & Date Formatting**:
   - Celery payroll scheduler defaults to `Asia/Kolkata` (`enable_utc=True`).
   - Attendance punch-in/out times are stored as naive `TIME` (`datetime.now().time()`), and `attendance_date` as `DATE`. Display times consistently with backend timezone expectations and format query dates as `YYYY-MM-DD`.

---

## 8. Backend Readiness & Integration Blockers

Frontend development should proceed with mocked/typed adapters for items below while coordinating these backend fixes before QA/staging integration:

| Priority | Issue | Affected Area | Details |
| :--- | :--- | :--- | :--- |
| **P0 (Blocker)** | `PermissionChecker` crashes with `AttributeError` | All permission-gated endpoints | Reads `request.state.auth.account_scope`, but `AuthContext` defines `system_role`. Also checks `if self.account_scope == account_scope: raise 403` (inverted logic). |
| **P0 (Blocker)** | `employee_id` is `None` in newly minted JWTs | `/employee/attendance/*`, `/organisation-user/*`, `/leave-request/*` | In `AuthService.verify_otp` & `refresh_access_token`, `employee_id` stays `None` (though `verify_access_token` populates `AuthContext.employee_id = user.employee.id` from DB on every request, keeping request auth working, JWT claims still carry `null`). |
| **P0 (Blocker)** | `RefreshToken` DB `expires_at` set to `now` | Token refresh | `create_refresh_token` sets `refresh_token_expiration_time = datetime.now(timezone.utc) + timedelta()` (0-second delta), while JWT `exp` is +7 days. |
| **P1 (High)** | Attribute & path typos in Org Admin APIs | Employees, Departments, Attendance, Leaves | `request.state.auth.oranisation_id` typo in `employee_api.py` & `department_api.py`; `request.state.organisation_id` in `leave_request_api.py`; path `/department/create-department}` has trailing `}`; path `/attendance-manage/abesent-list`; `request.state.oganisation_id` & `branch_id` in `team_api.py` + duplicate `GET /team/` routes. |
| **P1 (High)** | Broken Leave Request wiring | `/leave-request/*` & `/leave-management/*` | `apply_leave` missing `organisation_id`; `get_employee_leave` expects `employee_code` while route passes `employee_id`; `LeaveRequest.employee_code` accesses `self.employee.code` instead of `employee_code`; approve/reject/update endpoints are stubs. |
| **P1 (High)** | Unmounted routers & missing CRUD | Shifts, Calendar, Branches, Payroll, Subscriptions | `shift_api.py` and `organisation_calendar.api.py` are not in `all_router`; `subscription_manager_api.py` is empty; Payroll/Payslips/Branches/Documents have no HTTP endpoints. |
| **P2 (Medium)** | Geofence distance type mismatch | WFO Punch In/Out | `get_distance(...)` returns a `geopy.distance.geodesic` `Distance` object, which is compared directly (`>`) with integer `allowed_radius` (meters) instead of `.meters`. |
| **P2 (Medium)** | `AuthResponse.expires_in` mismatch | Token refresh timing | Response says `expires_in: 3600` (60 min) while JWT `ACCESS_TOKEN_EXPIRE_MINUTES = 15` (900 sec). |
