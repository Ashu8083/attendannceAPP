"""Comprehensive demo/test data seeder for Runamarga HRMS.

Seeds end-to-end test data across platform and tenant models:
- All System & Organisation permissions plus SystemRoles
- 3 System users with distinct roles (SYSTEM_ADMIN, SYSTEM_MANAGER, SYSTEM_ACCOUNTANT)
- 2 Organisations with staggered user counts averaging 40 users each (42 + 38 = 80)
- Per-organisation Admin, HR Manager, Manager, and Employee accounts
- Branches, Shifts, Departments, Teams, Calendars, Work Schedules, Holidays
- Employee details, KYC document paths, 512-D face embeddings, devices, and dev OTPs
- Multi-day Attendance records, AttendanceEvidence, AttendanceLog, and LeaveRequests
- OrganisationPayrollRule, Salary Structures, Salary Components, PayRoll, and PaySlips

Usage:
  ./.venv/bin/python -m app.seeder.test_data_seeder
  ./.venv/bin/python -m app.seeder.test_data_seeder --avg-users 40
  ./.venv/bin/python -m app.seeder.test_data_seeder --reset
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import math
from pathlib import Path
import sys
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.database import Base, SessionLocal, engine
from app.enums.attandance_status import AttendanceStatus, TypeAttendance
from app.enums.calender_enums import HolidayStatus, HolidayType
from app.enums.departement_status import DepartmentStatusEnum
from app.enums.employee_status import EmployeeStatus
from app.enums.leave_status import LeaveStatus
from app.enums.organissation_status_enums import OrganizationStatus
from app.enums.pay_roll_eums import PayRollPeriod, PayrollStatus
from app.enums.salary_component_enum import SalaryComponentEnum
from app.enums.scops import AccountType
from app.enums.subcription_type import (
    SubscriptionDuratioORG,
    SubscriptionStatusORG,
    SubscriptionTypeORG,
)
from app.enums.user_status_enums import UserStatus
from app.enums.work_mode import WorkMode
from app.models import (
    Attendance,
    AttendanceEvidence,
    AttendanceLog,
    Branch,
    DepartmentModel,
    Employee,
    EmployeeDetails,
    EmployeeDocuments,
    EmployeeFaceModel,
    EmployeeRoles,
    EmployeeSalaryStructure,
    Holidays,
    LeaveRequest,
    Organisation,
    OrganisationCalendar,
    OrganisationLevelRolePermissions,
    OrganisationPayrollLogs,
    OrganisationPayrollRule,
    OrganisationRoles,
    OrganisationWorkSchedule,
    PayRoll,
    PaySlip,
    Permission,
    SalaryComponent,
    Shift,
    Subscription,
    SystemRolePermissions,
    SystemRoles,
    Team,
    TempOtpStorage,
    Token,
    User,
    UserDeviceDetails,
    UserRole,
)
from app.seeder.main_seeder import ORGANISATION_PERMISSIONS, SYSTEM_PERMISSIONS

DEMO_ORG_CODES: tuple[str, str] = ("DEMO_ORG_1", "DEMO_ORG_2")
DEMO_EMAIL_DOMAIN = "runamarga.test"
SAMPLE_FACE_IMAGE = Path("load_tests/sample_face.jpg")
EMBEDDING_DIM = 512

FIRST_NAMES: tuple[str, ...] = (
    "Aarav", "Ananya", "Vikram", "Priya", "Rohan", "Neha", "Karthik", "Divya",
    "Siddharth", "Meera", "Arjun", "Kavya", "Aditya", "Pooja", "Rahul", "Sneha",
    "Nikhil", "Ishita", "Varun", "Shreya", "Pranav", "Ritika", "Harsh", "Tanya",
)

LAST_NAMES: tuple[str, ...] = (
    "Sharma", "Verma", "Iyer", "Nair", "Patel", "Kulkarni", "Reddy", "Gupta",
    "Mehta", "Joshi", "Rao", "Das", "Menon", "Kapoor", "Bhat", "Malhotra",
)


@dataclass(frozen=True)
class SystemUserSpec:
    full_name: str
    email: str
    role_name: str


@dataclass(frozen=True)
class BranchSpec:
    name: str
    address: str
    city: str
    state: str
    zip_code: str
    latitude: float
    longitude: float
    geofencing: int
    grace_period: int
    paid_leaves: int


@dataclass(frozen=True)
class DeptTeamSpec:
    department_name: str
    team_name: str
    team_description: str
    branch_index: int


@dataclass(frozen=True)
class OrgDemoSpec:
    code: str
    code_prefix: str
    name: str
    email: str
    phone: str
    address: str
    latitude: float
    longitude: float
    subscription_type: SubscriptionTypeORG
    branches: tuple[BranchSpec, ...]
    departments: tuple[DeptTeamSpec, ...]
    shift_names: tuple[str, str]
    admin_count: int
    hr_count: int
    manager_count: int


SYSTEM_ROLE_DEFINITIONS: tuple[dict, ...] = (
    {
        "role_name": "SYSTEM_ADMIN",
        "description": "Full access to system level administration",
        "perm_names": [p["name"] for p in SYSTEM_PERMISSIONS],
    },
    {
        "role_name": "SYSTEM_MANAGER",
        "description": "System level management of organisations and admins",
        "perm_names": [
            "organisation.create",
            "organisation.view",
            "organisation.update",
            "admin.manager",
            "system_role.view",
            "permission.view",
        ],
    },
    {
        "role_name": "SYSTEM_ACCOUNTANT",
        "description": "System level subscription and billing oversight",
        "perm_names": ["organisation.view", "subscription.manage"],
    },
)

SYSTEM_USER_SPECS: tuple[SystemUserSpec, ...] = (
    SystemUserSpec(
        full_name="Asha Platform Admin",
        email=f"sys.admin@{DEMO_EMAIL_DOMAIN}",
        role_name="SYSTEM_ADMIN",
    ),
    SystemUserSpec(
        full_name="Kiran Org Manager",
        email=f"sys.manager@{DEMO_EMAIL_DOMAIN}",
        role_name="SYSTEM_MANAGER",
    ),
    SystemUserSpec(
        full_name="Ritu Billing Accountant",
        email=f"sys.accountant@{DEMO_EMAIL_DOMAIN}",
        role_name="SYSTEM_ACCOUNTANT",
    ),
)

ORG_ROLE_DEFINITIONS: tuple[dict, ...] = (
    {
        "role_name": "ORGANISATION_ADMIN",
        "description": "Full organisation administration plus self-service attendance",
        "perm_names": [p["name"] for p in ORGANISATION_PERMISSIONS],
    },
    {
        "role_name": "HR_MANAGER",
        "description": "HR management for employees, attendance, leaves, branches, and shifts",
        "perm_names": [
            "employee.create",
            "employee.view",
            "employee.update",
            "employee.delete",
            "department.create",
            "department.view",
            "department.update",
            "department",
            "attendance.view",
            "attendance.update",
            "attendance.punch",
            "leave.request.view",
            "leave.self.request",
            "leave.view",
            "leave.approve",
            "leave.reject",
            "leave.update",
            "role.view",
            "shift.manage",
            "branch.manage",
        ],
    },
    {
        "role_name": "MANAGER",
        "description": "Department/team manager for attendance tracking and leave approvals",
        "perm_names": [
            "employee.view",
            "department.view",
            "attendance.view",
            "attendance.punch",
            "leave.request.view",
            "leave.self.request",
            "leave.view",
            "leave.approve",
            "leave.reject",
        ],
    },
    {
        "role_name": "EMPLOYEE",
        "description": "End-user employee access for attendance punch, leaves, and documents",
        "perm_names": [
            "attendance.punch",
            "leave.self.request",
            "leave.request.view",
            "employee.view",
        ],
    },
)

ORG_DEMO_SPECS: tuple[OrgDemoSpec, ...] = (
    OrgDemoSpec(
        code="DEMO_ORG_1",
        code_prefix="D1",
        name="Runamarga Tech Bengaluru",
        email=f"contact.org1@{DEMO_EMAIL_DOMAIN}",
        phone="+919800001001",
        address="100 MG Road, Bengaluru",
        latitude=12.9716,
        longitude=77.5946,
        subscription_type=SubscriptionTypeORG.PREMIMUM,
        branches=(
            BranchSpec(
                name="Bengaluru MG Road HQ",
                address="100 MG Road",
                city="Bengaluru",
                state="Karnataka",
                zip_code="560001",
                latitude=12.9716,
                longitude=77.5946,
                geofencing=150,
                grace_period=15,
                paid_leaves=12,
            ),
            BranchSpec(
                name="Bengaluru Whitefield Hub",
                address="42 ITPL Main Road",
                city="Bengaluru",
                state="Karnataka",
                zip_code="560066",
                latitude=12.9698,
                longitude=77.7500,
                geofencing=200,
                grace_period=15,
                paid_leaves=12,
            ),
        ),
        departments=(
            DeptTeamSpec("Engineering", "Core Platform", "Backend & AI services", 0),
            DeptTeamSpec("Human Resources", "People Operations", "HRBP & recruitment", 0),
            DeptTeamSpec("Sales", "Enterprise Sales", "B2B accounts & demos", 1),
            DeptTeamSpec("Operations", "Field Operations", "Delivery & onboarding", 1),
        ),
        shift_names=("BLR Morning", "BLR Evening"),
        admin_count=2,
        hr_count=3,
        manager_count=5,
    ),
    OrgDemoSpec(
        code="DEMO_ORG_2",
        code_prefix="D2",
        name="Runamarga Labs Mumbai",
        email=f"contact.org2@{DEMO_EMAIL_DOMAIN}",
        phone="+919800002002",
        address="G Block BKC, Mumbai",
        latitude=19.0653,
        longitude=72.8682,
        subscription_type=SubscriptionTypeORG.BASIC,
        branches=(
            BranchSpec(
                name="Mumbai BKC HQ",
                address="Plot C-68 G Block BKC",
                city="Mumbai",
                state="Maharashtra",
                zip_code="400051",
                latitude=19.0653,
                longitude=72.8682,
                geofencing=150,
                grace_period=10,
                paid_leaves=12,
            ),
            BranchSpec(
                name="Mumbai Andheri Annex",
                address="210 Andheri East",
                city="Mumbai",
                state="Maharashtra",
                zip_code="400069",
                latitude=19.1136,
                longitude=72.8697,
                geofencing=175,
                grace_period=15,
                paid_leaves=10,
            ),
        ),
        departments=(
            DeptTeamSpec("Product", "Product Design", "Web & mobile UX", 0),
            DeptTeamSpec("People Culture", "Talent Ops", "Employee engagement", 0),
            DeptTeamSpec("Customer Success", "Client Support", "Enterprise support desk", 1),
            DeptTeamSpec("Finance", "Payroll & Billing", "Compliance & finance", 1),
        ),
        shift_names=("BOM Morning", "BOM Flex"),
        admin_count=2,
        hr_count=2,
        manager_count=4,
    ),
)


def distribute_demo_user_counts(org_count: int = 2, avg_users: int = 40) -> list[int]:
    """Return staggered per-organisation employee counts averaging `avg_users`."""
    if org_count <= 0:
        raise ValueError("org_count must be positive")
    if avg_users <= 0:
        raise ValueError("avg_users must be positive")
    if org_count == 1:
        return [avg_users]
    if org_count == 2 and avg_users >= 10:
        return [avg_users + 2, avg_users - 2]
    return [avg_users for _ in range(org_count)]


def resolve_demo_embedding(db: Session, image_path: Path = SAMPLE_FACE_IMAGE) -> list[float]:
    """Extract a 512-D embedding if available, or fall back to DB / unit vector."""
    if image_path.exists():
        try:
            from app.face_model.face_embedding import extract_face_embedding

            return extract_face_embedding(str(image_path))
        except Exception:
            pass

    existing = db.execute(select(EmployeeFaceModel.embedding).limit(1)).scalar_one_or_none()
    if existing and len(existing) == EMBEDDING_DIM:
        return list(existing)

    val = round(1.0 / math.sqrt(EMBEDDING_DIM), 6)
    return [val] * EMBEDDING_DIM


def _ensure_permissions(db: Session) -> dict[str, Permission]:
    perm_map: dict[str, Permission] = {}
    for pdef in SYSTEM_PERMISSIONS + ORGANISATION_PERMISSIONS:
        perm = db.execute(
            select(Permission).where(Permission.name == pdef["name"])
        ).scalar_one_or_none()
        if perm is None:
            perm = Permission(
                id=uuid.uuid4(),
                name=pdef["name"],
                description=pdef["description"],
                scope=pdef["scope"],
                assignable=True,
            )
            db.add(perm)
            db.flush()
        perm_map[perm.name] = perm
    return perm_map


def _ensure_system_roles(
    db: Session,
    perm_map: dict[str, Permission],
) -> dict[str, SystemRoles]:
    role_map: dict[str, SystemRoles] = {}
    for rdef in SYSTEM_ROLE_DEFINITIONS:
        role = db.execute(
            select(SystemRoles).where(SystemRoles.role_name == rdef["role_name"])
        ).scalar_one_or_none()
        if role is None:
            role = SystemRoles(
                id=uuid.uuid4(),
                role_name=rdef["role_name"],
                description=rdef["description"],
            )
            db.add(role)
            db.flush()
        role_map[role.role_name] = role

        for perm_name in rdef["perm_names"]:
            perm = perm_map.get(perm_name)
            if perm is None:
                continue
            exists = db.execute(
                select(SystemRolePermissions).where(
                    SystemRolePermissions.system_roles_id == role.id,
                    SystemRolePermissions.permission_id == perm.id,
                )
            ).scalar_one_or_none()
            if exists is None:
                db.add(
                    SystemRolePermissions(
                        system_roles_id=role.id,
                        permission_id=perm.id,
                    )
                )
    db.flush()
    return role_map


def _ensure_dev_session_artifacts(
    db: Session,
    user: User,
    device_suffix: str,
    seed_otp: bool,
) -> UserDeviceDetails:
    device = db.execute(
        select(UserDeviceDetails).where(UserDeviceDetails.user_id == user.id)
    ).scalars().first()
    if device is None:
        device = UserDeviceDetails(
            id=uuid.uuid4(),
            user_id=user.id,
            device_type="web",
            device_unique_id=uuid.uuid5(uuid.NAMESPACE_DNS, f"demo-device-{device_suffix}"),
            firebase_fcm_token=f"demo-fcm-{device_suffix}",
            last_login=datetime.utcnow(),
            is_login=True,
        )
        db.add(device)
        db.flush()

    if seed_otp:
        otp_row = db.execute(
            select(TempOtpStorage).where(TempOtpStorage.user_id == user.id)
        ).scalars().first()
        expires_at = datetime.now() + timedelta(days=30)
        if otp_row is None:
            db.add(
                TempOtpStorage(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    otp="123456",
                    date=expires_at,
                    expire_time=time(23, 59),
                    is_expired=False,
                )
            )
        else:
            otp_row.otp = "123456"
            otp_row.date = expires_at
            otp_row.is_expired = False

    return device


def _seed_system_users(
    db: Session,
    sys_role_map: dict[str, SystemRoles],
    seed_otp: bool,
) -> list[dict]:
    created_summary: list[dict] = []
    for idx, spec in enumerate(SYSTEM_USER_SPECS, start=1):
        user = db.execute(select(User).where(User.email == spec.email)).scalar_one_or_none()
        if user is None:
            user = User(
                id=uuid.uuid4(),
                organisation_id=None,
                full_name=spec.full_name,
                email=spec.email,
                account_type=AccountType.SYSTEM,
                status=UserStatus.ACTIVE,
            )
            db.add(user)
            db.flush()
        else:
            user.account_type = AccountType.SYSTEM
            user.status = UserStatus.ACTIVE

        role = sys_role_map[spec.role_name]
        user_role = db.execute(
            select(UserRole).where(UserRole.user_id == user.id)
        ).scalar_one_or_none()
        if user_role is None:
            db.add(
                UserRole(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    system_roles_id=role.id,
                )
            )
        else:
            user_role.system_roles_id = role.id

        device = _ensure_dev_session_artifacts(db, user, f"sys-{idx}", seed_otp=seed_otp)
        existing_tok = db.execute(
            select(Token).where(Token.user_id == user.id)
        ).scalars().first()
        if existing_tok is None:
            db.add(
                Token(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    device_id=device.id,
                    refresh_token=f"demo-sys-refresh-{idx}",
                    is_revoked=False,
                    expires_at=datetime.utcnow() + timedelta(days=7),
                )
            )

        created_summary.append(
            {
                "full_name": user.full_name,
                "email": user.email,
                "role": spec.role_name,
            }
        )
    db.flush()
    return created_summary


def _ensure_organisation_core(
    db: Session,
    spec: OrgDemoSpec,
    target_user_count: int,
    perm_map: dict[str, Permission],
) -> dict:
    org = db.execute(
        select(Organisation).where(Organisation.organisation_code == spec.code)
    ).scalar_one_or_none()
    if org is None:
        org = Organisation(
            id=uuid.uuid4(),
            name=spec.name,
            organisation_code=spec.code,
            organisation_email=spec.email,
            status=OrganizationStatus.ACTIVE,
            address=spec.address,
            phone_number=spec.phone,
            latitude=spec.latitude,
            longitude=spec.longitude,
            allowed_radius=150,
            number_of_employee=target_user_count,
        )
        db.add(org)
        db.flush()
    else:
        org.status = OrganizationStatus.ACTIVE
        org.number_of_employee = target_user_count

    sub = db.execute(
        select(Subscription).where(Subscription.organisation_id == org.id)
    ).scalar_one_or_none()
    if sub is None:
        db.add(
            Subscription(
                id=uuid.uuid4(),
                organisation_id=org.id,
                subscription_type=spec.subscription_type,
                starting_date=datetime.utcnow(),
                ending_date=datetime.utcnow() + timedelta(days=365),
                subscription_duration=SubscriptionDuratioORG.YEARLY,
                subscription_status=SubscriptionStatusORG.ACTIVE,
            )
        )

    branches: list[Branch] = []
    shifts: list[Shift] = []
    for b_idx, bspec in enumerate(spec.branches):
        branch = db.execute(
            select(Branch).where(
                Branch.organisation_id == org.id,
                Branch.branch_name == bspec.name,
            )
        ).scalar_one_or_none()
        if branch is None:
            branch = Branch(
                id=uuid.uuid4(),
                branch_name=bspec.name,
                organisation_id=org.id,
                address=bspec.address,
                city=bspec.city,
                state=bspec.state,
                zip_code=bspec.zip_code,
                latitude=bspec.latitude,
                longitude=bspec.longitude,
                geofencing=bspec.geofencing,
                grace_period=bspec.grace_period,
                total_number_of_paid_leaves=bspec.paid_leaves,
                is_verified=True,
                status=OrganizationStatus.ACTIVE,
            )
            db.add(branch)
            db.flush()
        branches.append(branch)

        shift_name = spec.shift_names[b_idx]
        start_t, end_t = (time(9, 0), time(18, 0)) if b_idx == 0 else (time(10, 0), time(19, 0))
        shift = db.execute(
            select(Shift).where(
                Shift.organisation_id == org.id,
                Shift.branch_id == branch.id,
                Shift.name == shift_name,
            )
        ).scalar_one_or_none()
        if shift is None:
            shift = Shift(
                name=shift_name[:22],
                organisation_id=org.id,
                branch_id=branch.id,
                start_time=start_t,
                end_time=end_t,
                grace_minutes=bspec.grace_period,
                break_time_minutes=60,
                break_type="LUNCH",
            )
            db.add(shift)
            db.flush()
        shifts.append(shift)

    cal = db.execute(
        select(OrganisationCalendar).where(
            OrganisationCalendar.organisation_id == org.id,
            OrganisationCalendar.name == "FY 2026-2027 Calendar",
        )
    ).scalar_one_or_none()
    if cal is None:
        cal = OrganisationCalendar(
            id=uuid.uuid4(),
            organisation_id=org.id,
            organisation_branch_id=branches[0].id,
            name="FY 2026-2027 Calendar",
            finance_year_start=date(2026, 4, 1),
            finance_year_end=date(2027, 3, 31),
            status="ACTIVE",
        )
        db.add(cal)
        db.flush()

    days = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    for day_name in days:
        ws = db.execute(
            select(OrganisationWorkSchedule).where(
                OrganisationWorkSchedule.calendar_id == cal.id,
                OrganisationWorkSchedule.day_of_week == day_name,
            )
        ).scalar_one_or_none()
        if ws is None:
            db.add(
                OrganisationWorkSchedule(
                    id=uuid.uuid4(),
                    calendar_id=cal.id,
                    day_of_week=day_name,
                    is_working_day=day_name not in ("Saturday", "Sunday"),
                )
            )

    today = date.today()
    holidays_def = (
        ("Republic Day", date(2026, 1, 26), HolidayType.NATIONAL),
        ("Founders Day", date(2026, 8, 15), HolidayType.NATIONAL),
        ("Org Annual Day", today + timedelta(days=12), HolidayType.ORGANIZATION),
        ("Christmas Day", date(2026, 12, 25), HolidayType.NATIONAL),
    )
    for h_name, h_date, h_type in holidays_def:
        hol = db.execute(
            select(Holidays).where(
                Holidays.organisation_calender_id == cal.id,
                Holidays.name == h_name,
            )
        ).scalar_one_or_none()
        if hol is None:
            db.add(
                Holidays(
                    id=uuid.uuid4(),
                    organisation_calender_id=cal.id,
                    holidays_date=h_date,
                    name=h_name,
                    description=f"{h_name} ({spec.name})",
                    type_of_holiday=h_type,
                    status=HolidayStatus.ACTIVE,
                )
            )

    payroll_rule = db.execute(
        select(OrganisationPayrollRule).where(
            OrganisationPayrollRule.organisation_id == org.id
        )
    ).scalar_one_or_none()
    if payroll_rule is None:
        db.add(
            OrganisationPayrollRule(
                id=uuid.uuid4(),
                organisation_id=org.id,
                organisation_branch_id=branches[0].id,
                payroll_day=1,
                payroll_period=PayRollPeriod.MONTHLY,
                processing_time=time(1, 0),
                timezone="Asia/Kolkata",
                auto_generate=True,
                need_hr_approval=True,
            )
        )

    org_roles: dict[str, OrganisationRoles] = {}
    for rdef in ORG_ROLE_DEFINITIONS:
        org_role = db.execute(
            select(OrganisationRoles).where(
                OrganisationRoles.organisation_id == org.id,
                OrganisationRoles.role_name == rdef["role_name"],
            )
        ).scalar_one_or_none()
        if org_role is None:
            org_role = OrganisationRoles(
                id=uuid.uuid4(),
                role_name=rdef["role_name"],
                description=rdef["description"],
                organisation_id=org.id,
                branch_id=branches[0].id,
            )
            db.add(org_role)
            db.flush()
        org_roles[org_role.role_name] = org_role

        for perm_name in rdef["perm_names"]:
            perm = perm_map.get(perm_name)
            if perm is None:
                continue
            mapping = db.execute(
                select(OrganisationLevelRolePermissions).where(
                    OrganisationLevelRolePermissions.organisation_role_id == org_role.id,
                    OrganisationLevelRolePermissions.permission_id == perm.id,
                )
            ).scalar_one_or_none()
            if mapping is None:
                db.add(
                    OrganisationLevelRolePermissions(
                        organisation_role_id=org_role.id,
                        permission_id=perm.id,
                    )
                )

    departments: list[DepartmentModel] = []
    for dspec in spec.departments:
        dept = db.execute(
            select(DepartmentModel).where(
                DepartmentModel.organisation_id == org.id,
                DepartmentModel.name == dspec.department_name[:25],
            )
        ).scalar_one_or_none()
        if dept is None:
            dept = DepartmentModel(
                name=dspec.department_name[:25],
                organisation_id=org.id,
                branch_id=branches[dspec.branch_index].id,
                department_status=DepartmentStatusEnum.ACTIVATE,
            )
            db.add(dept)
            db.flush()
        departments.append(dept)

    db.flush()
    return {
        "org": org,
        "branches": branches,
        "shifts": shifts,
        "departments": departments,
        "org_roles": org_roles,
    }


def _build_role_sequence(spec: OrgDemoSpec, total_users: int) -> list[tuple[str, str]]:
    """Build ordered (role_name, designation) pairs summing to `total_users`."""
    emp_count = max(0, total_users - spec.admin_count - spec.hr_count - spec.manager_count)
    roles: list[tuple[str, str]] = []
    roles.extend([("ORGANISATION_ADMIN", "Organisation Admin")] * spec.admin_count)
    roles.extend([("HR_MANAGER", "HR Manager")] * spec.hr_count)
    roles.extend([("MANAGER", "Team Manager")] * spec.manager_count)
    designations = ("Software Engineer", "QA Analyst", "Product Associate", "Operations Executive")
    for idx in range(emp_count):
        roles.append(("EMPLOYEE", designations[idx % len(designations)]))
    return roles[:total_users]


def _seed_org_users_and_teams(
    db: Session,
    spec: OrgDemoSpec,
    core: dict,
    total_users: int,
    embedding: list[float],
    seed_otp: bool,
) -> dict:
    org: Organisation = core["org"]
    branches: list[Branch] = core["branches"]
    shifts: list[Shift] = core["shifts"]
    departments: list[DepartmentModel] = core["departments"]
    org_roles: dict[str, OrganisationRoles] = core["org_roles"]

    role_pairs = _build_role_sequence(spec, total_users)
    employees_meta: list[dict] = []
    admin_records: list[dict] = []
    hr_records: list[dict] = []
    manager_records: list[dict] = []

    for idx, (role_name, designation) in enumerate(role_pairs, start=1):
        emp_code = f"{spec.code_prefix}E{idx:03d}"
        role_tag = {
            "ORGANISATION_ADMIN": "admin",
            "HR_MANAGER": "hr",
            "MANAGER": "manager",
            "EMPLOYEE": "emp",
        }[role_name]
        email = f"{spec.code_prefix.lower()}.{role_tag}{idx:03d}@{DEMO_EMAIL_DOMAIN}"
        first = FIRST_NAMES[(idx + len(spec.code_prefix)) % len(FIRST_NAMES)]
        last = LAST_NAMES[(idx * 3) % len(LAST_NAMES)]
        full_name = f"{first} {last}"[:50]

        is_suspended = idx == total_users
        user_status = UserStatus.SUSPENDED if is_suspended else UserStatus.ACTIVE
        emp_status = EmployeeStatus.SUSPENDED if is_suspended else EmployeeStatus.ACTIVE

        dept_idx = 1 if role_name == "HR_MANAGER" else (idx - 1) % len(departments)
        dept = departments[dept_idx]
        branch_idx = spec.departments[dept_idx].branch_index
        branch = branches[branch_idx]
        bspec = spec.branches[branch_idx]
        shift = shifts[branch_idx]
        work_mode = WorkMode.WFH if (role_name == "EMPLOYEE" and idx % 4 == 0) else WorkMode.WFO

        user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if user is None:
            user = User(
                id=uuid.uuid4(),
                organisation_id=org.id,
                full_name=full_name,
                email=email,
                account_type=AccountType.ORGANISATION,
                status=user_status,
            )
            db.add(user)
            db.flush()
        else:
            user.organisation_id = org.id
            user.status = user_status

        employee = db.execute(
            select(Employee).where(
                Employee.organisation_id == org.id,
                Employee.employee_code == emp_code,
            )
        ).scalar_one_or_none()
        if employee is None:
            employee = Employee(
                id=uuid.uuid4(),
                user_id=user.id,
                organisation_id=org.id,
                employee_code=emp_code,
                department_id=dept.id,
                organisation_branch_id=branch.id,
                designation=designation,
                employee_status=emp_status,
                shift_id=shift.id,
                join_date=date(2026, 1, 1) + timedelta(days=(idx % 90)),
                work_mode=work_mode,
            )
            db.add(employee)
            db.flush()

        role_obj = org_roles[role_name]
        emp_role = db.execute(
            select(EmployeeRoles).where(
                EmployeeRoles.employee_id == employee.id,
                EmployeeRoles.organisation_roles_id == role_obj.id,
            )
        ).scalar_one_or_none()
        if emp_role is None:
            db.add(
                EmployeeRoles(
                    id=uuid.uuid4(),
                    employee_id=employee.id,
                    organisation_roles_id=role_obj.id,
                )
            )

        details = db.execute(
            select(EmployeeDetails).where(EmployeeDetails.employee_id == employee.id)
        ).scalar_one_or_none()
        if details is None:
            gender = ("male", "female", "other")[idx % 3]
            marital = ("SINGLE", "MARRIED", "UNMARRIED")[idx % 3]
            db.add(
                EmployeeDetails(
                    id=uuid.uuid4(),
                    employee_id=employee.id,
                    employee_profile_image=f"organisations/{org.id}/employees/{emp_code}/profile.jpg",
                    full_name=full_name,
                    dob=date(1988 + (idx % 12), ((idx - 1) % 12) + 1, ((idx - 1) % 27) + 1),
                    gender=gender,
                    marital_status=marital,
                    address=bspec.address[:30],
                    street=f"Sector {idx % 20 + 1}"[:30],
                    city=bspec.city[:30],
                    state=bspec.state[:30],
                )
            )

        if idx % 2 == 1 or role_name != "EMPLOYEE":
            docs = db.execute(
                select(EmployeeDocuments).where(EmployeeDocuments.employee_id == employee.id)
            ).scalar_one_or_none()
            if docs is None:
                has_resume = idx % 3 != 0
                db.add(
                    EmployeeDocuments(
                        id=uuid.uuid4(),
                        employee_id=employee.id,
                        photo_url=f"organisations/{org.id}/employees/{emp_code}/documents/photo.jpg",
                        aadhaar_document_url=f"organisations/{org.id}/employees/{emp_code}/documents/aadhaar.pdf",
                        pan_document_url=f"organisations/{org.id}/employees/{emp_code}/documents/pan.pdf",
                        resume_url=(
                            f"organisations/{org.id}/employees/{emp_code}/documents/resume.pdf"
                            if has_resume
                            else None
                        ),
                    )
                )

        face = db.execute(
            select(EmployeeFaceModel).where(EmployeeFaceModel.employee_id == employee.id)
        ).scalar_one_or_none()
        if face is None:
            db.add(
                EmployeeFaceModel(
                    id=uuid.uuid4(),
                    employee_id=employee.id,
                    embedding=embedding,
                )
            )
        else:
            face.embedding = embedding

        device = _ensure_dev_session_artifacts(
            db, user, f"{spec.code_prefix.lower()}-{emp_code.lower()}", seed_otp=seed_otp
        )

        salary_struct = db.execute(
            select(EmployeeSalaryStructure).where(
                EmployeeSalaryStructure.employee_id == employee.id,
                EmployeeSalaryStructure.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if salary_struct is None:
            base_map = {
                "ORGANISATION_ADMIN": Decimal("85000.00"),
                "HR_MANAGER": Decimal("55000.00"),
                "MANAGER": Decimal("65000.00"),
                "EMPLOYEE": Decimal("35000.00") + Decimal((idx % 5) * 3000),
            }
            basic = base_map[role_name]
            salary_struct = EmployeeSalaryStructure(
                id=uuid.uuid4(),
                employee_id=employee.id,
                basic_salary=basic,
                hra=(basic * Decimal("0.30")).quantize(Decimal("0.01")),
                conveyance=Decimal("2500.00"),
                effective_from=date(2026, 1, 1),
                is_active=True,
            )
            db.add(salary_struct)
            db.flush()

            db.add(
                SalaryComponent(
                    id=uuid.uuid4(),
                    employee_id=employee.id,
                    employee_structure_id=salary_struct.id,
                    component_name="Performance Bonus",
                    component_type=SalaryComponentEnum.EARRING,
                    amount=3000.0,
                    is_taxable=True,
                    is_active=True,
                )
            )
            db.add(
                SalaryComponent(
                    id=uuid.uuid4(),
                    employee_id=employee.id,
                    employee_structure_id=salary_struct.id,
                    component_name="Provident Fund",
                    component_type=SalaryComponentEnum.DEDUCTION,
                    amount=1800.0,
                    is_taxable=False,
                    is_active=True,
                )
            )

        rec = {
            "user": user,
            "employee": employee,
            "device": device,
            "role_name": role_name,
            "dept_idx": dept_idx,
            "branch": branch,
            "salary_struct": salary_struct,
            "email": email,
        }
        employees_meta.append(rec)
        if role_name == "ORGANISATION_ADMIN":
            admin_records.append(rec)
        elif role_name == "HR_MANAGER":
            hr_records.append(rec)
        elif role_name == "MANAGER":
            manager_records.append(rec)

    teams: list[Team] = []
    lead_pool = manager_records or hr_records or admin_records
    for d_idx, (dept, dspec) in enumerate(zip(departments, spec.departments)):
        head_emp = lead_pool[d_idx % len(lead_pool)]["employee"]
        if dept.department_head is None:
            dept.department_head = head_emp.id
            db.add(dept)

        team = db.execute(
            select(Team).where(
                Team.department_id == dept.id,
                Team.name == dspec.team_name,
            )
        ).scalar_one_or_none()
        if team is None:
            team = Team(
                id=uuid.uuid4(),
                department_id=dept.id,
                branch_id=branches[dspec.branch_index].id,
                name=dspec.team_name,
                team_head=head_emp.id,
                description=dspec.team_description,
                is_activated=True,
            )
            db.add(team)
            db.flush()
        teams.append(team)

    top_admin_id = admin_records[0]["employee"].id if admin_records else None
    for rec in employees_meta:
        emp = rec["employee"]
        dept_idx = rec["dept_idx"]
        emp.team_id = teams[dept_idx].id
        if rec["role_name"] == "ORGANISATION_ADMIN":
            emp.supervisor = None
        elif rec["role_name"] in ("HR_MANAGER", "MANAGER"):
            emp.supervisor = top_admin_id if emp.id != top_admin_id else None
        else:
            emp.supervisor = teams[dept_idx].team_head
        db.add(emp)

    db.flush()
    return {
        "employees": employees_meta,
        "admins": admin_records,
        "hrs": hr_records,
        "managers": manager_records,
    }


def _seed_org_attendance_leaves_payroll(
    db: Session,
    spec: OrgDemoSpec,
    core: dict,
    staff: dict,
) -> dict[str, int]:
    org: Organisation = core["org"]
    branches: list[Branch] = core["branches"]
    employees_meta: list[dict] = staff["employees"]
    approver_pool = staff["hrs"] + staff["managers"] + staff["admins"]
    approver_user_id = approver_pool[0]["user"].id

    today = date.today()
    past_workdays: list[date] = []
    cursor = today - timedelta(days=1)
    while len(past_workdays) < 5:
        if cursor.weekday() < 5:
            past_workdays.append(cursor)
        cursor -= timedelta(days=1)

    attendance_created = 0
    for rec_idx, rec in enumerate(employees_meta):
        emp: Employee = rec["employee"]
        if emp.employee_status != EmployeeStatus.ACTIVE:
            continue
        device: UserDeviceDetails = rec["device"]

        # Historical 5 working days
        for d_idx, att_date in enumerate(past_workdays):
            existing = db.execute(
                select(Attendance).where(
                    Attendance.employee_id == emp.id,
                    Attendance.attendance_date == att_date,
                )
            ).scalar_one_or_none()
            if existing is not None:
                continue

            selector = (rec_idx + d_idx) % 15
            if selector == 0:
                att = Attendance(
                    id=uuid.uuid4(),
                    organisation_id=org.id,
                    branches=emp.organisation_branch_id,
                    employee_id=emp.id,
                    attendance_date=att_date,
                    is_punchin=False,
                    punchin_time=None,
                    is_punchout=False,
                    punchout_time=None,
                    status=AttendanceStatus.ABSENT,
                    work_mode=emp.work_mode,
                )
                db.add(att)
                attendance_created += 1
                continue
            if selector == 1:
                att = Attendance(
                    id=uuid.uuid4(),
                    organisation_id=org.id,
                    branches=emp.organisation_branch_id,
                    employee_id=emp.id,
                    attendance_date=att_date,
                    is_punchin=False,
                    punchin_time=None,
                    is_punchout=False,
                    punchout_time=None,
                    status=AttendanceStatus.LEAVE,
                    work_mode=emp.work_mode,
                )
                db.add(att)
                attendance_created += 1
                continue

            att = Attendance(
                id=uuid.uuid4(),
                organisation_id=org.id,
                branches=emp.organisation_branch_id,
                employee_id=emp.id,
                attendance_date=att_date,
                is_punchin=True,
                punchin_time=time(9, (rec_idx * 3 + d_idx) % 45),
                is_punchout=True,
                punchout_time=time(18, (rec_idx * 5 + d_idx) % 45),
                status=AttendanceStatus.PRESENT,
                work_mode=emp.work_mode,
            )
            db.add(att)
            db.flush()
            attendance_created += 1

            date_prefix = att_date.strftime("%Y/%m/%d")
            db.add(
                AttendanceEvidence(
                    id=uuid.uuid4(),
                    attendance_record_id=att.id,
                    face_match_score=0.94,
                    type=TypeAttendance.CHECKIN,
                    face_profile_url=(
                        f"organisations/{org.id}/attendance/{date_prefix}/{emp.employee_code}_{att.id}_CHECKIN.jpg"
                    ),
                )
            )
            db.add(
                AttendanceEvidence(
                    id=uuid.uuid4(),
                    attendance_record_id=att.id,
                    face_match_score=0.95,
                    type=TypeAttendance.CHECKOUT,
                    face_profile_url=(
                        f"organisations/{org.id}/attendance/{date_prefix}/{emp.employee_code}_{att.id}_CHECKOUT.jpg"
                    ),
                )
            )
            db.add(
                AttendanceLog(
                    id=uuid.uuid4(),
                    oranisation_id=org.id,
                    attendance_records_id=att.id,
                    device_id=device.id,
                    log=f"Completed check-in/out on {att_date.isoformat()}",
                    is_success=True,
                )
            )

        # Today: split into completed (1/3), punched-in only (1/3), and not-punched-yet (1/3)
        today_existing = db.execute(
            select(Attendance).where(
                Attendance.employee_id == emp.id,
                Attendance.attendance_date == today,
            )
        ).scalar_one_or_none()
        if today_existing is None and rec_idx % 3 != 0:
            completed = rec_idx % 3 == 2
            att_today = Attendance(
                id=uuid.uuid4(),
                organisation_id=org.id,
                branches=emp.organisation_branch_id,
                employee_id=emp.id,
                attendance_date=today,
                is_punchin=True,
                punchin_time=time(9, rec_idx % 35),
                is_punchout=completed,
                punchout_time=time(17, 45) if completed else None,
                status=AttendanceStatus.PRESENT,
                work_mode=emp.work_mode,
            )
            db.add(att_today)
            db.flush()
            attendance_created += 1

            date_prefix = today.strftime("%Y/%m/%d")
            db.add(
                AttendanceEvidence(
                    id=uuid.uuid4(),
                    attendance_record_id=att_today.id,
                    face_match_score=0.95,
                    type=TypeAttendance.CHECKIN,
                    face_profile_url=(
                        f"organisations/{org.id}/attendance/{date_prefix}/{emp.employee_code}_{att_today.id}_CHECKIN.jpg"
                    ),
                )
            )
            if completed:
                db.add(
                    AttendanceEvidence(
                        id=uuid.uuid4(),
                        attendance_record_id=att_today.id,
                        face_match_score=0.96,
                        type=TypeAttendance.CHECKOUT,
                        face_profile_url=(
                            f"organisations/{org.id}/attendance/{date_prefix}/{emp.employee_code}_{att_today.id}_CHECKOUT.jpg"
                        ),
                    )
                )

    # Seed 12 LeaveRequests across PENDING, APPROVED, REJECTED
    leaves_created = 0
    leave_candidates = [
        rec for rec in employees_meta if rec["employee"].employee_status == EmployeeStatus.ACTIVE
    ][1:13]
    leave_statuses = (LeaveStatus.PENDING, LeaveStatus.APPROVED, LeaveStatus.REJECTED)
    for l_idx, rec in enumerate(leave_candidates):
        emp = rec["employee"]
        status = leave_statuses[l_idx % 3]
        reason = f"{spec.code} {status.value.title()} leave sample #{l_idx + 1}"
        exists_leave = db.execute(
            select(LeaveRequest).where(
                LeaveRequest.employee_id == emp.id,
                LeaveRequest.reason == reason,
            )
        ).scalar_one_or_none()
        if exists_leave is None:
            start_d = today + timedelta(days=l_idx + 1)
            db.add(
                LeaveRequest(
                    id=uuid.uuid4(),
                    employee_id=emp.id,
                    organization_id=org.id,
                    branch_id=emp.organisation_branch_id,
                    start_date=start_d,
                    end_date=start_d + timedelta(days=1),
                    status=status,
                    reason=reason,
                    approved_by=approver_user_id if status != LeaveStatus.PENDING else None,
                    approved_at=datetime.utcnow() if status != LeaveStatus.PENDING else None,
                    is_paid=l_idx % 2 == 0,
                )
            )
            leaves_created += 1

    # Seed previous month PayRoll & PaySlips per branch
    prev_month_anchor = today.replace(day=1) - timedelta(days=1)
    p_month, p_year = prev_month_anchor.month, prev_month_anchor.year
    payslips_created = 0
    for branch in branches:
        branch_emps = [
            rec
            for rec in employees_meta
            if rec["branch"].id == branch.id and rec["employee"].employee_status == EmployeeStatus.ACTIVE
        ]
        payroll = db.execute(
            select(PayRoll).where(
                PayRoll.organisation_branch_id == branch.id,
                PayRoll.payroll_month == p_month,
                PayRoll.payroll_year == p_year,
            )
        ).scalar_one_or_none()
        if payroll is None:
            payroll = PayRoll(
                id=uuid.uuid4(),
                organisation_branch_id=branch.id,
                payroll_month=p_month,
                payroll_year=p_year,
                status=PayrollStatus.COMPLETED,
                total_employees=len(branch_emps),
                total_gross_salary=0.0,
                total_net_salary=0.0,
                approval_date=today.replace(day=1),
                approved_by=staff["admins"][0]["employee"].id if staff["admins"] else None,
            )
            db.add(payroll)
            db.flush()

        gross_sum = 0.0
        net_sum = 0.0
        for rec in branch_emps:
            emp = rec["employee"]
            struct: EmployeeSalaryStructure = rec["salary_struct"]
            gross = float(struct.basic_salary + struct.hra + struct.conveyance) + 3000.0
            lop_days = 1 if emp.employee_code.endswith("3") else 0
            lop_amt = round((gross / 30.0) * lop_days, 2)
            deductions = Decimal(str(round(1800.0 + lop_amt, 2)))
            net = max(0.0, round(gross - float(deductions), 2))
            gross_sum += gross
            net_sum += net

            slip = db.execute(
                select(PaySlip).where(
                    PaySlip.payroll_id == payroll.id,
                    PaySlip.employee_id == emp.id,
                )
            ).scalar_one_or_none()
            if slip is None:
                db.add(
                    PaySlip(
                        id=uuid.uuid4(),
                        payroll_id=payroll.id,
                        employee_id=emp.id,
                        total_working_days=22,
                        paid_days=22 - lop_days,
                        lop_days=lop_days,
                        gross_salary=gross,
                        total_earnings=gross,
                        total_deductions=deductions,
                        net_salary=net,
                    )
                )
                payslips_created += 1

        payroll.total_employees = len(branch_emps)
        payroll.total_gross_salary = round(gross_sum, 2)
        payroll.total_net_salary = round(net_sum, 2)

        log_uid = f"demo-payroll-{branch.id}-{p_year}-{p_month}"
        exists_log = db.execute(
            select(OrganisationPayrollLogs).where(
                OrganisationPayrollLogs.unique_id == log_uid
            )
        ).scalar_one_or_none()
        if exists_log is None:
            db.add(
                OrganisationPayrollLogs(
                    id=uuid.uuid4(),
                    organisation_branch_id=branch.id,
                    unique_id=log_uid,
                    duration=Decimal("1.25"),
                    month=p_month,
                    year=p_year,
                    retry_count=0,
                    is_success=True,
                )
            )

    db.flush()
    return {
        "attendance_created": attendance_created,
        "leaves_created": leaves_created,
        "payslips_created": payslips_created,
    }


def reset_demo_test_data(db: Session) -> None:
    """Delete only `DEMO_ORG_*` organisations and demo `@runamarga.test` system users."""
    org_ids = list(
        db.execute(
            select(Organisation.id).where(Organisation.organisation_code.in_(DEMO_ORG_CODES))
        )
        .scalars()
        .all()
    )
    sys_emails = [u.email for u in SYSTEM_USER_SPECS]
    user_ids = list(
        db.execute(select(User.id).where(User.email.in_(sys_emails))).scalars().all()
    )

    if org_ids:
        org_user_ids = list(
            db.execute(select(User.id).where(User.organisation_id.in_(org_ids))).scalars().all()
        )
        user_ids = list(set(user_ids + org_user_ids))

        branch_ids = list(
            db.execute(select(Branch.id).where(Branch.organisation_id.in_(org_ids))).scalars().all()
        )
        emp_ids = list(
            db.execute(select(Employee.id).where(Employee.organisation_id.in_(org_ids))).scalars().all()
        )
        att_ids = list(
            db.execute(select(Attendance.id).where(Attendance.organisation_id.in_(org_ids))).scalars().all()
        )
        dept_ids = list(
            db.execute(select(DepartmentModel.id).where(DepartmentModel.organisation_id.in_(org_ids))).scalars().all()
        )
        org_role_ids = list(
            db.execute(select(OrganisationRoles.id).where(OrganisationRoles.organisation_id.in_(org_ids))).scalars().all()
        )
        cal_ids = list(
            db.execute(select(OrganisationCalendar.id).where(OrganisationCalendar.organisation_id.in_(org_ids))).scalars().all()
        )

        if branch_ids:
            payroll_ids = list(
                db.execute(select(PayRoll.id).where(PayRoll.organisation_branch_id.in_(branch_ids))).scalars().all()
            )
            if payroll_ids:
                db.execute(delete(PaySlip).where(PaySlip.payroll_id.in_(payroll_ids)))
            db.execute(delete(PayRoll).where(PayRoll.organisation_branch_id.in_(branch_ids)))
            db.execute(delete(OrganisationPayrollLogs).where(OrganisationPayrollLogs.organisation_branch_id.in_(branch_ids)))

        db.execute(delete(OrganisationPayrollRule).where(OrganisationPayrollRule.organisation_id.in_(org_ids)))
        if emp_ids:
            db.execute(delete(SalaryComponent).where(SalaryComponent.employee_id.in_(emp_ids)))
            db.execute(delete(EmployeeSalaryStructure).where(EmployeeSalaryStructure.employee_id.in_(emp_ids)))
            db.execute(delete(LeaveRequest).where(LeaveRequest.employee_id.in_(emp_ids)))
        if att_ids:
            db.execute(delete(AttendanceLog).where(AttendanceLog.attendance_records_id.in_(att_ids)))
            db.execute(delete(AttendanceEvidence).where(AttendanceEvidence.attendance_record_id.in_(att_ids)))
        db.execute(delete(Attendance).where(Attendance.organisation_id.in_(org_ids)))

        if dept_ids:
            for d_id in dept_ids:
                dept = db.get(DepartmentModel, d_id)
                if dept:
                    dept.department_head = None
            for e_id in emp_ids:
                emp = db.get(Employee, e_id)
                if emp:
                    emp.team_id = None
                    emp.supervisor = None
            db.flush()
            db.execute(delete(Team).where(Team.department_id.in_(dept_ids)))
        if emp_ids:
            db.execute(delete(EmployeeFaceModel).where(EmployeeFaceModel.employee_id.in_(emp_ids)))
            db.execute(delete(EmployeeDocuments).where(EmployeeDocuments.employee_id.in_(emp_ids)))
            db.execute(delete(EmployeeDetails).where(EmployeeDetails.employee_id.in_(emp_ids)))
            db.execute(delete(EmployeeRoles).where(EmployeeRoles.employee_id.in_(emp_ids)))
        db.execute(delete(Employee).where(Employee.organisation_id.in_(org_ids)))

        if org_role_ids:
            db.execute(
                delete(OrganisationLevelRolePermissions).where(
                    OrganisationLevelRolePermissions.organisation_role_id.in_(org_role_ids)
                )
            )
            db.execute(delete(OrganisationRoles).where(OrganisationRoles.id.in_(org_role_ids)))
        db.execute(delete(DepartmentModel).where(DepartmentModel.organisation_id.in_(org_ids)))
        db.execute(delete(Shift).where(Shift.organisation_id.in_(org_ids)))
        if cal_ids:
            db.execute(delete(Holidays).where(Holidays.organisation_calender_id.in_(cal_ids)))
            db.execute(delete(OrganisationWorkSchedule).where(OrganisationWorkSchedule.calendar_id.in_(cal_ids)))
        db.execute(delete(OrganisationCalendar).where(OrganisationCalendar.organisation_id.in_(org_ids)))
        db.execute(delete(Subscription).where(Subscription.organisation_id.in_(org_ids)))
        db.execute(delete(Branch).where(Branch.organisation_id.in_(org_ids)))

    if user_ids:
        db.execute(delete(TempOtpStorage).where(TempOtpStorage.user_id.in_(user_ids)))
        db.execute(delete(Token).where(Token.user_id.in_(user_ids)))
        db.execute(delete(UserDeviceDetails).where(UserDeviceDetails.user_id.in_(user_ids)))
        db.execute(delete(UserRole).where(UserRole.user_id.in_(user_ids)))
        db.execute(delete(User).where(User.id.in_(user_ids)))

    if org_ids:
        db.execute(delete(Organisation).where(Organisation.id.in_(org_ids)))
    db.commit()


def seed_demo_test_data(
    db: Session | None = None,
    avg_users: int = 40,
    reset: bool = False,
    seed_otp: bool = True,
    embedding: list[float] | None = None,
) -> dict:
    """Seed 3 distinct system users and 2 full organisations averaging `avg_users` users each."""
    counts = distribute_demo_user_counts(len(ORG_DEMO_SPECS), avg_users)

    owns_session = db is None
    if owns_session:
        Base.metadata.create_all(bind=engine)
    session = db or SessionLocal()
    try:
        if reset:
            reset_demo_test_data(session)

        perm_map = _ensure_permissions(session)
        sys_role_map = _ensure_system_roles(session, perm_map)
        system_users = _seed_system_users(session, sys_role_map, seed_otp=seed_otp)
        resolved_embedding = embedding or resolve_demo_embedding(session)

        org_summaries: list[dict] = []
        for spec, count in zip(ORG_DEMO_SPECS, counts):
            core = _ensure_organisation_core(session, spec, count, perm_map)
            staff = _seed_org_users_and_teams(
                session, spec, core, count, resolved_embedding, seed_otp=seed_otp
            )
            ops = _seed_org_attendance_leaves_payroll(session, spec, core, staff)
            org_summaries.append(
                {
                    "organisation_code": spec.code,
                    "organisation_name": spec.name,
                    "total_users": count,
                    "admins": [r["email"] for r in staff["admins"]],
                    "hrs": [r["email"] for r in staff["hrs"]],
                    "managers": [r["email"] for r in staff["managers"]],
                    "sample_employees": [
                        r["email"]
                        for r in staff["employees"]
                        if r["role_name"] == "EMPLOYEE"
                    ][:3],
                    "branches": [b.branch_name for b in core["branches"]],
                    **ops,
                }
            )

        session.commit()
        return {
            "system_users": system_users,
            "organisations": org_summaries,
            "total_org_users": sum(counts),
            "avg_users_per_org": sum(counts) / len(counts),
            "dev_otp": "123456" if seed_otp else None,
        }
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


def _print_summary(summary: dict) -> None:
    print("=" * 70)
    print("Runamarga HRMS Demo/Test Data Seeder Completed")
    print("=" * 70)
    print(f"System Users ({len(summary['system_users'])}):")
    for su in summary["system_users"]:
        print(f"  - [{su['role']}] {su['email']} ({su['full_name']})")

    print(
        f"\nOrganisations ({len(summary['organisations'])}, total={summary['total_org_users']}, avg={summary['avg_users_per_org']:.1f}):"
    )
    for org in summary["organisations"]:
        print(f"  * {org['organisation_code']} — {org['organisation_name']} ({org['total_users']} users)")
        print(f"      Branches       : {', '.join(org['branches'])}")
        print(f"      Admins         : {', '.join(org['admins'])}")
        print(f"      HR Managers    : {', '.join(org['hrs'])}")
        print(f"      Team Managers  : {', '.join(org['managers'][:3])} (+{max(0, len(org['managers']) - 3)} more)")
        print(f"      Sample Emp     : {', '.join(org['sample_employees'])}")
        print(
            f"      Seeded Ops     : +{org['attendance_created']} attendance, "
            f"+{org['leaves_created']} leaves, +{org['payslips_created']} payslips"
        )
    if summary.get("dev_otp"):
        print(f"\nDev OTP seeded for immediate /auth/otp-verify tests: {summary['dev_otp']}")
    print("=" * 70)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed full multi-org & system test data.")
    parser.add_argument("--avg-users", type=int, default=40, help="Average users per organisation (default: 40)")
    parser.add_argument("--reset", action="store_true", help="Reset DEMO_ORG_* and demo system users first")
    parser.add_argument("--no-otp", action="store_true", help="Do not seed TempOtpStorage 123456 dev OTP rows")
    args = parser.parse_args()

    try:
        result = seed_demo_test_data(
            avg_users=args.avg_users,
            reset=args.reset,
            seed_otp=not args.no_otp,
        )
        _print_summary(result)
    except Exception as exc:
        print(f"Error during test data seeding: {exc}", file=sys.stderr)
        raise
