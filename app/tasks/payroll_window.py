from datetime import datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Branch
from app.models.organisation_payroll_rule import OrganisationPayrollRule

_FALLBACK_TIMEZONE = "Asia/Kolkata"


def resolve_timezone(tz_name: str | None = None) -> ZoneInfo:
    """Return a valid ZoneInfo object, falling back to PAYROLL_WINDOW_TIMEZONE."""
    default_tz = getattr(settings, "PAYROLL_WINDOW_TIMEZONE", _FALLBACK_TIMEZONE)
    try:
        return ZoneInfo(tz_name or default_tz)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(_FALLBACK_TIMEZONE)


def normalize_utc(dt: datetime | None = None) -> datetime:
    """Return a timezone-aware UTC datetime."""
    now_utc = dt or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        return now_utc.replace(tzinfo=timezone.utc)
    return now_utc.astimezone(timezone.utc)


def is_within_payroll_window(
    now_utc: datetime | None = None,
    *,
    tz_name: str | None = None,
) -> tuple[bool, datetime]:
    """Return (is_allowed, local_dt) for the configured 1 AM - 6 AM nightly window."""
    utc_dt = normalize_utc(now_utc)
    tz = resolve_timezone(tz_name)
    local_dt = utc_dt.astimezone(tz)

    if not getattr(settings, "PAYROLL_WINDOW_ENABLED", True):
        return True, local_dt

    start_hour = getattr(settings, "PAYROLL_WINDOW_START_HOUR", 1)
    end_hour = getattr(settings, "PAYROLL_WINDOW_END_HOUR", 6)
    return (start_hour <= local_dt.hour < end_hour), local_dt


def compute_next_window_start_utc(
    now_utc: datetime | None = None,
    *,
    tz_name: str | None = None,
) -> datetime:
    """Compute the next start of the nightly window (01:00) in UTC."""
    utc_dt = normalize_utc(now_utc)
    tz = resolve_timezone(tz_name)
    local_dt = utc_dt.astimezone(tz)
    start_hour = getattr(settings, "PAYROLL_WINDOW_START_HOUR", 1)

    target_date = (
        local_dt.date()
        if local_dt.hour < start_hour
        else local_dt.date() + timedelta(days=1)
    )
    return datetime.combine(
        target_date,
        time(start_hour, 0),
        tzinfo=tz,
    ).astimezone(timezone.utc)


def schedule_rule_next_window_resume(
    db: Session,
    branch_id: UUID,
    now_utc: datetime | None = None,
) -> None:
    """Advance the branch organisation's payroll rule to resume at tomorrow's 1 AM window."""
    branch = db.query(Branch).filter(Branch.id == branch_id).first()
    if branch is None:
        return

    rule = (
        db.query(OrganisationPayrollRule)
        .filter(
            OrganisationPayrollRule.organisation_id == branch.organisation_id,
            OrganisationPayrollRule.is_active.is_(True),
            OrganisationPayrollRule.auto_generate.is_(True),
        )
        .first()
    )
    if rule is not None:
        rule.next_run_at = compute_next_window_start_utc(
            now_utc,
            tz_name=rule.timezone,
        )
