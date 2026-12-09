"""Seed and manage multi-organisation load-test users for punch-in/punch-out benchmarks.

Creates 3 organisations by default (with staggered employee counts averaging 50 per org:
45 + 50 + 55 = 150 users total), ensures branches, shifts, roles, permissions, and
face embeddings exist, and exports `load_tests/test_users.json` with JWT tokens.

Usage:
  ./.venv/bin/python -m load_tests.seed_multi_org_load_data
  ./.venv/bin/python -m load_tests.seed_multi_org_load_data --export-tokens
  ./.venv/bin/python -m load_tests.seed_multi_org_load_data --cleanup-attendance
  ./.venv/bin/python -m load_tests.seed_multi_org_load_data --reset
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, time
import json
from pathlib import Path
import sys
import time as time_mod
import uuid

from sqlalchemy import delete, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.database import Base, SessionLocal, engine
from app.enums.employee_status import EmployeeStatus
from app.enums.organissation_status_enums import OrganizationStatus
from app.enums.permission_scop import PermissionScopEnumUpdate
from app.enums.scops import AccountType
from app.enums.user_status_enums import UserStatus
from app.enums.work_mode import WorkMode
from app.models import (
    Attendance,
    AttendanceEvidence,
    Branch,
    Employee,
    EmployeeDetails,
    EmployeeFaceModel,
    EmployeeRoles,
    Organisation,
    OrganisationLevelRolePermissions,
    OrganisationRoles,
    Permission,
    Shift,
    User,
)
from app.security.jwt_handler import create_access_token

DEFAULT_OUTPUT_PATH = Path("load_tests/test_users.json")
DEFAULT_SAMPLE_IMAGE = Path("load_tests/sample_face.jpg")
LOAD_ORG_PREFIX = "LOAD_ORG_"


@dataclass(frozen=True)
class OrgSeedSpec:
    code: str
    name: str
    email: str
    city: str
    state: str
    latitude: float
    longitude: float
    phone: str


ORG_SPECS: tuple[OrgSeedSpec, ...] = (
    OrgSeedSpec(
        code="LOAD_ORG_1",
        name="Load Test Org Bengaluru",
        email="load.org1@runamarga.local",
        city="Bengaluru",
        state="Karnataka",
        latitude=12.9716,
        longitude=77.5946,
        phone="+919000000001",
    ),
    OrgSeedSpec(
        code="LOAD_ORG_2",
        name="Load Test Org Mumbai",
        email="load.org2@runamarga.local",
        city="Mumbai",
        state="Maharashtra",
        latitude=19.0760,
        longitude=72.8777,
        phone="+919000000002",
    ),
    OrgSeedSpec(
        code="LOAD_ORG_3",
        name="Load Test Org Delhi",
        email="load.org3@runamarga.local",
        city="New Delhi",
        state="Delhi",
        latitude=28.6139,
        longitude=77.2090,
        phone="+919000000003",
    ),
)

REQUIRED_ORG_PERMISSIONS: tuple[tuple[str, str], ...] = (
    ("attendance.punch", "Punch self attendance in/out"),
    ("employee.view", "View employee records"),
)


def distribute_user_counts(org_count: int = 3, avg_users: int = 50) -> list[int]:
    """Return per-organisation user counts summing to `org_count * avg_users`."""
    if org_count <= 0:
        raise ValueError("org_count must be positive")
    if avg_users <= 0:
        raise ValueError("avg_users must be positive")
    if org_count == 1:
        return [avg_users]
    if org_count == 3 and avg_users >= 10:
        # Realistic staggered counts around the requested average (e.g. 45, 50, 55 -> avg 50)
        return [avg_users - 5, avg_users, avg_users + 5]
    return [avg_users for _ in range(org_count)]


def resolve_sample_embedding(db: Session, image_path: Path) -> list[float]:
    """Extract a real 512-D ArcFace embedding from `image_path` cleanly."""
    from app.face_model.face_embedding import extract_face_embedding

    candidate_paths: list[Path] = []
    if image_path.exists():
        candidate_paths.append(image_path)
    uploads_dir = Path("uploads")
    if uploads_dir.exists():
        for found in sorted(uploads_dir.rglob("*.jpg")):
            if found not in candidate_paths:
                candidate_paths.append(found)

    for candidate in candidate_paths:
        try:
            embedding = extract_face_embedding(str(candidate))
            if image_path != candidate:
                image_path.parent.mkdir(parents=True, exist_ok=True)
                image_path.write_bytes(candidate.read_bytes())
            return embedding
        except Exception:
            continue

    existing_face = db.execute(select(EmployeeFaceModel.embedding).limit(1)).scalar_one_or_none()
    if existing_face:
        return list(existing_face)

    raise RuntimeError(
        f"Could not extract face embedding from {image_path} and no existing embedding found in DB."
    )


def _ensure_permissions(db: Session) -> list[Permission]:
    perms: list[Permission] = []
    for perm_name, desc in REQUIRED_ORG_PERMISSIONS:
        perm = db.execute(
            select(Permission).where(Permission.name == perm_name)
        ).scalar_one_or_none()
        if perm is None:
            perm = Permission(
                id=uuid.uuid4(),
                name=perm_name,
                description=desc,
                scope=PermissionScopEnumUpdate.ORGANIZATION,
                assignable=True,
            )
            db.add(perm)
            db.flush()
        perms.append(perm)
    return perms


def _ensure_org_structure(
    db: Session,
    spec: OrgSeedSpec,
    perms: list[Permission],
    target_count: int,
) -> tuple[Organisation, Branch, Shift, OrganisationRoles]:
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
            address=f"Tech Park, {spec.city}",
            phone_number=spec.phone,
            latitude=spec.latitude,
            longitude=spec.longitude,
            allowed_radius=200,
            number_of_employee=target_count,
        )
        db.add(org)
        db.flush()
    else:
        org.latitude = spec.latitude
        org.longitude = spec.longitude
        org.allowed_radius = 200
        org.status = OrganizationStatus.ACTIVE
        org.number_of_employee = max(org.number_of_employee or 0, target_count)

    branch = db.execute(
        select(Branch).where(
            Branch.organisation_id == org.id,
            Branch.branch_name == f"{spec.city} Main Branch",
        )
    ).scalar_one_or_none()
    if branch is None:
        branch = Branch(
            id=uuid.uuid4(),
            branch_name=f"{spec.city} Main Branch",
            organisation_id=org.id,
            address=f"Tech Park, {spec.city}",
            city=spec.city,
            state=spec.state,
            zip_code="560001",
            latitude=spec.latitude,
            longitude=spec.longitude,
            geofencing=200,
            grace_period=15,
            total_number_of_paid_leaves=12,
            is_verified=True,
            status=OrganizationStatus.ACTIVE,
        )
        db.add(branch)
        db.flush()

    shift = db.execute(
        select(Shift).where(
            Shift.organisation_id == org.id,
            Shift.name == "Load Test Shift",
        )
    ).scalar_one_or_none()
    if shift is None:
        shift = Shift(
            name="Load Test Shift",
            organisation_id=org.id,
            branch_id=branch.id,
            start_time=time(9, 0),
            end_time=time(18, 0),
            grace_minutes=15,
            break_time_minutes=60,
            break_type="LUNCH",
        )
        db.add(shift)
        db.flush()

    role = db.execute(
        select(OrganisationRoles).where(
            OrganisationRoles.organisation_id == org.id,
            OrganisationRoles.role_name == "EMPLOYEE",
        )
    ).scalar_one_or_none()
    if role is None:
        role = OrganisationRoles(
            id=uuid.uuid4(),
            role_name="EMPLOYEE",
            description="Employee self-service attendance role",
            organisation_id=org.id,
            branch_id=branch.id,
        )
        db.add(role)
        db.flush()

    for perm in perms:
        exists_map = db.execute(
            select(OrganisationLevelRolePermissions).where(
                OrganisationLevelRolePermissions.organisation_role_id == role.id,
                OrganisationLevelRolePermissions.permission_id == perm.id,
            )
        ).scalar_one_or_none()
        if exists_map is None:
            db.add(
                OrganisationLevelRolePermissions(
                    organisation_role_id=role.id,
                    permission_id=perm.id,
                )
            )
    db.flush()
    return org, branch, shift, role


def seed_multi_org_load_data(
    avg_users: int = 50,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    sample_image: Path = DEFAULT_SAMPLE_IMAGE,
) -> list[dict]:
    Base.metadata.create_all(bind=engine)
    counts = distribute_user_counts(len(ORG_SPECS), avg_users)
    exported_users: list[dict] = []

    with SessionLocal() as db:
        embedding = resolve_sample_embedding(db, sample_image)
        perms = _ensure_permissions(db)

        for spec, user_count in zip(ORG_SPECS, counts):
            org, branch, shift, role = _ensure_org_structure(db, spec, perms, user_count)
            print(f"[Seed] {org.organisation_code} ({org.name}) -> {user_count} users")

            for idx in range(1, user_count + 1):
                emp_code = f"L{spec.code[-1]}E{idx:03d}"
                email = f"{spec.code.lower()}_emp{idx:03d}@loadtest.local"
                full_name = f"Load User {spec.code[-1]}-{idx:03d}"

                user = db.execute(
                    select(User).where(User.email == email)
                ).scalar_one_or_none()
                if user is None:
                    user = User(
                        id=uuid.uuid4(),
                        organisation_id=org.id,
                        full_name=full_name,
                        email=email,
                        account_type=AccountType.ORGANISATION,
                        status=UserStatus.ACTIVE,
                    )
                    db.add(user)
                    db.flush()
                else:
                    user.organisation_id = org.id
                    user.status = UserStatus.ACTIVE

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
                        designation="Load Test Engineer",
                        organisation_branch_id=branch.id,
                        employee_status=EmployeeStatus.ACTIVE,
                        shift_id=shift.id,
                        join_date=date(2026, 1, 1),
                        work_mode=WorkMode.WFO,
                    )
                    db.add(employee)
                    db.flush()
                else:
                    employee.organisation_branch_id = branch.id
                    employee.employee_status = EmployeeStatus.ACTIVE
                    employee.work_mode = WorkMode.WFO

                emp_role = db.execute(
                    select(EmployeeRoles).where(
                        EmployeeRoles.employee_id == employee.id,
                        EmployeeRoles.organisation_roles_id == role.id,
                    )
                ).scalar_one_or_none()
                if emp_role is None:
                    db.add(
                        EmployeeRoles(
                            id=uuid.uuid4(),
                            employee_id=employee.id,
                            organisation_roles_id=role.id,
                        )
                    )

                details = db.execute(
                    select(EmployeeDetails).where(EmployeeDetails.employee_id == employee.id)
                ).scalar_one_or_none()
                if details is None:
                    db.add(
                        EmployeeDetails(
                            id=uuid.uuid4(),
                            employee_id=employee.id,
                            full_name=full_name[:50],
                            dob=date(1995, 1, 1),
                            gender="OTHER",
                            marital_status="SINGLE",
                            address=spec.city[:30],
                            city=spec.city[:30],
                            state=spec.state[:30],
                        )
                    )

                face = db.execute(
                    select(EmployeeFaceModel).where(
                        EmployeeFaceModel.employee_id == employee.id
                    )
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

                token = create_access_token(
                    user_id=user.id,
                    user_role=user.account_type,
                    organisation_id=org.id,
                    employee_id=employee.id,
                    permissions=[perm.name for perm in perms],
                )
                exported_users.append(
                    {
                        "organisation_code": org.organisation_code,
                        "organisation_id": str(org.id),
                        "employee_code": employee.employee_code,
                        "employee_id": str(employee.id),
                        "email": email,
                        "lat": spec.latitude,
                        "lng": spec.longitude,
                        "token": token,
                    }
                )

        db.commit()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(exported_users, indent=2), encoding="utf-8")
    print(
        f"[Done] Exported {len(exported_users)} users across {len(ORG_SPECS)} "
        f"organisations (avg {len(exported_users) / len(ORG_SPECS):.1f}/org) -> {output_path}"
    )
    return exported_users


def _run_with_db_retry(fn, attempts: int = 3, delay_seconds: float = 1.5):
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except OperationalError:
            if attempt == attempts:
                raise
            time_mod.sleep(delay_seconds)


def export_load_test_tokens(output_path: Path = DEFAULT_OUTPUT_PATH) -> list[dict]:
    """Mint fresh JWT tokens for already-seeded LOAD_ORG_* employees."""
    def _query_rows():
        with SessionLocal() as db:
            return db.execute(
                select(Organisation, Branch, Employee, User)
                .join(Branch, Branch.organisation_id == Organisation.id)
                .join(Employee, Employee.organisation_branch_id == Branch.id)
                .join(User, User.id == Employee.user_id)
                .where(Organisation.organisation_code.like(f"{LOAD_ORG_PREFIX}%"))
                .order_by(Organisation.organisation_code, Employee.employee_code)
            ).all()

    exported_users: list[dict] = []
    rows = _run_with_db_retry(_query_rows)
    if not rows:
        raise RuntimeError("No LOAD_ORG_* users found in database. Run seed first.")

    default_permissions = [perm_name for perm_name, _ in REQUIRED_ORG_PERMISSIONS]
    for org, branch, employee, user in rows:
        token = create_access_token(
            user_id=user.id,
            user_role=user.account_type,
            organisation_id=org.id,
            employee_id=employee.id,
            permissions=default_permissions,
        )
        exported_users.append(
            {
                "organisation_code": org.organisation_code,
                "organisation_id": str(org.id),
                "employee_code": employee.employee_code,
                "employee_id": str(employee.id),
                "email": user.email,
                "lat": branch.latitude,
                "lng": branch.longitude,
                "token": token,
            }
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(exported_users, indent=2), encoding="utf-8")
    print(f"[Tokens] Refreshed {len(exported_users)} JWT tokens -> {output_path}")
    return exported_users


def cleanup_load_attendance(target_date: date | None = None) -> int:
    """Remove attendance & evidence rows only for LOAD_ORG_* organisations."""
    def _cleanup() -> int:
        with SessionLocal() as db:
            org_ids = list(
                db.execute(
                    select(Organisation.id).where(
                        Organisation.organisation_code.like(f"{LOAD_ORG_PREFIX}%")
                    )
                ).scalars()
            )
            if not org_ids:
                print("[Cleanup] No LOAD_ORG_* organisations found.")
                return 0

            att_stmt = select(Attendance.id).where(Attendance.organisation_id.in_(org_ids))
            if target_date is not None:
                att_stmt = att_stmt.where(Attendance.attendance_date == target_date)
            att_ids = list(db.execute(att_stmt).scalars())
            if not att_ids:
                print("[Cleanup] No load-test attendance records to delete.")
                return 0

            db.execute(
                delete(AttendanceEvidence).where(
                    AttendanceEvidence.attendance_record_id.in_(att_ids)
                )
            )
            deleted = db.execute(
                delete(Attendance).where(Attendance.id.in_(att_ids))
            ).rowcount
            db.commit()
            print(f"[Cleanup] Deleted {deleted or 0} load-test attendance records.")
            return int(deleted or 0)

    return _run_with_db_retry(_cleanup)


def reset_load_test_orgs() -> None:
    """Remove LOAD_ORG_* organisations and related load-test rows."""
    cleanup_load_attendance(target_date=None)
    with SessionLocal() as db:
        org_ids = list(
            db.execute(
                select(Organisation.id).where(
                    Organisation.organisation_code.like(f"{LOAD_ORG_PREFIX}%")
                )
            ).scalars()
        )
        if not org_ids:
            print("[Reset] No LOAD_ORG_* organisations found.")
            return

        emp_ids = list(
            db.execute(
                select(Employee.id).where(Employee.organisation_id.in_(org_ids))
            ).scalars()
        )
        if emp_ids:
            db.execute(delete(EmployeeFaceModel).where(EmployeeFaceModel.employee_id.in_(emp_ids)))
            db.execute(delete(EmployeeRoles).where(EmployeeRoles.employee_id.in_(emp_ids)))
            db.execute(delete(EmployeeDetails).where(EmployeeDetails.employee_id.in_(emp_ids)))
            db.execute(delete(Employee).where(Employee.id.in_(emp_ids)))

        db.execute(delete(User).where(User.organisation_id.in_(org_ids)))
        db.execute(delete(Shift).where(Shift.organisation_id.in_(org_ids)))
        db.execute(delete(OrganisationRoles).where(OrganisationRoles.organisation_id.in_(org_ids)))
        db.execute(delete(Branch).where(Branch.organisation_id.in_(org_ids)))
        db.execute(delete(Organisation).where(Organisation.id.in_(org_ids)))
        db.commit()
        print(f"[Reset] Removed {len(org_ids)} LOAD_ORG_* organisations and associated rows.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage multi-org attendance load test data.")
    parser.add_argument("--avg-users", type=int, default=50, help="Average users per org (default: 50)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="Output JSON path")
    parser.add_argument("--sample-image", type=Path, default=DEFAULT_SAMPLE_IMAGE, help="Face image path")
    parser.add_argument(
        "--export-tokens",
        action="store_true",
        help="Refresh JWT tokens in output JSON for existing LOAD_ORG_* employees",
    )
    parser.add_argument(
        "--cleanup-attendance",
        action="store_true",
        help="Delete load-test attendance records so k6 can re-run cleanly",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete all LOAD_ORG_* test data",
    )

    args = parser.parse_args(argv)
    if args.reset:
        reset_load_test_orgs()
        return 0
    if args.cleanup_attendance:
        cleanup_load_attendance(target_date=None)
        return 0
    if args.export_tokens:
        export_load_test_tokens(output_path=args.output)
        return 0

    seed_multi_org_load_data(
        avg_users=args.avg_users,
        output_path=args.output,
        sample_image=args.sample_image,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
