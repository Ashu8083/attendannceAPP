# Runamarga HRMS — Frontend Engineering, Dashboard & Permission-Based UI Blueprint

> **Document Purpose**: End-to-end UI, dashboard, RBAC authorization, API route, and TypeScript/JSON schema specification for the Frontend Team (**Web**, **Android**, **iOS**) building **Runamarga HRMS (`attendance-app`)**.
>
> **Scope & Accuracy**: Every portal layout, permission string, route path, query/path parameter, request payload, response envelope, error code, and enum value in this document is verified directly against the current FastAPI backend (`app/main.py`, `app/api/`, `app/schemas/`, `app/service/`, `app/auth/`, `app/seeder/main_seeder.py`).

---

## Table of Contents

1. [System Core: Auth, Token Lifecycle, Portals & Permission-Based UI Engine](#1-system-core-auth-token-lifecycle-portals--permission-based-ui-engine)
   - [1.1 Authentication Screens & Token Flows](#11-authentication-screens--token-flows)
   - [1.2 JWT Claims & Portal Routing Architecture (3 Portals + Dual-Role Switch)](#12-jwt-claims--portal-routing-architecture-3-portals--dual-role-switch)
   - [1.3 Permission-Based UI System (Exact Permission → Menu / Screen / Action Matrix)](#13-permission-based-ui-system-exact-permission--menu--screen--action-matrix)
   - [1.4 HTTP Client Normalization & Error Handling](#14-http-client-normalization--error-handling)
2. [Portal 1: System-Level Dashboard & Admin Portal (`system_role === "SYSTEM"`)](#2-portal-1-system-level-dashboard--admin-portal-system_role--system)
   - [2.1 System Shell, Sidebar & Overview Dashboard (`/system/dashboard`)](#21-system-shell-sidebar--overview-dashboard-systemdashboard)
   - [2.2 Organisations & Subscription Tier Screen (`/system/organisations`)](#22-organisations--subscription-tier-screen-systemorganisations)
   - [2.3 Organisation Admin Provisioning & Recovery Screen (`/system/org-admins`)](#23-organisation-admin-provisioning--recovery-screen-systemorg-admins)
   - [2.4 Platform Users Directory Screen (`/system/users`)](#24-platform-users-directory-screen-systemusers)
   - [2.5 System Roles & Permission Catalog Screen (`/system/roles`)](#25-system-roles--permission-catalog-screen-systemroles)
   - [2.6 Future / Unmounted System Screen: Full Subscription Billing](#26-future--unmounted-system-screen-full-subscription-billing)
3. [Portal 2: Organisation Management Dashboard & Portal (`system_role === "ORGANISATION"`)](#3-portal-2-organisation-management-dashboard--portal-system_role--organisation)
   - [3.1 Organisation Shell, Sidebar & Management Dashboard (`/org/dashboard`)](#31-organisation-shell-sidebar--management-dashboard-orgdashboard)
   - [3.2 Branches & Geofencing Map Console (`/org/branches`)](#32-branches--geofencing-map-console-orgbranches)
   - [3.3 Departments & Teams Screen (`/org/departments`, `/org/teams`)](#33-departments--teams-screen-orgdepartments-orgteams)
   - [3.4 Shifts, Organisation Calendar, Holidays & Work Schedule (`/org/shifts`, `/org/calendar`)](#34-shifts-organisation-calendar-holidays--work-schedule-orgshifts-orgcalendar)
   - [3.5 Employee Directory, Onboarding & Employee Documents (`/org/employees`)](#35-employee-directory-onboarding--employee-documents-orgemployees)
   - [3.6 Attendance Regularization & Absentee Console (`/org/attendance`)](#36-attendance-regularization--absentee-console-orgattendance)
   - [3.7 Leave Approvals & Request Adjustments (`/org/leaves`)](#37-leave-approvals--request-adjustments-orgleaves)
   - [3.8 Organisation Roles & Permissions Matrix (`/org/roles`)](#38-organisation-roles--permissions-matrix-orgroles)
   - [3.9 Future / Unmounted Org Screens: Payroll Runs, Salary Structures & Payslips](#39-future--unmounted-org-screens-payroll-runs-salary-structures--payslips)
4. [Portal 3: End-User (Employee) Self-Service Dashboard & Portal (`employee_id !== null`)](#4-portal-3-end-user-employee-self-service-dashboard--portal-employee_id--null)
   - [4.1 Employee Shell, Navigation & Home Dashboard (`/me/dashboard`)](#41-employee-shell-navigation--home-dashboard-medashboard)
   - [4.2 Live Geofence Distance Check & Face Punch-In / Punch-Out (`/me/punch`)](#42-live-geofence-distance-check--face-punch-in--punch-out-mepunch)
   - [4.3 My Attendance History, Date Lookup & Monthly Calendar (`/me/attendance`)](#43-my-attendance-history-date-lookup--monthly-calendar-meattendance)
   - [4.4 My Leaves & Apply Leave Screen (`/me/leaves`)](#44-my-leaves--apply-leave-screen-meleaves)
   - [4.5 My Profile, Face Registration & KYC Documents Locker (`/me/profile`, `/me/documents`)](#45-my-profile-face-registration--kyc-documents-locker-meprofile-medocuments)
5. [Shared Frontend Contracts: Exact Enums, TypeScript DTOs & Client Rules](#5-shared-frontend-contracts-exact-enums-typescript-dtos--client-rules)
   - [5.1 Exact Backend Enum Literals (Copy-Ready TypeScript Unions)](#51-exact-backend-enum-literals-copy-ready-typescript-unions)
   - [5.2 Hardware, Media Compression, GPS, Date & Timezone Requirements](#52-hardware-media-compression-gps-date--timezone-requirements)
   - [5.3 Backend Caveats & Pending Endpoints Checklist](#53-backend-caveats--pending-endpoints-checklist)

---

## 1. System Core: Auth, Token Lifecycle, Portals & Permission-Based UI Engine

**Runamarga HRMS** serves **Web** (`"web"`), **Android** (`"android"`), and **iOS** (`"ios"`) clients from one unified multi-tenant FastAPI API. Rather than hardcoding role names like `"HR"` or `"Admin"` in the UI, the frontend must render **portals, routes, sidebar items, dashboard widgets, and action buttons directly from the authenticated JWT claims (`system_role`, `organisation_id`, `employee_id`, `permissions`)** and `permission_list`.

### 1.1 Authentication Screens & Token Flows

Authentication is **passwordless (email 6-digit OTP + device binding)**. No password login endpoint exists.

#### Screen A: Email Login (`/login`)
- **UI Elements**:
  - Work email input (`EmailStr`, trimmed & non-empty)
  - **"Send OTP"** primary button with loading spinner
  - Error alert banner (`404 USER_NOT_FOUND` -> "Account not found. Contact your administrator.", `403 FORBIDDEN` -> "Account suspended/inactive.")
- **API Route**: `POST /auth/otp-login` (Public — no Bearer token)
- **Request Content-Type**: `application/x-www-form-urlencoded` or `multipart/form-data` (**Form field**, not JSON!)
  - `email`: `string` (required)
- **Response (`200 OK`)**:
  ```json
  {
    "success": true,
    "message": "OTP sent successfully"
  }
  ```

#### Screen B: OTP Verification (`/verify-otp`)
- **UI Elements**:
  - 6-digit numeric OTP input (`otp`), email display + **"Change email"** link, resend OTP cooldown timer (`POST /auth/otp-login`)
  - Auto-attached persistent device metadata:
    - `device_type`: `"web"` | `"android"` | `"ios"`
    - `device_unique_id`: Persistent **UUIDv4** stored per browser/app install (`localStorage` on Web, SecureStorage/Keychain on Mobile)
    - `firebaseFCM_token`: FCM registration token (or a non-empty deterministic fallback string on Web if notification permission is declined — backend requires non-empty `string`)
  - Error states: `401 OTP_INVALID`, `403 FORBIDDEN`, `422 VALIDATION_ERROR`
- **API Route**: `POST /auth/otp-verify` (Public)
- **Request Body (`application/json` — `OTPSchema`)**:
  ```json
  {
    "otp": "123456",
    "user_email": "user@company.com",
    "user_device": {
      "device_type": "web",
      "device_unique_id": "550e8400-e29b-41d4-a716-446655440000",
      "firebaseFCM_token": "fcm-device-token-string"
    }
  }
  ```
- **Response (`200 OK` — `VerifyOtpResponse` with top-level `"auth"` key)**:
  ```json
  {
    "success": true,
    "message": "Verified",
    "auth": {
      "access_token": "<HS256 JWT>",
      "refresh_token": "<HS256 JWT>",
      "token_type": "Bearer",
      "expires_in": 900,
      "permission_list": ["attendance.punch", "employee.view", "leave.self.request"]
    }
  }
  ```

#### Background Session Interceptor: Silent Token Refresh
- **Token Lifetimes**:
  - `access_token`: `15 minutes` (`expires_in: 900` seconds). Backend validates it **statelessly in memory** (`get_current_auth`) without hitting PostgreSQL. Any role/permission/status change in DB takes effect on the next token refresh or re-login.
  - `refresh_token`: `7 days`. Single-use rotation in DB — each refresh revokes the prior refresh token, re-fetches active user status + fresh permissions from DB, and issues a new token pair.
- **Trigger Rules**:
  - Proactively refresh when `< 60 seconds` remain before JWT `exp`, OR reactively on any `401` (`TOKEN_INVALID`, `ACCESS_TOKEN_EXPIRED`).
  - Queue concurrent failed requests while one `PUT /auth/refresh-access-token` call is in flight; if refresh fails (`401`/`403`), clear auth store and redirect to `/login`.
- **API Route**: `PUT /auth/refresh-access-token` (Public)
- **Request Body (`application/json` — `RefreshAccessToken`)**:
  ```json
  {
    "user_email": "user@company.com",
    "refresh_token": "<current refresh_token>",
    "device_unique_id": "550e8400-e29b-41d4-a716-446655440000",
    "device_type": "web",
    "fcm_token": "fcm-device-token-string"
  }
  ```
- **Response (`200 OK`)**: `{"success": true, "message": "Refreshed access token", "auth": AuthResponse}` (same `AuthResponse` shape as `/auth/otp-verify`).

#### Action: Logout
- **API Route**: `POST /auth/logout` (**Requires `Authorization: Bearer <access_token>`** AND Query Params!)
- **Query Params**: `user_email` (`string`), `device_unique` (`string` UUID matching `device_unique_id`)
- **Response (`200 OK`)**: `{"success": true, "message": "..."}` -> clear tokens & redirect to `/login`.

---

### 1.2 JWT Claims & Portal Routing Architecture (3 Portals + Dual-Role Switch)

Upon storing `access_token`, decode its payload (base64url middle segment) in client memory:

```typescript
export interface JwtAccessClaims {
  user_id: string;                 // UUID
  system_role: "SYSTEM" | "ORGANISATION";
  organisation_id: string | null;  // UUID for ORGANISATION users, null for SYSTEM
  employee_id: string | null;      // UUID if linked to an Employee record, else null
  permissions: string[];           // Sorted list of granted permission strings
  token_type: "access";
  exp: number;                     // Unix epoch seconds
}
```

#### Portal Routing Decision Flow

```mermaid
flowchart TD
    Verify["POST /auth/otp-verify -> Decode JWT"] --> Scope{"system_role?"}
    Scope -- "SYSTEM" --> SysPortal["Portal 1: System Admin Portal (/system/dashboard)"]
    Scope -- "ORGANISATION" --> CheckPerms{"Has Admin/HR/Manager Permissions?"}

    CheckPerms -- "Yes" --> OrgPortal["Portal 2: Organisation Management Portal (/org/dashboard)"]
    CheckPerms -- "No" --> CheckEmp{"employee_id != null?"}

    OrgPortal -. "If employee_id != null: Navbar Switcher" .-> EmpPortal["Portal 3: Employee Self-Service Portal (/me/dashboard)"]
    CheckEmp -- "Yes" --> EmpPortal
    CheckEmp -- "No" --> NoEmpState["Show Unlinked Account Screen (Contact Org Admin)"]
```

#### Critical Dual-Role UX Requirement
In Runamarga HRMS (`main_seeder.py` and `organisation_admin_manager.py`), **Organisation Admins, HR Managers, and Team Managers are also `Employee` records** (`employee_id !== null`). Therefore:
- When `system_role === "ORGANISATION"` and the user has management permissions **and** `employee_id !== null`, render a persistent **Portal Switcher** in the top header (`"Organisation Management"` <-> `"My Employee Portal"`) so managers/HR can both run the company AND punch their own biometric attendance, check office distance, view personal KYC docs, and submit their own leave requests without logging out.

---

### 1.3 Permission-Based UI System (Exact Permission -> Menu / Screen / Action Matrix)

Backend `PermissionChecker` (`app/auth/permission_check.py`) evaluates two checks on every protected route:
1. `auth.system_role === requiredScope` (`"SYSTEM"` or `"ORGANISATION"`)
2. `"*" in auth.permissions || requiredPermission in auth.permissions`

Build a single frontend helper and `<Can />` guard component mirroring this behavior:

```typescript
export function can(
  auth: { system_role: "SYSTEM" | "ORGANISATION"; permissions: string[]; employee_id: string | null },
  scope: "SYSTEM" | "ORGANISATION",
  permission?: string
): boolean {
  if (auth.system_role !== scope) return false;
  if (!permission) return true;
  if (auth.permissions.includes("*")) return true;
  return auth.permissions.includes(permission);
}
```

> **Important Integration Rule**:
> - Newly created organisations via `POST /organisation/create` run `DefaultRolePermissionService`, which grants role `"Admin"` the literal permission `["*"]`.
> - Database-seeded roles via `main_seeder.py` grant `ORGANISATION_ADMIN` all 22 `ORGANISATION` permission strings (including `"organisation.admin"`, without `"*"`), and grant `SYSTEM_ADMIN` all 14 `SYSTEM` permission strings (including `"system.all"`, without `"*"`).
> - **Frontend Rule**: Check exact backend permission strings per feature (e.g. `can(auth, "ORGANISATION", "employee.create")`). Only treat `"*"` as universal wildcard (matching `PermissionChecker`). Note that the standalone `/branch/*` endpoints currently lack `PermissionChecker` on the backend, so the frontend **must** still gate Branch UI behind `can(auth, "ORGANISATION", "branch.manage") || auth.permissions.includes("organisation.admin")`.

#### Default / Seeded Role Presets Reference

| Portal | Source | Role Name | Granted Permissions | Default Landing Portal |
| :--- | :--- | :--- | :--- | :--- |
| **System** | `main_seeder.py` | `SYSTEM_ADMIN` | All 14 `SYSTEM` permissions (`system.all`, `organisation.*`, `admin.manager`, `system_role.*`, `permission.*`, `subscription.manage`) | `/system/dashboard` |
| **System** | `main_seeder.py` | `SYSTEM_MANAGER` | `organisation.create`, `organisation.view`, `organisation.update`, `admin.manager`, `system_role.view`, `permission.view` | `/system/dashboard` |
| **System** | `main_seeder.py` | `SYSTEM_ACCOUNTANT` | `organisation.view`, `subscription.manage` | `/system/dashboard` |
| **Organisation** | `DefaultRolePermissionService` (`POST /organisation/create`) | `Admin` | `["*"]` | `/org/dashboard` (+ Switch to `/me/dashboard` if `employee_id != null`) |
| **Organisation** | `DefaultRolePermissionService` | `HR` | `employee.create`, `employee.view`, `employee.update`, `department`, `department.create`, `department.view`, `department.update`, `leave.view`, `leave.approve`, `leave.reject`, `shift.manage`, `branch.manage`, `attendance.view`, `attendance.update` | `/org/dashboard` |
| **Organisation** | `DefaultRolePermissionService` | `Manager` | `employee.view`, `leave.view`, `leave.approve`, `leave.reject`, `attendance.view` | `/org/dashboard` |
| **Organisation** | `DefaultRolePermissionService` | `Employee` | `attendance.punch`, `leave.self.request`, `leave.request.view` *(note: add `employee.view` in Org Roles if employees should access `/organisation-user/documents*`)* | `/me/dashboard` |
| **Organisation** | `main_seeder.py` (`ORG001`) | `ORGANISATION_ADMIN` / `HR_MANAGER` / `MANAGER` / `EMPLOYEE` | Seeded org `ORG001` includes `employee.view` on `EMPLOYEE` and `role.manager`/`role.view` on `ORGANISATION_ADMIN` | `/org/dashboard` or `/me/dashboard` |

#### Master Permission -> UI Menu / Screen / Action Mapping

**Scope: `SYSTEM` (14 Seeded Permissions)**

| Permission String | Sidebar Menu / Screen | Permitted UI Actions | Backend Routes Controlled |
| :--- | :--- | :--- | :--- |
| `system.all` | Global System Badge | Informational super-admin permission (`main_seeder.py`); backend checks specific permissions below unless `"*"` is present. | — |
| `organisation.create` | **Organisations** -> **"New Organisation"** button & wizard | Create tenant organisation (auto-generates code & default org roles) | `POST /organisation/create` |
| `organisation.view` | **Organisations** menu & lookup card | Search & view organisation details by `organisation_code` | `GET /organisation/get_organisation/{organisation_code}` |
| `organisation.update` | **Organisations** -> **"Edit Status / Name"** drawer | Update org name and `ACTIVE`/`SUSPENDED` status | `PATCH /organisation/update_organisation/{organisation_code}` |
| `organisation.delete` | Reserved (future UI action) | Seeded permission; no delete route mounted yet | — |
| `subscription.manage` | **Organisations** -> **"Manage Subscription"** modal | Update `subscription_type` (`FREEMIUM`/`BASIC`/`PREMIMUM`) & start date | `PATCH /organisation/update_organisation_subcription` |
| `admin.manager` | **Org Admins & Recovery**, **System Users** menus | Provision org admin, assign existing employee as admin, damage-control onboarding, full `/user/*` CRUD/status/list | `/organisation_admin/*`, `/damage_controll/*`, `/user/*` (except `/assign-user-role`) |
| `system_role.view` | **System Roles** menu & list | View all system roles & role details | `GET /system-roles`, `GET /system-roles/{role_name}` |
| `system_role.create` | **System Roles** -> **"Create Role"** CTA | Create new system role | `POST /system-roles/create-role` |
| `system_role.delete` | **System Roles** -> **"Delete Role"** CTA | Delete system role | `DELETE /system-roles/{role_name}` |
| `system_role.permission.view` | **System Roles** -> **"View Role Permissions"** drawer | View assigned permission names on a system role | `GET /system-roles/{role_name}/permissions` |
| `system_role.permission.assign` | **System Roles** / **Users** -> **"Assign Role / Permissions"** | Map permissions to system role; assign system role to user | `POST /system-roles/{role_name}/permissions`, `/assign-role-system-level`, `POST /user/assign-user-role` |
| `permission.view` | **System Roles** -> **Permissions Catalog** tab | View all assignable system permissions | `GET /system-roles/permissions/all` |
| `permission.create` | **System Roles** -> **"New Permission"** button | Create a new global permission (`SYSTEM` or `ORGANISATION`) | `POST /role/create-permission` |

**Scope: `ORGANISATION` (22 Seeded Permissions + Self-Service Routes)**

| Permission String / Requirement | Portal View | Sidebar / Screen / Action Gated | Backend Routes Controlled |
| :--- | :--- | :--- | :--- |
| `employee_id != null` *(no extra perm)* | **Employee Portal** | Home attendance punch, office distance check, today/date/monthly attendance, self profile, face register & verify | `/employee/attendance/*`, `/organisation-user/employee*` |
| `attendance.punch` | **Employee Portal** | Shown alongside punch UI (`main_seeder.py` / `DefaultRolePermissionService`; route itself checks JWT auth & `employee_id`) | UI guard recommended on **Punch In / Punch Out** screen |
| `leave.self.request` | **Employee Portal** -> **My Leaves** | View my leave list & open **"Apply Leave"** modal | `POST /leave-request/request-leave`, `GET /leave-request/leave-list` |
| `leave.request.view` | **Employee Portal** -> **My Leaves** | Companion permission (`DefaultRolePermissionService` pairs with `leave.self.request`) | Client UI check |
| `employee.view` *(when `employee_id != null`)* | **Employee Portal** -> **My Documents** | Upload/view/download/delete **own** `photo`, `aadhaar`, `pan`, `resume` | `/organisation-user/documents*` (5 routes) |
| `employee.view` *(Org Management)* | **Org Portal** -> **Employees**, **Shifts**, **Calendar** | View employee directory, employee details, employee KYC docs (view/download), read shifts, calendar, holidays, work schedule | `GET /employees/get-all-employees`, `GET /employees/get-employee`, `GET /employees/{code}/documents*`, `GET /shifts/*`, `GET /organisation-calendar/*` |
| `employee.create` | **Org Portal** -> **Employees** -> **"Add Employee"** | Generate next employee code & submit onboarding wizard | `GET /employees/create-employee-employeecode`, `POST /employees/create-employee` |
| `employee.update` | **Org Portal** -> **Employees** -> **"Edit / Status / Upload Docs"** | Edit details, change `ACTIVE`/`SUSPENDED`/`DELETE`, bulk/single upload employee KYC docs | `PUT /employees/update-employee-details/{code}`, `PUT /employees/update-employee-status/{code}`, `POST /employees/{code}/documents*` |
| `employee.delete` | **Org Portal** -> **Employees** -> **"Delete Employee / Delete Doc"** | Soft-delete employee or delete individual KYC documents | `DELETE /employees/delete-employee/{code}`, `DELETE /employees/{code}/documents/{type}` |
| `branch.manage` *(UI Guard!)* | **Org Portal** -> **Branches & Geofencing** | Full Branch CRUD, verify geofence, update geofencing radius/coords, activate/suspend/restore | `/branch/*` (10 routes — enforce client-side; backend route lacks `PermissionChecker`) |
| `department` | **Org Portal** -> **Departments & Teams** | Full Department CRUD (read/create/soft-delete) + Create/Update Teams | `GET/POST/PUT /department/*` (all 4 routes!), `POST/PUT /team/` |
| `department.view` | **Org Portal** -> **Teams** | View/search Teams directory (`GET /team/`, `GET /team/search`) | `GET /team/`, `GET /team/search` |
| `department.create` / `department.update` | **Org Portal** -> **Departments** | Seeded granular labels; **note** backend `/department/*` checks literal `"department"` permission | Ensure any Department role also carries `"department"` |
| `shift.manage` | **Org Portal** -> **Shifts & Calendar** | Create/Edit/Delete Shifts, Calendar, Holidays, and Work Schedule | `POST/PUT/DELETE /shifts/*`, `POST/PATCH /organisation-calendar/*` |
| `attendance.view` | **Org Portal** -> **Attendance Management** | View daily absent employee codes list | `GET /attendance-manage/absent-list` |
| `attendance.update` | **Org Portal** -> **Attendance Management** | Regularize/edit attendance, mark absent, delete attendance record | `PATCH /attendance-manage/update`, `POST /attendance-manage/mark-absent`, `DELETE /attendance-manage/delete-attendance` |
| `leave.view` | **Org Portal** -> **Leave Management** | View pending leaves (all/by employee/by dept), approved (by dept), rejected | `GET /leave-management/leave-approval/*` (5 routes) |
| `leave.update` | **Org Portal** -> **Leave Management** -> **"Edit Dates / Reason"** | Edit pending leave dates or reason | `PUT /leave-management/leave-update/{employee_code}` |
| `leave.approve` | **Org Portal** -> **Leave Management** -> **"Approve"** | Approve pending leave (triggers approval email) | `PUT /leave-management/leave-approval/{employee_code}` |
| `leave.reject` | **Org Portal** -> **Leave Management** -> **"Reject"** | Reject pending leave (triggers rejection email) | `PUT /leave-management/leave-rejection/{employee_code}` |
| `role.view` | **Org Portal** -> **Roles & Permissions** | List org roles, inspect role details/permissions, list assignable org permissions | `GET /organisation-role-management/*` (4 GET routes) |
| `role.manager` | **Org Portal** -> **Roles & Permissions** & **Employees** | Create org roles, assign permissions to role, assign org role to employee | `POST /organisation-role-management/create-role`, `POST .../assign-permission-role/{role_name}/permissions`, `POST /employees/assign-role-to-employee` |
| `organisation.admin` | **Org Portal** | Informational seeded admin permission (`main_seeder.py`) | — |

---

### 1.4 HTTP Client Normalization & Error Handling

Create a single HTTP client wrapper (`apiClient`) in the frontend that handles all 5 response patterns cleanly:

1. **Standard `CommonJSONResponse` Wrapper** (used by `/branch/*`, `/team/*`, `/organisation/*`, `/employees/*` documents, `/organisation-user/documents*`, `/employee/attendance/*`, `/organisation-user/employee`, `GET /organisation-user/employee-profile-image`, `GET /organisation-role-management/*`, `DELETE /attendance-manage/delete-attendance`, `POST /organisation-calendar/{organisation_id}`, `DELETE /employees/delete-employee/{code}`):
   ```json
   { "success": true, "message": "Request successful", "data": { } }
   ```
   -> Unwrap `response.data.data` whenever `"success" in body && "data" in body`.
2. **Direct FastAPI JSON Return** (used by `/employees/*` employee CRUD, `/department/*`, `/shifts/*`, `/leave-request/*`, `/leave-management/*`, `/attendance-manage/update|absent-list|mark-absent`, `/organisation-calendar/*` GET/PATCH & holidays/work-schedule create, `/user/*`, `/system-roles/*`, `/organisation_admin/*`, `/damage_controll/*`, `/role/create-permission`, `POST /organisation-user/employee-profile-image`):
   -> Top-level JSON is returned directly (object, array, or string).
3. **Auth Token Pair Response** (`POST /auth/otp-verify`, `PUT /auth/refresh-access-token`):
   -> Uses `"auth"` instead of `"data"`: `{"success": true, "message": "...", "auth": AuthResponse}`.
4. **Message-Only JSON** (`POST /auth/otp-login`, `POST /auth/logout`, `POST /organisation-user/employee-face-register`):
   -> Returns `{"success": true, "message": "..."}` with no `"data"`.
5. **Binary File Download** (`GET /organisation-user/documents/{document_type}/download`, `GET /employees/{employee_code}/documents/{document_type}/download`):
   -> Returns raw `FileResponse` bytes with `Content-Disposition` filename `{employee_code}_{document_type}.{ext}`. Request with `responseType: "blob"`.

#### Normalized Error Envelope (`exception_handaler.py`)

| Status | Error Code | Response JSON Shape | Recommended UI Behavior |
| :--- | :--- | :--- | :--- |
| `400` | `OFFICE_LOCATION_NOT_CONFIGURED`, `INVALID_LOCATION_COORDINATES`, `INVALID_LEAVE_DATE_RANGE`, `INVALID_CALENDAR_DATE_RANGE`, `NO_DOCUMENTS_PROVIDED`, `UNSUPPORTED_DOCUMENT_FORMAT`, `UNSUPPORTED_IMAGE_FORMAT`, `INVALID_ACCOUNT_TYPE` | `{"success": false, "error": {"code": "...", "message": "..."}}` | Inline form/banner error message |
| `401` | `TOKEN_INVALID`, `ACCESS_TOKEN_EXPIRED`, `MISSING_BARRER_TOKEN`, `MISSING_AUTHORIZATION_HEADER`, `OTP_INVALID`, `FACE_MISMATCH` | `{"success": false, "error": {"code": "...", "message": "..."}}` | Trigger token refresh on JWT errors; show retry selfie prompt on `FACE_MISMATCH` |
| `403` | `FORBIDDEN`, `OUT_OF_OFFICE_PREMISES` | `{"success": false, "error": {"code": "...", "message": "..."}}` | Show **"Access Denied"** on `FORBIDDEN`; show distance vs allowed meters alert on `OUT_OF_OFFICE_PREMISES` |
| `404` | `USER_NOT_FOUND`, `ORGANISATION_NOT_FOUND`, `BRANCH_NOT_FOUND`, `EMPLOYEE_NOT_FOUND`, `ATTENDANCE_NOT_FOUND`, `NOT_PUNCH_IN`, `LEAVE_NOT_FOUND`, `SHIFT_NOT_FOUND`, `DEPARTMENT_NOT_FOUND`, `TEAM_NOT_FOUND`, `CALENDAR_NOT_FOUND`, `HOLIDAY_NOT_FOUND`, `WORK_SCHEDULE_NOT_FOUND`, `FACE_NOT_DETECT`, `NOT_FOUND`, `EMPLOYEE_DOCUMENT_NOT_FOUND`, `ROLE_NOT_FOUND`, `PERMISSION_NOT_FOUND` | `{"success": false, "error": {"code": "...", "message": "..."}}` | Empty state / Prompt face registration on `NOT_FOUND` ("face data not found") |
| `409` | `EMAIL_ALREADY_EXISTS`, `ORGANISATION_ALREADY_EXIST`, `BRANCH_ALREADY_EXISTS`, `EMPLOYEE_ALREADY_EXISTS`, `ATTENDANCE_ALREDY_TAKEN`, `LEAVE_ALREADY_PROCESSED`, `ROLE_ALREADY_EXISTS`, `PERMISSION_ALREADY_EXISTS`, `DUPLICATE_RECORD` | `{"success": false, "error": {"code": "...", "message": "..."}}` | Conflict toast; for duplicate punch (`/punch-in` / `/punch-out`), backend also returns `{"punchin_time": ..., "punchout_time": ...}` inside `CommonJSONResponse` |
| `413` | `DOCUMENT_SIZE_EXCEEDED` | `{"success": false, "error": {"code": "...", "message": "..."}}` | File size warning (`5 MB` images / `10 MB` docs) |
| `422` | `VALIDATION_ERROR` | `{"success": false, "error": {"code": "VALIDATION_ERROR", "details": [...]}}` | Map Pydantic field `loc` paths to form field errors |
| `500` | `INTERNAL_SERVER_ERROR` | `{"success": false, "error": {"code": "INTERNAL_SERVER_ERROR", "message": "Something went wrong."}}` | Generic error toast with retry CTA |

---

## 2. Portal 1: System-Level Dashboard & Admin Portal (`system_role === "SYSTEM"`)

This portal is strictly for **platform operators** (`SYSTEM_ADMIN`, `SYSTEM_MANAGER`, `SYSTEM_ACCOUNTANT`, or custom `SYSTEM` roles). Every route under `/system/*` must reject `system_role === "ORGANISATION"` on the client router guard.

### 2.1 System Shell, Sidebar & Overview Dashboard (`/system/dashboard`)

#### Sidebar Navigation (Permission-Gated)
- **Dashboard** (`/system/dashboard`) — always visible to `SYSTEM`
- **Organisations & Subscriptions** (`/system/organisations`) — show if `organisation.view || organisation.create || organisation.update || subscription.manage`
- **Org Admins & Recovery** (`/system/org-admins`) — show if `admin.manager`
- **System Users** (`/system/users`) — show if `admin.manager || system_role.permission.assign`
- **Roles & Permissions** (`/system/roles`) — show if `system_role.view || system_role.create || system_role.delete || system_role.permission.view || permission.view || permission.create`

#### System Dashboard Widgets (`/system/dashboard`)
Because no `GET /organisation/list` endpoint exists yet, compose the System Overview Dashboard using live endpoints that **do** exist:
1. **Quick Organisation Lookup Bar** (`organisation.view`): Instant input by `organisation_code` (e.g. `ORG001`, `ACM-1A2B3C`) jumping to Organisation detail/edit/subscription actions.
2. **System vs Organisation User Counts Cards** (`admin.manager`): Call `GET /user/get-user-by-account-scope?account_scope=SYSTEM` and `?account_scope=ORGANISATION` to display total active/suspended System Users and Organisation Users.
3. **System Roles Summary Card** (`system_role.view`): Call `GET /system-roles` to display configured system roles + quick link to Role Matrix.
4. **Quick Actions Toolbar**: **"Onboard Organisation"** (`organisation.create`), **"Create Org Admin"** (`admin.manager`), **"Create System User"** (`admin.manager`), **"Create Permission"** (`permission.create`).
5. **Observability Link Card** *(optional ops shortcut)*: Link out to `GET /metrics` / Grafana dashboard.

---

### 2.2 Organisations & Subscription Tier Screen (`/system/organisations`)

**UI Functionality to Build**:
- **Search Organisation Card** (by `organisation_code` — since no paginated `/organisation/list` route is mounted yet) displaying name, code, email, phone, address, employee count, and `ACTIVE`/`SUSPENDED` status badge.
- **Create Organisation Modal / Wizard** (`organisation.create`): Fields below; note backend auto-generates `{PREFIX}-{6HEX}` if `organisation_code` is blank (though Pydantic `CreateOrganisation` currently requires `organisation_code: str` non-null — send empty string `""` to trigger backend auto-generation, or collect explicit org code). On success, also display a **"Provision First Org Admin Now"** CTA passing `organisation_code` to Screen 2.3.
- **Edit Organisation Name / Status Modal** (`organisation.update`).
- **Subscription Tier Modal** (`subscription.manage`): Select `subscription_type` (`"FREEMIUM"` | `"BASIC"` | `"PREMIMUM"`), `starting_date` ISO datetime, and org UUID `organisation_id`. Backend automatically sets `ending_date = starting_date + 365 days`, `YEARLY`, `ACTIVE`.

| Action | Permission (`SYSTEM`) | Method & Route | Request Contract | Response (`CommonJSONResponse` unless noted) |
| :--- | :--- | :--- | :--- | :--- |
| **Create Organisation** | `organisation.create` | `POST /organisation/create` | JSON `CreateOrganisation` | `201`: `CommonJSONResponse` wrapping `OrganisationDetailsResponse` |
| **Get Organisation** | `organisation.view` | `GET /organisation/get_organisation/{organisation_code}` | Path: `organisation_code: string` | `200`: `CommonJSONResponse` wrapping `OrganisationDetailsResponse` |
| **Update Org Name/Status** | `organisation.update` | `PATCH /organisation/update_organisation/{organisation_code}` | Path: `organisation_code`; JSON `OrganisationUpdateStatus` | `200`: `CommonJSONResponse` wrapping `OrganisationDetailsResponse` |
| **Update Org Subscription** | `subscription.manage` | `PATCH /organisation/update_organisation_subcription` *(exact spelling)* | JSON `UpdateOrganisationSubscription` | `200`: `CommonJSONResponse` wrapping `OrganisationDetailsResponse` |

**Exact Schemas**:
```typescript
// POST /organisation/create — CreateOrganisation
interface CreateOrganisationRequest {
  organisation_name: string;
  organisation_code: string;     // send "" to auto-generate "{3_LETTER_PREFIX}-{6HEX}"
  organisation_email: string;
  organisation_status: "ACTIVE" | "SUSPENDED";
  organisation_phone: string;
  organisation_address: string;
}

// PATCH /organisation/update_organisation/{organisation_code}
interface OrganisationUpdateStatusRequest {
  name?: string | null;          // aliases accepted: "name" | "organisation_name"
  status: "ACTIVE" | "SUSPENDED"; // aliases accepted: "status" | "organisation_status"
}

// PATCH /organisation/update_organisation_subcription
interface UpdateOrganisationSubscriptionRequest {
  organisation_code: string;
  organisation_subscription_mode: {
    organisation_id: string;     // UUID of the Organisation
    subscription_type?: "FREEMIUM" | "BASIC" | "PREMIMUM" | null; // note spelling "PREMIMUM"
    starting_date?: string;      // ISO-8601 datetime (defaults to server UTC now)
  };
}

// OrganisationDetailsResponse (inside response.data)
interface OrganisationDetailsResponse {
  id: string | null;             // UUID
  name: string;
  organisation_code: string;
  organisation_email: string;
  address: string;
  phone_number: string;
  number_of_employee: number;
  status: "ACTIVE" | "SUSPENDED";
}
```

---

### 2.3 Organisation Admin Provisioning & Recovery Screen (`/system/org-admins`)

**UI Functionality to Build**:
- **Tab 1 — Create Brand-New Org Admin (`POST /organisation_admin/create-organisation-admin/{organisation_code}`)**: Creates User + Employee + sends welcome email (note: does not take `employee_details` nested block).
- **Tab 2 — Promote Existing Employee to Org Admin (`PUT /organisation_admin/assign-admin/{organisation_code}`)**: Look up/select `employee_code` within an organisation and assign `ORGANISATION_ADMIN` / `Admin` role.
- **Tab 3 — Provision Employee with Details for Org (`POST /organisation_admin/create-employee-existing-user/{organisation_code}`)**: Creates a full user + employee + `employee_details` under `organisation_code` (throws `EMAIL_ALREADY_EXISTS` if email already registered; use Tab 4 for pre-existing users!).
- **Tab 4 — Recovery / Damage Control Onboarding** (`POST /damage_controll/add-exiting-employee`, `POST /damage_controll/generate-employee-code`): Generate next employee code by org code, or attach a pre-existing `User` row (e.g., created via `/user/create-user`) to an organisation with `Employee` + `EmployeeDetails`.

| Action | Permission (`SYSTEM`) | Method & Route | Params & Request Schema | Response (Direct JSON) |
| :--- | :--- | :--- | :--- | :--- |
| **Create Org Admin** | `admin.manager` | `POST /organisation_admin/create-organisation-admin/{organisation_code}` | Path: `organisation_code`; JSON `CreateAdminEmployee` | `EmployeeResponse` |
| **Promote Employee to Admin** | `admin.manager` | `PUT /organisation_admin/assign-admin/{organisation_code}` | Path: `organisation_code`; **Query**: `employee_code: string` | `EmployeeResponse` |
| **Create Org Employee (Sys)** | `admin.manager` | `POST /organisation_admin/create-employee-existing-user/{organisation_code}` | Path: `organisation_code`; JSON `CreateEmployee` *(see Screen 3.5)* | `EmployeeResponse` |
| **Damage Control: Add Existing User** | `admin.manager` | `POST /damage_controll/add-exiting-employee` *(exact spelling)* | **Query**: `organisation_code`, `user_email`; JSON `CreateEmployeeDetails` | `{"employee": ..., "employee_details": ...}` |
| **Damage Control: Generate Code** | `admin.manager` | `POST /damage_controll/generate-employee-code` | **Query**: `organisation_code: string` | `string` (e.g. `"EMP002"`) |

**Exact Request Schema (`CreateAdminEmployee`)**:
```typescript
interface CreateAdminEmployeeRequest {
  full_name: string;
  email: string;
  employee_code: string | null;
  employee_status: "ACTIVE" | "SUSPENDED" | "DELETE";
  department: string | null;
  designation: string | null;
  organisation_branch_id?: string | null; // UUID
  join_date: string;                     // "YYYY-MM-DD"
}
```
*(See Screen 3.5 for full `CreateEmployee`, `CreateEmployeeDetails`, and `EmployeeResponse` interfaces.)*

---

### 2.4 Platform Users Directory Screen (`/system/users`)

**UI Functionality to Build**:
- Filter tabs: **System Users** (`account_scope=SYSTEM`) and **Organisation Users** (`account_scope=ORGANISATION`).
- Email lookup bar (`GET /user/get-user/{user_email}`).
- **Create User Modal**: Select `account_type` (`"SYSTEM"` | `"ORGANISATION"`), optional `organisation_code` (required when binding user to an organisation), and `role_name` (must match an existing `SystemRoles` name, e.g. `"SYSTEM_ADMIN"`, `"SYSTEM_MANAGER"`, `"SYSTEM_ACCOUNTANT"`).
- **User Detail / Action Drawer**: Edit user fields, toggle status (`"ACTIVE"` | `"SUSPENDED"` | `"DELETED"`), view effective roles & permissions (`POST /user/get_user_role_permissions`), and assign a system role by `user_id` or `user_email`.

| Action | Permission (`SYSTEM`) | Method & Route | Params & Body | Response (Direct JSON) |
| :--- | :--- | :--- | :--- | :--- |
| **List Users by Scope** | `admin.manager` | `GET /user/get-user-by-account-scope` | Query: `account_scope="SYSTEM" \| "ORGANISATION"` | `UserDetailsRespone[]` |
| **Get User by Email** | `admin.manager` | `GET /user/get-user/{user_email}` | Path: `user_email: string` | `UserDetailsRespone` |
| **Get User Status** | `admin.manager` | `GET /user/user-status` | Query: `user_email: string` | `{"email": string, "status": UserStatus}` |
| **Create User** | `admin.manager` | `POST /user/create-user` | JSON `UserCreation` | `UserDetailsRespone` |
| **Update User** | `admin.manager` | `PUT /user/update-user/{user_email}` | Path: `user_email`; JSON `UserUpdate` | `UserDetailsRespone` |
| **Update User Status** | `admin.manager` | `PATCH /user/user-status/{user_email}` | Path: `user_email`; JSON `{"status": "ACTIVE" \| "SUSPENDED" \| "DELETED"}` | `UserDetailsRespone` |
| **Get User Roles & Perms** | `admin.manager` | `POST /user/get_user_role_permissions` | Query: `useremail: string` *(no underscore!)* | `{"email": string, "account_type": string \| null, "roles": string[], "permissions": string[]}` |
| **Assign System Role (by ID)** | `system_role.permission.assign` | `POST /user/assign-user-role` | Query: `user_id: UUID`, `user_role: string` | `{"user": string, "role_id": string, "role_name": string}` |

**Exact Schemas**:
```typescript
interface UserCreationRequest {
  full_name: string;
  email: string;
  organisation_code?: string | null;
  role_name?: string;                        // default "SYSTEM_VIEWER" — pick seeded SystemRoles name
  account_type?: "SYSTEM" | "ORGANISATION";  // default "ORGANISATION"
}

interface UserUpdateRequest {
  full_name?: string | null;
  email?: string | null;
  password_hash?: string | null;
  account_type?: "SYSTEM" | "ORGANISATION" | null;
}

interface UserDetailsRespone {
  full_name: string;
  email: string;
  account_type: "SYSTEM" | "ORGANISATION" | null;
  status: "ACTIVE" | "SUSPENDED" | "DELETED";
  organisation: { name: string } | null;
}
```

---

### 2.5 System Roles & Permission Catalog Screen (`/system/roles`)

**UI Functionality to Build**:
- **Sub-Tab 1: System Roles List & Role Editor**: List roles (`GET /system-roles`), inspect single role (`GET /system-roles/{role_name}`), create role modal, delete role confirmation, and permission checklist drawer showing currently assigned permissions (`GET /system-roles/{role_name}/permissions`) alongside assignable system permissions (`GET /system-roles/permissions/all`) to assign via `POST /system-roles/{role_name}/permissions`.
- **Sub-Tab 2: Assign System Role + Permissions to User**: Quick assign by `user_email` + `user_role` + optional `ListOFPermissions`.
- **Sub-Tab 3: Global Permission Catalog Creator (`permission.create`)**: Form (`name`, `description`, `scope`: `"SYSTEM"` | `"ORGANISATION"`, `assignable`: boolean) calling `POST /role/create-permission`.

| Action | Permission (`SYSTEM`) | Method & Route | Params & Request Schema | Response (Direct JSON) |
| :--- | :--- | :--- | :--- | :--- |
| **Create System Role** | `system_role.create` | `POST /system-roles/create-role` | JSON `{"name": string, "description": string}` | `SystemRoleResponse` |
| **List System Roles** | `system_role.view` | `GET /system-roles` | — | `SystemRoleResponse[]` |
| **Get System Role** | `system_role.view` | `GET /system-roles/{role_name}` | Path: `role_name` | `SystemRoleResponse` |
| **Delete System Role** | `system_role.delete` | `DELETE /system-roles/{role_name}` | Path: `role_name` | `true` / `{"message": ...}` |
| **Assign Perms to Role** | `system_role.permission.assign` | `POST /system-roles/{role_name}/permissions` | Path: `role_name`; JSON `ListOFPermissions` | `SystemRoleResponse` |
| **Get Role Permissions** | `system_role.permission.view` | `GET /system-roles/{role_name}/permissions` | Path: `role_name` | `string[]` (permission names) |
| **List System Permissions** | `permission.view` | `GET /system-roles/permissions/all` | — | `PermissionResponse[]` (`{name, description}`) |
| **Assign Role (+ Perms) to User** | `system_role.permission.assign` | `POST /system-roles/assign-role-system-level` | **Query**: `user_email`, `user_role`; Optional JSON `ListOFPermissions \| null` | `UserRole` object |
| **Create Permission (Catalog)** | `permission.create` | `POST /role/create-permission` | JSON `CreatePermision` | `PermissionResponse` |

**Exact Role & Permission Schemas**:
```typescript
interface SystemRoleResponse {
  id: string; // UUID
  role_name: string;
  description: string | null;
}

interface CreatePermision {
  name: string;
  description: string;
  scope: "ORGANISATION" | "SYSTEM";
  assignable: boolean;
}

interface ListOFPermissionsRequest {
  permissions: CreatePermision[];
}

interface PermissionResponse {
  name: string;
  description: string | null;
}
```

### 2.6 Future / Unmounted System Screen: Full Subscription Billing
- `app/api/system_admin_api/subscription_manager_api.py` has **no routes yet**. Gate full invoice/billing management behind a `ENABLE_BILLING_PORTAL = false` feature flag, and use `PATCH /organisation/update_organisation_subcription` in Screen 2.2 for active plan updates.

---

## 3. Portal 2: Organisation Management Dashboard & Portal (`system_role === "ORGANISATION"`)

This portal serves Organisation Admins, HR Managers, Team Managers, and custom org roles (`system_role === "ORGANISATION"` with management permissions). Every request is automatically tenant-scoped on the backend via `request.state.auth.organisation_id`.

### 3.1 Organisation Shell, Sidebar & Management Dashboard (`/org/dashboard`)

#### Top Bar & Sidebar Navigation (Permission-Gated)
- **Top Navbar**: Organisation badge/selector context, Current User info, **"Switch to My Employee View"** button (rendered if `employee_id !== null`), Logout CTA.
- **Sidebar Menu (render only permitted items)**:
  - **Dashboard** (`/org/dashboard`)
  - **Branches & Geofencing** (`/org/branches`) — `can("ORGANISATION", "branch.manage") || permissions.includes("organisation.admin")`
  - **Employees** (`/org/employees`) — `employee.view || employee.create || employee.update || employee.delete || role.manager`
  - **Attendance Management** (`/org/attendance`) — `attendance.view || attendance.update`
  - **Leave Management** (`/org/leaves`) — `leave.view || leave.approve || leave.reject || leave.update`
  - **Departments & Teams** (`/org/departments`, `/org/teams`) — `department || department.view`
  - **Shifts & Calendar** (`/org/shifts`, `/org/calendar`) — `shift.manage || employee.view`
  - **Roles & Permissions** (`/org/roles`) — `role.view || role.manager`
  - **Payroll** (`/org/payroll`) — *Feature Flagged (`false` until HTTP endpoints are mounted)*

#### Organisation Management Dashboard KPI Widgets (`/org/dashboard`)
Render widget cards strictly when the user holds the required permission:

| Dashboard Widget | Required Permission | API Call(s) to Populate Widget | Displayed Metrics |
| :--- | :--- | :--- | :--- |
| **Workforce Headcount Card** | `employee.view` | `GET /employees/get-all-employees` | Total employees count + breakdown by `designation` / `department` / `organisation_branch_id` |
| **Today's Absentee Alert Card** | `attendance.view` | `GET /attendance-manage/absent-list?attendance_date=<today YYYY-MM-DD>` | Count + quick list of absent `employee_code`s with one-click **"Mark Absent"** (`attendance.update`) |
| **Pending Leave Approvals Widget** | `leave.view` | `GET /leave-management/leave-approval/pending` | Count badge + top 5 pending leave requests with quick **Approve** (`leave.approve`) / **Reject** (`leave.reject`) actions |
| **Branch Overview Cards** | `branch.manage` *(client gate)* | `GET /branch/get-all-branches` then `GET /branch/overview/{branch_id}` | Per-branch `total_employees`, `active_employees`, `total_departments`, `total_teams`, `total_shifts`, `is_verified` & `geofencing` radius badges |
| **Upcoming Holidays & Weekly Workdays** | `employee.view` | `GET /organisation-calendar/{organisation_id}/holidays?year=<YYYY>&month=<MM>&page=1&limit=5` + `GET /organisation-calendar/{organisation_id}/work-schedule` | Next holidays + Mon–Sun working days strip |

---

### 3.2 Branches & Geofencing Map Console (`/org/branches`)

**Client Permission Gate**: Show UI when `can(auth, "ORGANISATION", "branch.manage")` (backend `/branch/*` enforces JWT auth & `organisation_id` tenant isolation, not `PermissionChecker`, so UI gating is essential).

**UI Functionality to Build**:
- **Branch Filter Toolbar**: Filter by `branch_name`, `city`, `state`, `is_verified` (`true`/`false`), `status` (`ACTIVE`/`SUSPENDED`).
- **Branch Overview Drawer**: Displays `BranchOverviewResponse` KPIs (`total_employees`, `active_employees`, `total_departments`, `total_teams`, `total_shifts`) + geofence map preview circle (`geofencing` meters around `latitude`, `longitude`).
- **Create / Edit Branch Form**: Interactive coordinate picker or numeric lat/lng inputs, address fields (`1..80` chars each), `geofencing` (`>=0`, default `100` meters), `grace_period` (`>=0`, default `0` minutes), `total_number_of_paid_leaves` (`>=0`, default `2`), `is_verified` toggle, `status` dropdown.
- **Quick Inline Actions**: **Verify Geofence** (`PATCH /verify-branch`), **Quick Geofence Editor** (`PATCH /update-geofencing`), **Suspend / Soft Delete** (`DELETE /delete-branch`), **Activate / Restore** (`PATCH /restore-branch` or `PATCH /update-branch-status`).

| Action | Method & Route | Request Contract | Response (`CommonJSONResponse`) |
| :--- | :--- | :--- | :--- |
| **Create Branch** | `POST /branch/create-branch` | JSON `CreateBranch` | `201`: `BranchResponse` |
| **List / Filter Branches** | `GET /branch/get-all-branches` | Query `SearchFilters`: `branch_name?`, `organisation_id?`, `city?`, `state?`, `is_verified?`, `status?` | `200`: `BranchResponse[]` |
| **Get Branch** | `GET /branch/get-branch/{branch_id}` | Path: `branch_id` (UUID) | `200`: `BranchResponse` |
| **Get Branch Overview** | `GET /branch/overview/{branch_id}` | Path: `branch_id` (UUID) | `200`: `BranchOverviewResponse` |
| **Update Branch** | `PUT /branch/update-branch/{branch_id}` | Path: `branch_id`; JSON `UpdateBranch` | `200`: `BranchResponse` |
| **Update Branch Status** | `PATCH /branch/update-branch-status/{branch_id}` | Path: `branch_id`; JSON `{"status": "ACTIVE" \| "SUSPENDED"}` | `200`: `BranchResponse` |
| **Verify Branch** | `PATCH /branch/verify-branch/{branch_id}` | Path: `branch_id`; JSON `{"is_verified": boolean}` (default `true`) | `200`: `BranchResponse` |
| **Update Geofencing** | `PATCH /branch/update-geofencing/{branch_id}` | Path: `branch_id`; JSON `BranchGeofenceUpdate` | `200`: `BranchResponse` |
| **Restore Branch** | `PATCH /branch/restore-branch/{branch_id}` | Path: `branch_id` (sets status `ACTIVE`) | `200`: `BranchResponse` |
| **Soft Delete Branch** | `DELETE /branch/delete-branch/{branch_id}` | Path: `branch_id` (sets status `SUSPENDED`) | `200`: `BranchResponse` |

**Exact Branch Schemas**:
```typescript
interface CreateBranchRequest {
  branch_name: string;               // 1..80 chars
  address: string;                   // 1..80 chars
  city: string;                      // 1..80 chars
  state: string;                     // 1..80 chars
  zip_code: string;                  // 1..80 chars
  longitude?: number | null;
  latitude?: number | null;
  geofencing?: number;               // default 100 (>= 0 meters)
  grace_period?: number;             // default 0 (>= 0 minutes)
  total_number_of_paid_leaves?: number; // default 2 (>= 0)
  is_verified?: boolean;             // default false
  status?: "ACTIVE" | "SUSPENDED";   // default "ACTIVE"
}

interface BranchGeofenceUpdateRequest {
  longitude?: number | null;
  latitude?: number | null;
  geofencing?: number | null;
  grace_period?: number | null;
}

interface BranchResponse extends Required<CreateBranchRequest> {
  id: string;                        // UUID
  organisation_id: string;           // UUID
}

interface BranchOverviewResponse {
  branch: BranchResponse;
  total_employees: number;
  active_employees: number;
  total_departments: number;
  total_teams: number;
  total_shifts: number;
}
```

---

### 3.3 Departments & Teams Screen (`/org/departments`, `/org/teams`)

**UI Functionality to Build**:
- **Departments Panel** (requires `"department"` permission on backend!):
  - Table showing `id`, `name`, `branch_id` (mapped to branch name), `department_head` (employee UUID), `department_status` (`"ACTIVATE"` | `"DEACTIVATE"` | `"DELETED"`).
  - Create Department Modal (`name`, optional `branch_id` UUID, optional `department_head` employee UUID). Note: backend returns `200` on `POST /department/create-department`.
  - Soft-delete button (`PUT /department/department?department_name=...`).
- **Teams Panel**:
  - Filter bar (`department_id`, `branch_id`, `name`, `is_activated` -> `GET /team/search` using `department.view`).
  - Team Detail Lookup (`GET /team/?team_id=...`).
  - Create / Edit Team Modal (`department` permission): select `department_id` (`number`), optional `branch_id` (UUID), `team_head` (required employee UUID), `description`, `is_activated` switch.

| Action | Permission (`ORGANISATION`) | Method & Route | Params & Request Schema | Response Shape |
| :--- | :--- | :--- | :--- | :--- |
| **List Departments** | `department` | `GET /department/get-all-department` | — | Direct: `{"departments": DepartmentResponse[]}` |
| **Get Department** | `department` | `GET /department/get-department/{department_name}` | Path: `department_name` | Direct: `DepartmentResponse` |
| **Create Department** | `department` | `POST /department/create-department` | JSON `{"name": string, "branch_id"?: UUID \| null, "department_head"?: UUID \| null}` | Direct: `DepartmentResponse` |
| **Soft Delete Dept** | `department` | `PUT /department/department` | Query: `department_name: string` | Direct: `DepartmentResponse` (`status="DELETED"`) |
| **Search Teams** | `department.view` | `GET /team/search` | Query: `department_id?: int`, `branch_id?: UUID`, `name?: string`, `is_activated?: boolean` | `CommonJSONResponse`: `TeamResponse[]` |
| **Get Team by ID** | `department.view` | `GET /team/` | Query: `team_id: UUID` | `CommonJSONResponse`: `TeamResponse` |
| **Create Team** | `department` | `POST /team/` | JSON `CreateTeam` | `201` `CommonJSONResponse`: `TeamResponse` |
| **Update Team** | `department` | `PUT /team/` | Query: `team_id: UUID`; JSON `UpdateTeam` | `CommonJSONResponse`: `TeamResponse` |

**Exact Schemas**:
```typescript
interface DepartmentResponse {
  id: number;
  name: string;
  branch_id: string | null;
  department_head: string | null;
  department_status: "ACTIVATE" | "DEACTIVATE" | "DELETED";
}

interface CreateTeamRequest {
  name: string;
  department_id: number;
  branch_id?: string | null;
  team_head: string;          // Employee UUID (required)
  description?: string | null;
  is_activated: boolean;
}

interface TeamResponse extends CreateTeamRequest {
  id: string;                 // UUID
}
```

---

### 3.4 Shifts, Organisation Calendar, Holidays & Work Schedule (`/org/shifts`, `/org/calendar`)

**UI Functionality to Build**:
- **Tab 1 — Shifts Manager (`/org/shifts`)**:
  - Table of shifts (`id: int`, `name`, `branch_id` -> branch name, `start_time`, `end_time`, `grace_minutes`, `break_time_minutes`, `break_type`).
  - Create / Edit Shift Modal (`shift.manage`): `name` (max `22` chars!), `branch_id` dropdown (populated from `/branch/get-all-branches`), time pickers formatted `"HH:MM:SS"`, `grace_minutes` (`>= 0`), `break_time_minutes` (`>= 0`, default `0`), `break_type` (non-empty string, default `"UNPAID"` e.g. `"LUNCH"` / `"UNPAID"` / `"PAID"`).
- **Tab 2 — Financial Year Calendar, Weekly Workdays & Holidays (`/org/calendar`)**:
  - **Calendar Setup Card**: Shows active `OrganisationCalendarResponse` (`id`, `name`, `finance_year_start`, `finance_year_end`, `status`) or **"Initialize Financial Calendar"** form if `404 CALENDAR_NOT_FOUND`.
  - **Weekly Work Schedule Grid (Mon–Sun)**: 7-day toggle switches (`day_of_week`, `is_working_day`) created via `POST /organisation-calendar/{calendar_id}/work-schedule` and toggled live via `PATCH /organisation-calendar/work-schedule/{work_schedule_id}`.
  - **Paginated Holidays Table + Add/Edit Modal**: Year selector (`>= 2000`), optional month filter (`1..12`), pagination (`page`, `limit` `1..100`), Holiday type pills (`"NATIONAL"` | `"ORGANIZATION"` | `"OTHER"`), status (`"ACTIVE"` | `"SUSPENDED"` | `"CANCELED"`).

| Action | Permission (`ORGANISATION`) | Method & Route | Params & Request Schema | Response Shape |
| :--- | :--- | :--- | :--- | :--- |
| **List Org Shifts** | `employee.view` | `GET /shifts/` *(or `/shifts/organisation/{organisation_id}`)* | Optional path `organisation_id` | Direct: `ShiftResponse[]` |
| **Get Shift** | `employee.view` | `GET /shifts/{shift_id}` | Path: `shift_id: number` | Direct: `ShiftResponse` |
| **Create Shift** | `shift.manage` | `POST /shifts/` | JSON `ShiftCreate` | Direct: `ShiftResponse` |
| **Update Shift** | `shift.manage` | `PUT /shifts/{shift_id}` | Path: `shift_id: number`; JSON `ShiftUpdate` | Direct: `ShiftResponse` |
| **Delete Shift** | `shift.manage` | `DELETE /shifts/{shift_id}` | Path: `shift_id: number` | Direct: `{"message": "Shift deleted successfully"}` |
| **Create Calendar** | `shift.manage` | `POST /organisation-calendar/{organisation_id}` | Path: `organisation_id`; JSON `OrganisationCalendarCreate` | `201` `CommonJSONResponse`: `OrganisationCalendarResponse` |
| **Get Calendar** | `employee.view` | `GET /organisation-calendar/{organisation_id}` | Path: `organisation_id` | Direct: `OrganisationCalendarResponse` |
| **Update Calendar** | `shift.manage` | `PATCH /organisation-calendar/{organisation_id}` | Path: `organisation_id`; JSON `OrganisationCalendarUpdate` | Direct: `OrganisationCalendarResponse` |
| **Create Holiday** | `shift.manage` | `POST /organisation-calendar/{calendar_id}/holidays` | Path: `calendar_id`; JSON `HolidayCreate` | `201` Direct: `HolidayResponse` |
| **List Holidays** | `employee.view` | `GET /organisation-calendar/{organisation_id}/holidays` | Query: `year (>=2000)`, `month? (1..12)`, `page=1`, `limit=10 (1..100)` | Direct: `{"items": HolidayResponse[], "total": number, "page": number, "limit": number}` |
| **Update Holiday** | `shift.manage` | `PATCH /organisation-calendar/holidays/{holiday_id}` | Path: `holiday_id`; JSON `HolidayUpdate` | Direct: `HolidayResponse` |
| **Add Workday Rule** | `shift.manage` | `POST /organisation-calendar/{calendar_id}/work-schedule` | Path: `calendar_id`; JSON `{"day_of_week": string, "is_working_day": boolean}` | `201` Direct: `OrganisationWorkScheduleResponse` |
| **List Work Schedule** | `employee.view` | `GET /organisation-calendar/{organisation_id}/work-schedule` | Path: `organisation_id` | Direct: `OrganisationWorkScheduleResponse[]` |
| **Update Workday** | `shift.manage` | `PATCH /organisation-calendar/work-schedule/{work_schedule_id}` | Path: `work_schedule_id`; JSON `{"day_of_week"?, "is_working_day"?}` | Direct: `OrganisationWorkScheduleResponse` |

**Exact Schemas**:
```typescript
interface ShiftCreateRequest {
  name: string;                    // maxLength 22
  organisation_id?: string | null; // optional; auto-filled from JWT for ORGANISATION users
  branch_id: string;               // UUID (required)
  start_time: string;              // "09:00:00"
  end_time: string;                // "17:00:00"
  grace_minutes: number;           // >= 0
  break_time_minutes?: number;     // default 0 (>= 0)
  break_type?: string;             // default "UNPAID", minLength 1
}

interface ShiftResponse extends Required<Omit<ShiftCreateRequest, "organisation_id">> {
  id: number;
  organisation_id: string;
}

interface OrganisationCalendarCreateRequest {
  name: string;
  finance_year_start: string;      // "YYYY-MM-DD"
  finance_year_end: string;        // "YYYY-MM-DD" (>= start)
  status: string;                  // e.g. "ACTIVE"
}

interface OrganisationCalendarResponse extends OrganisationCalendarCreateRequest {
  id: string;                      // UUID
  organisation_id: string;
  organisation_branch_id: string | null;
}

interface HolidayCreateRequest {
  holidays_date: string;           // "YYYY-MM-DD"
  name: string;
  description?: string;            // default ""
  type_of_holiday: "NATIONAL" | "ORGANIZATION" | "OTHER";
  status: "ACTIVE" | "SUSPENDED" | "CANCELED";
}

interface HolidayResponse extends Required<HolidayCreateRequest> {
  id: string;                      // UUID
  organisation_calender_id: string; // note backend spelling "calender"
}
```

---

### 3.5 Employee Directory, Onboarding & Employee Documents (`/org/employees`)

**UI Functionality to Build**:
- **Employee Directory Table (`/org/employees`)**: Calls `GET /employees/get-all-employees` (`employee.view`). Support client-side search by `full_name`, `email`, `employee_code`, and filters by `organisation_branch_id` & `department`. Show avatar (`profile_picture` normalized with `/uploads/` if relative), branch badge, designation, join date, and quick drawer link.
- **2-Step Employee Onboarding Wizard (`employee.create`)**:
  - Auto-populate `employee_code` via `GET /employees/create-employee-employeecode` on modal open (editable or leave `null`).
  - Step 1 (Work Info): `full_name`, `email`, `employee_code`, `organisation_branch_id` (select from `/branch/get-all-branches`), `department` (name string), `designation`, `join_date`, `employee_status` (`"ACTIVE"` | `"SUSPENDED"` | `"DELETE"`).
  - Step 2 (Personal Details `employee_details`): `dob`, `gender` (`"male"` | `"female"` | `"other"`), `marital_status` (`"SINGLE"` | `"MARRIED"` | `"UNMARRIED"`), `address`, `city`, `state`. Backend creates user + employee + details + dispatches welcome email.
- **Employee Profile & Action Tabs (`/org/employees/:employee_code`)**:
  - **Edit Personal Details Modal (`employee.update`)** -> `PUT /employees/update-employee-details/{employee_code}`
  - **Change Status Dropdown (`employee.update`)** -> `PUT /employees/update-employee-status/{employee_code}`
  - **Assign Role Dropdown (`role.manager`)** -> Populate options from `/organisation-role-management/get-all-role` -> `POST /employees/assign-role-to-employee`
  - **Soft Delete Employee Button (`employee.delete`)** -> `DELETE /employees/delete-employee/{employee_code}`
  - **Admin KYC Documents Manager Tab** (view/download requires `employee.view`; upload bulk/single requires `employee.update`; delete requires `employee.delete`): Supports `photo` (`<= 5 MB` JPG/PNG/WEBP), `aadhaar`, `pan`, and `resume` (`<= 10 MB` PDF/JPG/PNG/WEBP).

| Action | Permission (`ORGANISATION`) | Method & Route | Params & Request | Response Shape |
| :--- | :--- | :--- | :--- | :--- |
| **Generate Next Emp Code** | `employee.create` | `GET /employees/create-employee-employeecode` | — | Direct: `string` (e.g. `"EMP002"`) |
| **Create Employee** | `employee.create` | `POST /employees/create-employee` | JSON `CreateEmployee` | Direct: `EmployeeResponse` |
| **List All Employees** | `employee.view` | `GET /employees/get-all-employees` | — | Direct: `EmployeeResponse[]` |
| **Get Employee Details** | `employee.view` | `GET /employees/get-employee` | Query: `employee_code: string` | Direct: `EmployeeResponse` |
| **Update Emp Details** | `employee.update` | `PUT /employees/update-employee-details/{employee_code}` | Path: `employee_code`; JSON `EmployeeDetailsUpdate` | Direct: `EmployeeDetailsResponce` |
| **Update Emp Status** | `employee.update` | `PUT /employees/update-employee-status/{employee_code}` | Path: `employee_code`; JSON `{"employee_status": "ACTIVE" \| "SUSPENDED" \| "DELETE"}` | Direct: `EmployeeResponse` |
| **Soft Delete Employee** | `employee.delete` | `DELETE /employees/delete-employee/{employee_code}` | Path: `employee_code` | Direct: `{"message": ..., "employee_code": ...}` |
| **Assign Role to Emp** | `role.manager` | `POST /employees/assign-role-to-employee` | **Query**: `employee_code: string`, `role_name: string` | Direct: `EmployeeResponse` |
| **Admin Upload Docs (Bulk)** | `employee.update` | `POST /employees/{employee_code}/documents/upload` | Path: `employee_code`; Multipart optional `photo`, `aadhaar`, `pan`, `resume` | `CommonJSONResponse`: `EmployeeDocumentResponse` |
| **Admin Upload Doc (Single)** | `employee.update` | `POST /employees/{employee_code}/documents/{document_type}` | Path: `employee_code`, `document_type` (`photo\|aadhaar\|pan\|resume`); Multipart `file` | `CommonJSONResponse`: `EmployeeDocumentResponse` |
| **Admin Get Emp Docs** | `employee.view` | `GET /employees/{employee_code}/documents` | Path: `employee_code` | `CommonJSONResponse`: `EmployeeDocumentResponse` |
| **Admin Download Doc** | `employee.view` | `GET /employees/{employee_code}/documents/{document_type}/download` | Path: `employee_code`, `document_type` | Binary `FileResponse` (use `blob`) |
| **Admin Delete Doc** | `employee.delete` | `DELETE /employees/{employee_code}/documents/{document_type}` | Path: `employee_code`, `document_type` | `CommonJSONResponse`: `EmployeeDocumentDeleteResponse` |

**Exact Employee & Document Schemas**:
```typescript
interface CreateEmployeeRequest {
  full_name: string;
  email: string;
  employee_code: string | null;
  employee_status: "ACTIVE" | "SUSPENDED" | "DELETE";
  department: string | null;            // Department name (looked up by name)
  designation: string | null;
  organisation_branch_id?: string | null; // Branch UUID
  join_date: string;                    // "YYYY-MM-DD"
  employee_details: {
    dob: string;                        // "YYYY-MM-DD"
    gender: string;                     // "male" | "female" | "other"
    marital_status: string;             // "SINGLE" | "MARRIED" | "UNMARRIED"
    address: string;                    // <= 30 chars in DB column
    city: string;                       // <= 30 chars in DB column
    state: string;                      // <= 30 chars in DB column
  };
}

interface EmployeeDetailsUpdateRequest {
  dob: string;                          // Required "YYYY-MM-DD"
  gender?: string | null;
  marital_status?: string | null;
  address?: string | null;
  city?: string | null;
  state?: string | null;
}

interface EmployeeResponse {
  full_name: string | null;
  email: string | null;
  employee_code: string;
  department: string | null;            // Stringified department ID (or null)
  designation: string | null;
  organisation_branch_id: string | null;
  join_date: string | null;
  dob: string | null;
  address: string | null;
  city: string | null;
  state: string | null;
  profile_picture: string | null;
}

interface EmployeeDocumentResponse {
  id: string;                           // UUID
  employee_id: string;                  // UUID
  employee_code: string | null;
  full_name: string | null;
  photo_url: string | null;             // Already normalized to "/uploads/..."
  aadhaar_document_url: string | null;
  pan_document_url: string | null;
  resume_url: string | null;
  created_at: string | null;
  updated_at: string | null;
}

interface EmployeeDocumentDeleteResponse {
  document_type: "photo" | "aadhaar" | "pan" | "resume";
  deleted: boolean;
  documents: EmployeeDocumentResponse;
}
```

---

### 3.6 Attendance Regularization & Absentee Console (`/org/attendance`)

**UI Functionality to Build**:
- **Daily Absentee List Panel (`attendance.view`)**: Date picker (`YYYY-MM-DD`, defaults to today) calling `GET /attendance-manage/absent-list`. Backend returns `string[]` of active `employee_code`s who have no attendance record for that date. Cross-reference with cached employee directory (`GET /employees/get-all-employees`) to display employee names, designations, and branches!
- **Row Quick Action — Mark Absent (`attendance.update`)**: Button next to each code in the absentee table -> `POST /attendance-manage/mark-absent?employee_code=...&attendance_date=...`.
- **Attendance Regularization Modal (`attendance.update`)**: Form specifying `employee_code`, `date` (`YYYY-MM-DD`), optional `status` (`"PRESENT"` | `"ABSENT"` | `"LEAVE"`), `punchin_time` (`"HH:MM:SS"`), `punchout_time` (`"HH:MM:SS"`), `work_mode` (`"WFO"` | `"WFH"`).
- **Delete Attendance Record Button (`attendance.update`)**: Confirm modal -> `DELETE /attendance-manage/delete-attendance?employee_code=...&attendance_date=...`.

| Action | Permission (`ORGANISATION`) | Method & Route | Params & Request | Response Shape |
| :--- | :--- | :--- | :--- | :--- |
| **List Absent Employees** | `attendance.view` | `GET /attendance-manage/absent-list` *(avoid deprecated `/abesent-list`)* | Query: `attendance_date` (`YYYY-MM-DD` / flexible date) | Direct: `string[]` (employee codes) |
| **Regularize Attendance** | `attendance.update` | `PATCH /attendance-manage/update` | JSON `AttendanceUpdate` | Direct: `AttendanceResponse` |
| **Mark Employee Absent** | `attendance.update` | `POST /attendance-manage/mark-absent` | Query: `employee_code`, `attendance_date` | Direct: `AttendanceResponse` |
| **Delete Attendance** | `attendance.update` | `DELETE /attendance-manage/delete-attendance` | Query: `employee_code`, `attendance_date` | `CommonJSONResponse`: `{"employee_code": string, "date": string}` |

**Exact Request/Response Schemas**:
```typescript
interface AttendanceUpdateRequest {
  employee_code: string;
  date: string;                         // "YYYY-MM-DD"
  status?: "PRESENT" | "ABSENT" | "LEAVE" | null;
  punchin_time?: string | null;         // "HH:MM:SS"
  punchout_time?: string | null;        // "HH:MM:SS"
  work_mode?: "WFO" | "WFH" | null;
}

interface AttendanceResponse {
  punchin_time: string | null;
  punchout_time: string | null;
  face_profile: string | null;
  distance_meters: number | null;
  distance_kilometers: number | null;
}
```

---

### 3.7 Leave Approvals & Request Adjustments (`/org/leaves`)

**UI Functionality to Build**:
- **Multi-Tab Queue View (`leave.view`)**:
  - **All Pending** (`GET /leave-management/leave-approval/pending`)
  - **Filter Pending by Department** (`GET /leave-management/leave-approval/{department_name}`)
  - **Filter Pending by Employee** (`GET /leave-management/leave-approval/pending/{employee_code}`)
  - **Approved by Department** (`GET /leave-management/leave-approval/approve/{department}`)
  - **Rejected Leaves** (`GET /leave-management/leave-approval/rejected`, optional `employee_code` query)
- **Row Actions (Gated per Permission & `status === "PENDING"`)**:
  - **Approve** (`leave.approve`) -> `PUT /leave-management/leave-approval/{employee_code}`
  - **Reject** (`leave.reject`) -> `PUT /leave-management/leave-rejection/{employee_code}`
  - **Modify Pending Dates / Reason** (`leave.update`) -> `PUT /leave-management/leave-update/{employee_code}?leave_id={uuid}`
- **Important UI Requirement**: Both `Approve` and `Reject` require `LeaveApproval` body `{ leave_id: UUID, employee_id: UUID }`. Because `LeaveResponseWithEmployeeCode` returns `id` and `employee_code` without `employee_id`, pass `leave_id` plus a valid employee UUID (`LeaveService._update_leave_status` resolves the employee via the `employee_code` path parameter while `LeaveApproval` requires `employee_id: UUID` in the body), or coordinate adding `employee_id` to `LeaveResponseWithEmployeeCode` if strict validation is desired.

| Action | Permission (`ORGANISATION`) | Method & Route | Params & Body | Response (Direct JSON) |
| :--- | :--- | :--- | :--- | :--- |
| **All Pending Leaves** | `leave.view` | `GET /leave-management/leave-approval/pending` | — | `LeaveResponseWithEmployeeCode[]` |
| **Pending by Employee** | `leave.view` | `GET /leave-management/leave-approval/pending/{employee_code}` | Path: `employee_code` | `LeaveRecordResponseList` |
| **Pending by Department** | `leave.view` | `GET /leave-management/leave-approval/{department_name}` | Path: `department_name` | `LeaveResponseWithEmployeeCode[]` |
| **Approved by Department** | `leave.view` | `GET /leave-management/leave-approval/approve/{department}` | Path: `department` | `LeaveResponseWithEmployeeCode[]` |
| **Rejected Leaves** | `leave.view` | `GET /leave-management/leave-approval/rejected` | Optional Query: `employee_code` | `LeaveResponseWithEmployeeCode[]` |
| **Edit Pending Leave** | `leave.update` | `PUT /leave-management/leave-update/{employee_code}` | Path: `employee_code`; **Query**: `leave_id: UUID`; JSON `LeaveUpdate` | `LeaveResponse` |
| **Approve Leave** | `leave.approve` | `PUT /leave-management/leave-approval/{employee_code}` | Path: `employee_code`; JSON `{"leave_id": UUID, "employee_id": UUID}` | `LeaveResponse` |
| **Reject Leave** | `leave.reject` | `PUT /leave-management/leave-rejection/{employee_code}` | Path: `employee_code`; JSON `{"leave_id": UUID, "employee_id": UUID}` | `LeaveResponse` |

**Exact Leave Schemas**:
```typescript
interface LeaveUpdateRequest {
  start_date?: string | null; // "YYYY-MM-DD"
  end_date?: string | null;   // "YYYY-MM-DD"
  reason?: string | null;
}

interface LeaveApprovalRequest {
  leave_id: string;           // UUID
  employee_id: string;        // UUID (any valid UUID satisfies schema; service resolves employee by employee_code path param)
}

interface LeaveResponse {
  id: string | null;
  start_date: string;
  end_date: string;
  reason: string;
  status: "PENDING" | "APPROVED" | "REJECTED";
  approved_by: string | null;
  approved_at: string | null; // ISO datetime
}

interface LeaveResponseWithEmployeeCode extends Omit<LeaveResponse, "id"> {
  id: string;
  employee_code: string;
}
```

---

### 3.8 Organisation Roles & Permissions Matrix (`/org/roles`)

**UI Functionality to Build**:
- **Roles List (`role.view`)**: Displays custom & default org roles (`name`, `description`). Clicking a role loads its granted permission names (`GET .../roles/{role_name}/permissions`).
- **Create Role Modal (`role.manager`)**: `name` + `description`.
- **Permission Assignment Matrix (`role.manager` + `role.view`)**: Fetch all assignable org permissions (`GET .../get-all-permissions`), pre-check permissions already assigned to the selected role, and save via `POST .../assign-permission-role/{role_name}/permissions` using `ListOFPermissions` (`CreatePermision[]` items with `scope: "ORGANISATION"`, `assignable: true`, `name`, `description`).

| Action | Permission (`ORGANISATION`) | Method & Route | Request Schema | Response Shape |
| :--- | :--- | :--- | :--- | :--- |
| **Create Role** | `role.manager` | `POST /organisation-role-management/create-role` | JSON `{"name": string, "description": string}` | Direct: `OrganisationRoles` ORM |
| **List All Roles** | `role.view` | `GET /organisation-role-management/get-all-role` | — | `CommonJSONResponse`: `OrganisationRoleResponse[]` |
| **Get Role by Name** | `role.view` | `GET /organisation-role-management/get-role-by-name/{role_name}` | Path: `role_name` | `CommonJSONResponse`: `OrganisationRoleResponse` |
| **Assign Permissions** | `role.manager` | `POST /organisation-role-management/assign-permission-role/{role_name}/permissions` | Path: `role_name`; JSON `ListOFPermissions` | `CommonJSONResponse`: `OrganisationRoleResponse` |
| **Get Role Permissions** | `role.view` | `GET /organisation-role-management/roles/{role_name}/permissions` | Path: `role_name` | `CommonJSONResponse`: `string[]` |
| **List Assignable Org Perms** | `role.view` | `GET /organisation-role-management/get-all-permissions` | — | `CommonJSONResponse`: `PermissionResponse[]` |

---

### 3.9 Future / Unmounted Org Screens: Payroll Runs, Salary Structures & Payslips
The backend already defines PostgreSQL models, Pydantic schemas, and Celery workers (`app/tasks/payroll_worker.py`) for `EmployeeSalaryStructure`, `SalaryComponent`, `PayRoll`, and `PaySlip` (`pdf_url`), **but no HTTP routers are mounted yet**. Place `/org/payroll` and `/me/payslips` behind `ENABLE_PAYROLL_UI = false`.

---

## 4. Portal 3: End-User (Employee) Self-Service Dashboard & Portal (`employee_id !== null`)

This portal serves regular employees **and** Admins/HR/Managers when switched to **"My Employee View"**. It is optimized for mobile-first & desktop responsive self-service.

### 4.1 Employee Shell, Navigation & Home Dashboard (`/me/dashboard`)

#### Navigation Tabs (Bottom Tab Bar on Mobile / Left Nav on Web)
1. **Home / Punch** (`/me/dashboard` & `/me/punch`) — requires `employee_id !== null` (recommend UI check `attendance.punch` for the Punch CTA if strictly enforcing seeded roles)
2. **My Attendance** (`/me/attendance`) — requires `employee_id !== null`
3. **My Leaves** (`/me/leaves`) — requires `can("ORGANISATION", "leave.self.request")`
4. **Profile, Face ID & Docs** (`/me/profile`, `/me/documents`) — profile/face always available to `employee_id !== null`; **My Documents tab** requires `can("ORGANISATION", "employee.view")`

#### Employee Home Dashboard Cards (`/me/dashboard`)
1. **Live Attendance & Geofence Hero Card**:
   - Fetches `GET /employee/attendance/today` + GPS coordinates -> `GET /employee/attendance/distance`.
   - Displays:
     - Greeting & `WorkMode` badge (`WFO` vs `WFH`) + assigned `branch_name`
     - Geofence status pill: **In Range (`18.4 m / 100 m allowed`)** (green) or **Outside Geofence (`240 m away`)** (amber/red)
     - Current state CTA:
       - `404` or `!is_punchin` -> **"Punch In Now"**
       - `is_punchin && !is_punchout` -> Shows check-in time + selfie thumbnail + **"Punch Out Now"**
       - `is_punchout` -> Shows completed shift summary (`punchin_time` -> `punchout_time`) + check-in/out snapshots.
2. **Face Biometric Readiness Banner**: If a punch or diagnostic check returns `404 NOT_FOUND` ("face data not found"), prompt **"Complete Face Registration"** -> navigates to `/me/profile`.
3. **Quick Stats Row**:
   - **My Leaves Summary Card** (`leave.self.request`): Call `GET /leave-request/leave-list` -> count `PENDING` / `APPROVED` leaves + **"Apply Leave"** quick button.
   - **Upcoming Holidays & Workdays Card** (`employee.view`): Call `GET /organisation-calendar/{organisation_id}/holidays?year=<YYYY>&month=<MM>&page=1&limit=3` & `/work-schedule` (using `organisation_id` from JWT!).

---

### 4.2 Live Geofence Distance Check & Face Punch-In / Punch-Out (`/me/punch`)

**Step-by-Step Client UI Flow**:
1. Request high-accuracy GPS (`enableHighAccuracy: true`) -> call `GET /employee/attendance/distance?employee_latitude=...&employee_longitude=...`.
2. Render live office pin & distance meter (`distance_meters`, `distance_kilometers`, `allowed_radius_meters`, `within_geofence`, `location_source`: `"branch"` or `"organisation"`, `branch_name`, `office_latitude`, `office_longitude`).
   - If `work_mode === "WFO"` and `within_geofence === false`, show clear warning banner with **"Refresh GPS"** button (note: backend still enforces `403 OUT_OF_OFFICE_PREMISES` server-side).
   - If `work_mode === "WFH"`, backend evaluates distance if office coords exist without blocking out-of-premises punches.
3. Open front-facing live camera preview (`getUserMedia({ video: { facingMode: "user" } })` on Web; native camera on iOS/Android).
4. **Client-Side Photo Compression**: Resize captured frame on canvas to `640–800px` max dimension, JPEG quality `0.80` (`~60–150 KB`, strictly `<= 5 MB` server limit, `image/jpeg|png|webp`). Show preview & **"Submit Punch In / Out"**.
5. Handle errors explicitly:
   - `403 OUT_OF_OFFICE_PREMISES` -> Show exact distance & allowed radius meters from `error.message`
   - `401 FACE_MISMATCH` -> Prompt better lighting / center face and retry
   - `404 FACE_NOT_DETECT` -> Prompt centering face clearly in frame
   - `404 NOT_FOUND` -> Prompt completing Face Registration first
   - `409` -> Display returned `punchin_time` / `punchout_time` and sync today card

| Action | Method & Route | Query Params & Body | Response (`CommonJSONResponse`) |
| :--- | :--- | :--- | :--- |
| **Pre-Check Office Distance** | `GET /employee/attendance/distance` | Query: `employee_latitude: number`, `employee_longitude: number` | `200`: `OfficeDistanceResponse` |
| **Punch In** | `POST /employee/attendance/punch-in` | Query: `employee_latitude: number`, `employee_longitude: number`; **Multipart**: `face_image` (`File <= 5 MB`) | `201`: `AttendanceResponse` *(or `409` with `{punchin_time, punchout_time}`)* |
| **Punch Out** | `POST /employee/attendance/punch-out` | Query: `employee_latitude: number`, `employee_longitude: number`; **Multipart**: `face_image` (`File <= 5 MB`) | `200`: `AttendanceResponse` *(or `400`/`409`)* |

**Exact Distance Response Schema**:
```typescript
interface OfficeDistanceResponse {
  distance_meters: number;
  distance_kilometers: number;
  allowed_radius_meters: number;
  within_geofence: boolean;
  work_mode: "WFO" | "WFH";
  location_source: "branch" | "organisation" | string;
  branch_id: string | null;       // UUID
  branch_name: string | null;
  office_latitude: number;
  office_longitude: number;
}
```

---

### 4.3 My Attendance History, Date Lookup & Monthly Calendar (`/me/attendance`)

**UI Functionality to Build**:
- **Today Status Bar**: `GET /employee/attendance/today` (same handler as `/today-attendance`).
- **Single-Date Inspector**: Date picker -> `GET /employee/attendance/self-attendance?attendance_date=YYYY-MM-DD` (handles `404` gracefully as "No record / Weekend / Leave").
- **Monthly Paginated Log & Snapshot Lightbox**: Month (`1..12`) + Year (`>= 2020`) picker + pagination controls (`page`, `page_size` `1..100`) calling canonical `GET /employee/attendance/month-attendance` (do not call deprecated `/employee/attendance/employee/month-attendance`). Render check-in & check-out selfies from `punchin_face_profile` and `punchout_face_profile` (`/uploads/...`).

| Action | Method & Route | Query Params | Response (`CommonJSONResponse`) |
| :--- | :--- | :--- | :--- |
| **Today's Attendance** | `GET /employee/attendance/today` *(alias `/today-attendance`)* | — | `{punchin_time, punchout_time, face_profile, punchin_face_profile, punchout_face_profile, is_punchin, is_punchout, status, work_mode, attendance_date}` *(or `404`)* |
| **Lookup Date Attendance** | `GET /employee/attendance/self-attendance` | Query: `attendance_date: string` (`YYYY-MM-DD`) | Same `CommonJSONResponse` shape as `/today` *(or `404`)* |
| **Monthly Paginated Logs** | `GET /employee/attendance/month-attendance` | Query: `month (1..12)`, `year (>=2020)`, `page? (>=1)`, `page_size? (1..100)` | `EmployeeAttendanceMonthResponse` |

**Exact Monthly Response Schema**:
```typescript
interface EmployeeAttendanceByMonth {
  employee_code: string;
  attendance_date: string;              // "YYYY-MM-DD"
  punchin_time: string | null;          // "HH:MM:SS.ffffff"
  punchout_time: string | null;
  punchin_face_profile: string | null;  // Normalized "/uploads/..."
  punchout_face_profile: string | null; // Normalized "/uploads/..."
}

interface EmployeeAttendanceMonthResponse {
  data: EmployeeAttendanceByMonth[];
  page: number;
  page_size: number;
  total: number;
}
```

---

### 4.4 My Leaves & Apply Leave Screen (`/me/leaves`)

**Required Permission**: `leave.self.request`.

**UI Functionality to Build**:
- **My Leave History Table / Cards**: Filter client-side by `PENDING` (amber), `APPROVED` (green), `REJECTED` (red) showing date span, reason, and `approved_at` timestamp.
- **Apply Leave Modal**: Start Date + End Date pickers (`end_date >= start_date`) + Reason textarea (`5..300` characters enforced both client-side and by Pydantic `LeaveCreate`).

| Action | Method & Route | Request Schema | Response (Direct JSON) |
| :--- | :--- | :--- | :--- |
| **List My Leaves** | `GET /leave-request/leave-list` | — | `{"employee_code": string, "employee_name": string, "leave_response": LeaveResponse[]}` |
| **Apply Leave** | `POST /leave-request/request-leave` | JSON `{"start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD", "reason": string (5..300)}` | `LeaveResponse` |

---

### 4.5 My Profile, Face Registration & KYC Documents Locker (`/me/profile`, `/me/documents`)

**UI Functionality to Build**:
- **Personal & Work Profile Card (`/me/profile`)**: Calls `GET /organisation-user/employee` + `GET /organisation-user/employee-profile-image`. Displays `full_name`, `email`, `employee_code`, `department`, `designation`, `organisation_branch_id`, `join_date`, `dob`, `address`, `city`, `state`, and avatar.
- **Avatar Upload Button**: Accepts `jpg`/`jpeg`/`png`/`webp` (`<= 5 MB`) via multipart field `image`.
- **Face Biometric Setup & Diagnostic Test Card**:
  - **Register / Update Face ID**: Live selfie capture (compressed `640–800px` JPEG) -> `POST /organisation-user/employee-face-register` (`image_file`).
  - **Test Face Recognition**: Diagnostic capture -> `POST /organisation-user/employee-face-verify` (`image_file`), displaying `face_similarity` score & `confidence` percentage.
- **My Documents Locker (`/me/documents` — gated by `can("ORGANISATION", "employee.view")`)**:
  - 4 Document Slots: **Passport Photo** (`photo`, image-only `<= 5 MB`), **Aadhaar Card** (`aadhaar`, PDF/image `<= 10 MB`), **PAN Card** (`pan`, PDF/image `<= 10 MB`), **Resume** (`resume`, PDF/image `<= 10 MB`).
  - Supports **View** (`GET /organisation-user/documents`), **Bulk Upload** (`/upload`), **Single Upload/Replace** (`/{document_type}`), **Authenticated Download** (`/{document_type}/download` as Blob), and **Delete** (`DELETE /{document_type}`).

| Action | Permission / Gate | Method & Route | Request / Multipart Field | Response Shape |
| :--- | :--- | :--- | :--- | :--- |
| **Get My Profile** | `employee_id != null` | `GET /organisation-user/employee` | — | `CommonJSONResponse`: `EmployeeResponse` |
| **Get Profile Image** | `employee_id != null` | `GET /organisation-user/employee-profile-image` | — | `CommonJSONResponse`: `{"profile_image_url": string \| null}` |
| **Upload Profile Image** | `employee_id != null` | `POST /organisation-user/employee-profile-image` | Multipart: `image` (`<= 5 MB`) | Direct JSON: `{"message": "Profile image uploaded successfully", "path": string}` |
| **Register / Re-Enroll Face** | `employee_id != null` | `POST /organisation-user/employee-face-register` | Multipart: `image_file` (`<= 5 MB`) | `201` JSON: `{"success": true, "message": "Face successfully registered"}` |
| **Verify Face (Diagnostic)** | `employee_id != null` | `POST /organisation-user/employee-face-verify` | Multipart: `image_file` (`<= 5 MB`) | `200` JSON: `{"success": true, "data": {"face_similarity": number, "confidence": number}}` |
| **Bulk Upload My Docs** | `employee.view` | `POST /organisation-user/documents/upload` | Multipart optional: `photo`, `aadhaar`, `pan`, `resume` | `CommonJSONResponse`: `EmployeeDocumentResponse` |
| **Upload Single My Doc** | `employee.view` | `POST /organisation-user/documents/{document_type}` | Path: `document_type`; Multipart: `file` | `CommonJSONResponse`: `EmployeeDocumentResponse` |
| **Get My Docs Metadata** | `employee.view` | `GET /organisation-user/documents` | — | `CommonJSONResponse`: `EmployeeDocumentResponse` |
| **Download My Doc** | `employee.view` | `GET /organisation-user/documents/{document_type}/download` | Path: `document_type` | Binary `FileResponse` (Blob) |
| **Delete My Doc** | `employee.view` | `DELETE /organisation-user/documents/{document_type}` | Path: `document_type` | `CommonJSONResponse`: `EmployeeDocumentDeleteResponse` |

---

## 5. Shared Frontend Contracts: Exact Enums, TypeScript DTOs & Client Rules

### 5.1 Exact Backend Enum Literals (Copy-Ready TypeScript Unions)

Match these string literals **character-for-character** (including intentional backend spellings highlighted below):

```typescript
export type AccountType = "SYSTEM" | "ORGANISATION";
export type PermissionScope = "ORGANISATION" | "SYSTEM";
export type DeviceType = "android" | "ios" | "web";

export type UserStatus = "ACTIVE" | "SUSPENDED" | "DELETED";
export type OrganizationStatus = "ACTIVE" | "SUSPENDED";
export type EmployeeStatus = "ACTIVE" | "SUSPENDED" | "DELETE"; // NOTE: "DELETE", not "DELETED"

export type EmployeeDocumentType = "photo" | "aadhaar" | "pan" | "resume";
export type WorkMode = "WFO" | "WFH";
export type AttendanceStatus = "PRESENT" | "ABSENT" | "LEAVE";
export type AttendanceEvidenceType = "CHECKIN" | "CHECKOUT";
export type LeaveStatus = "PENDING" | "APPROVED" | "REJECTED";
export type DepartmentStatus = "ACTIVATE" | "DEACTIVATE" | "DELETED";

export type Gender = "male" | "female" | "other";
export type MaritalStatus = "SINGLE" | "MARRIED" | "UNMARRIED";

export type HolidayType = "NATIONAL" | "ORGANIZATION" | "OTHER";
export type HolidayStatus = "ACTIVE" | "SUSPENDED" | "CANCELED";

// Subscription enums (note exact backend spellings: PREMIMUM, UNDFIND, SUPRNDED)
export type SubscriptionTypeORG = "FREEMIUM" | "BASIC" | "PREMIMUM";
export type SubscriptionDurationORG = "UNDFIND" | "YEARLY" | "MONTHLY";
export type SubscriptionStatusORG = "ACTIVE" | "EXPIRED" | "SUPRNDED";

// Future / Payroll enums (model layer ready; HTTP APIs not mounted yet)
export type PayrollStatus = "DRAFT" | "PENDING" | "PROCESSING" | "PROCESSED" | "COMPLETED" | "FAILED" | "REJECTED";
export type PayRollPeriod = "DAILY" | "WEEKLY" | "MONTHLY" | "YEARLY" | "UNKNOWN";
export type SalaryComponentType = "DEDUCTION" | "EARRING"; // NOTE exact spelling "EARRING"
```

---

### 5.2 Hardware, Media Compression, GPS, Date & Timezone Requirements

1. **Image & Document Upload Limits**:
   - **Selfies (`/punch-in`, `/punch-out`, `/employee-face-register`, `/employee-face-verify`) & Profile Image / KYC `photo`**:
     - Allowed formats: `jpg`, `jpeg`, `png`, `webp` (max `5 MB`).
     - **Required Frontend Optimization**: Downscale camera snapshots client-side to **`640–800px` max width/height JPEG (`quality ~0.80`, ~`60–150 KB`)** before upload. InsightFace detects at `640x640`, so smaller payloads upload ~10x faster over mobile networks and reduce server memory pressure without hurting ArcFace cosine similarity (`> 0.65` match threshold).
   - **KYC Documents (`aadhaar`, `pan`, `resume`)**:
     - Allowed formats: `pdf`, `jpg`, `jpeg`, `png`, `webp` (max **`10 MB`** per file).
2. **Static `/uploads` URL Resolution**:
   - Document URLs (`photo_url`, `aadhaar_document_url`, `pan_document_url`, `resume_url`) and monthly attendance snapshot URLs (`punchin_face_profile`, `punchout_face_profile`) already begin with `/uploads/...` -> prefix only with `API_BASE_URL`.
   - Profile photo paths from `GET /organisation-user/employee` (`profile_picture`) or `POST /organisation-user/employee-profile-image` (`path`) may be relative without `/uploads/` -> normalize with:
     ```typescript
     const resolveMediaUrl = (path: string) =>
       path.startsWith("/") || path.startsWith("http") ? path : `${API_BASE_URL}/uploads/${path}`;
     ```
3. **Geolocation & Geofence Priority Rule**:
   - Always request high-accuracy GPS (`enableHighAccuracy: true`) with explicit user permission prompt & retry guidance if denied.
   - Server evaluates assigned **Branch** (`latitude`, `longitude`, `geofencing` radius in meters) first; if branch coordinates are absent, it falls back to **Organisation** (`latitude`, `longitude`, `allowed_radius`).
4. **Dates, Times & Timezone**:
   - Send all dates in ISO `YYYY-MM-DD` and times as `"HH:MM:SS"`.
   - Backend timezone / payroll beat defaults to `Asia/Kolkata` (`compose.yaml`, `celery_app.py`), while attendance punch timestamps are stored as naive `TIME` (`datetime.now().time()`).
5. **CORS Configuration**:
   - Backend `CORS_ORIGINS` defaults to `http://localhost:3000`, `http://localhost:5173`, `http://127.0.0.1:3000`, and `http://127.0.0.1:5173` with `allow_credentials=true`. Production/staging frontend origins must be added to `CORS_ORIGINS` in the backend `.env`.

---

### 5.3 Backend Caveats & Pending Endpoints Checklist

Frontend leads should track these exact codebase details during sprint planning:

| Category | Current Backend State | Frontend Action / Workaround |
| :--- | :--- | :--- |
| **Branch RBAC** | `/branch/*` validates Bearer JWT and `organisation_id`, but route decorators do not yet enforce `PermissionChecker("branch.manage", "ORGANISATION")`. | Enforce `branch.manage` / `organisation.admin` / `"*"` guard in the frontend router & sidebar. |
| **Organisation List (`SYSTEM`)** | Only `GET /organisation/get_organisation/{organisation_code}` exists; no `GET /organisation/list`. | Build `/system/organisations` around a clean `organisation_code` search bar (and optional client recent-lookups history) until list pagination is added. |
| **Employee Permissions on Self Docs** | `/organisation-user/documents*` requires `employee.view` permission. `DefaultRolePermissionService` `"Employee"` preset currently omits `employee.view` (unlike `main_seeder.py` `"EMPLOYEE"`). | Gate **"My Documents"** behind `can("ORGANISATION", "employee.view")`, and ensure org admins grant `employee.view` to standard Employee roles if self-service docs are enabled. |
| **`POST /organisation/create` Org Code** | `CreateOrganisation.organisation_code` is required (`str`), even though `OrganisationService` auto-generates `{PREFIX}-{6HEX}` when falsy. | Send explicit org code or `""` in the Create Organisation form. |
| **Leave Approval `employee_id` Field** | `PUT /leave-management/leave-approval/{employee_code}` & `leave-rejection/{employee_code}` take `LeaveApproval {leave_id, employee_id}` in body even though `GET /leave-management/leave-approval/pending` returns `LeaveResponseWithEmployeeCode` (which omits `employee_id`). | Include `leave_id` plus `employee_id` if resolved, or align with backend to make `employee_id` optional in `LeaveApproval`. |
| **Deprecated Aliases** | `/employee/attendance/employee/month-attendance` and `/attendance-manage/abesent-list` are marked `deprecated=True`. | Always call `/employee/attendance/month-attendance` and `/attendance-manage/absent-list`. |
| **Unmounted Modules** | Payroll (`PayRoll`, `PaySlip`, `EmployeeSalaryStructure`, `SalaryComponent`) & full `Subscription` endpoints (`subscription_manager_api.py`) are not mounted in `all_router`. | Feature-flag `/org/payroll`, `/me/payslips`, and standalone `/system/subscriptions` screens until HTTP routes are wired. |
