import calendar
import logging
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import and_, or_

from app.celery_app import celery_app
from app.db.database import SessionLocal
from app.enums.organissation_status_enums import OrganizationStatus
from app.enums.pay_roll_eums import PayRollPeriod, PayrollStatus
from app.models import Branch
from app.models.organisation_payroll_rule import OrganisationPayrollRule
from app.models.payroll_model import PayRoll
from app.tasks.payroll_window import (
    is_within_payroll_window,
    normalize_utc,
    resolve_timezone,
)
from app.tasks.payroll_worker import (
    _get_or_create_payroll,
    process_organisation_payroll,
)

logger = logging.getLogger("celery.tasks")

_LOCKED_PAYROLL_STATUSES = (
    PayrollStatus.PROCESSING,
    PayrollStatus.PROCESSED,
    PayrollStatus.COMPLETED,
)

_resolve_timezone = resolve_timezone


def _scheduled_day_for_month(year: int, month: int, payroll_day: int) -> int:
    """Clamp configured payroll_day to the valid day range for a given month."""
    last_day = calendar.monthrange(year, month)[1]
    return max(1, min(payroll_day, last_day))


def _build_due_rule_filter(now_utc: datetime):
    """Build SQL pre-filter matching rules due now across +/-1 day UTC timezone offsets."""
    utc_date = now_utc.date()
    candidate_dates = (
        utc_date - timedelta(days=1),
        utc_date,
        utc_date + timedelta(days=1),
    )

    candidate_days = sorted({d.day for d in candidate_dates})
    month_end_days = [
        d.day
        for d in candidate_dates
        if d.day == calendar.monthrange(d.year, d.month)[1]
    ]

    day_filters = [OrganisationPayrollRule.payroll_day.in_(candidate_days)]
    if month_end_days:
        day_filters.append(
            OrganisationPayrollRule.payroll_day >= min(month_end_days)
        )

    return and_(
        OrganisationPayrollRule.is_active.is_(True),
        OrganisationPayrollRule.auto_generate.is_(True),
        or_(
            OrganisationPayrollRule.next_run_at <= now_utc,
            and_(
                OrganisationPayrollRule.next_run_at.is_(None),
                or_(
                    OrganisationPayrollRule.payroll_period.in_(
                        (PayRollPeriod.DAILY, PayRollPeriod.WEEKLY)
                    ),
                    *day_filters,
                ),
            ),
        ),
    )


def is_payroll_rule_due(
    rule: OrganisationPayrollRule,
    now_utc: datetime,
) -> tuple[bool, datetime]:
    """Evaluate exact due status in the rule's local timezone."""
    tz = _resolve_timezone(rule.timezone)
    now_local = now_utc.astimezone(tz)

    if not rule.is_active or not rule.auto_generate:
        return False, now_local

    if rule.next_run_at is not None:
        next_run = rule.next_run_at
        if next_run.tzinfo is None:
            next_run = next_run.replace(tzinfo=timezone.utc)
        return next_run <= now_utc, now_local

    proc_time = rule.processing_time or time(0, 0)
    period = rule.payroll_period or PayRollPeriod.MONTHLY

    if period == PayRollPeriod.DAILY:
        return now_local.time() >= proc_time, now_local

    if period == PayRollPeriod.WEEKLY:
        scheduled_weekday = max(1, min(7, rule.payroll_day or 1))
        return (
            now_local.isoweekday() == scheduled_weekday
            and now_local.time() >= proc_time
        ), now_local

    scheduled_day = _scheduled_day_for_month(
        now_local.year,
        now_local.month,
        rule.payroll_day or 1,
    )
    return (
        now_local.day == scheduled_day and now_local.time() >= proc_time
    ), now_local


def compute_next_run_at(
    rule: OrganisationPayrollRule,
    now_local: datetime,
) -> datetime:
    """Compute the next scheduled UTC run timestamp after the current execution."""
    tz = _resolve_timezone(rule.timezone)
    proc_time = rule.processing_time or time(0, 0)
    period = rule.payroll_period or PayRollPeriod.MONTHLY
    configured_day = rule.payroll_day or 1

    if period == PayRollPeriod.DAILY:
        next_date = now_local.date() + timedelta(days=1)
    elif period == PayRollPeriod.WEEKLY:
        scheduled_weekday = max(1, min(7, configured_day))
        days_ahead = (scheduled_weekday - now_local.isoweekday()) % 7 or 7
        next_date = now_local.date() + timedelta(days=days_ahead)
    elif period == PayRollPeriod.YEARLY:
        next_year = now_local.year + 1
        next_day = _scheduled_day_for_month(next_year, now_local.month, configured_day)
        next_date = date(next_year, now_local.month, next_day)
    else:
        this_month_day = _scheduled_day_for_month(
            now_local.year,
            now_local.month,
            configured_day,
        )
        candidate_this_month = date(now_local.year, now_local.month, this_month_day)
        if candidate_this_month > now_local.date():
            next_date = candidate_this_month
        else:
            next_month = 1 if now_local.month == 12 else now_local.month + 1
            next_year = now_local.year + 1 if now_local.month == 12 else now_local.year
            next_day = _scheduled_day_for_month(next_year, next_month, configured_day)
            next_date = date(next_year, next_month, next_day)

    return datetime.combine(next_date, proc_time, tzinfo=tz).astimezone(timezone.utc)


@celery_app.task(name="app.tasks.get_active_organisation")
def get_active_organisation(
    reference_utc: datetime | None = None,
    enforce_window: bool = True,
):
    """Check 1 AM - 6 AM window and date-filtered rules before queuing branch payroll."""
    now_utc = normalize_utc(reference_utc)
    in_window, now_server_local = is_within_payroll_window(now_utc)
    if enforce_window and not in_window:
        logger.debug(
            "Skipping payroll check outside 1 AM - 6 AM window",
            extra={"checked_at": now_server_local.isoformat()},
        )
        return {
            "status": "outside_payroll_window",
            "checked_at": now_server_local.isoformat(),
        }

    db = SessionLocal()

    try:
        candidate_rules = (
            db.query(OrganisationPayrollRule)
            .filter(_build_due_rule_filter(now_utc))
            .all()
        )

        if not candidate_rules:
            logger.debug(
                "No payroll rules matched pre-filter date check",
                extra={"checked_date": now_utc.date().isoformat()},
            )
            return {
                "status": "no_due_payroll_rules",
                "checked_date": now_utc.date().isoformat(),
            }

        scheduled_branches = 0
        skipped_branches = 0

        for rule in candidate_rules:
            is_due, now_local = is_payroll_rule_due(rule, now_utc)
            if not is_due:
                continue

            target_month = now_local.month
            target_year = now_local.year

            branch_query = db.query(Branch).filter(
                Branch.organisation_id == rule.organisation_id,
                Branch.status == OrganizationStatus.ACTIVE,
            )
            if rule.organisation_branch_id is not None:
                branch_query = branch_query.filter(
                    Branch.id == rule.organisation_branch_id
                )

            branches = branch_query.all()
            if not branches:
                rule.next_run_at = compute_next_run_at(rule, now_local)
                db.commit()
                continue

            for branch in branches:
                existing_payroll = (
                    db.query(PayRoll)
                    .filter(
                        PayRoll.organisation_branch_id == branch.id,
                        or_(
                            and_(
                                PayRoll.payroll_month == target_month,
                                PayRoll.payroll_year == target_year,
                            ),
                            PayRoll.status == PayrollStatus.PENDING,
                        ),
                    )
                    .order_by(
                        PayRoll.payroll_year.desc(),
                        PayRoll.payroll_month.desc(),
                    )
                    .first()
                )
                if existing_payroll and existing_payroll.status in _LOCKED_PAYROLL_STATUSES:
                    skipped_branches += 1
                    continue

                run_month = getattr(existing_payroll, "payroll_month", target_month)
                run_year = getattr(existing_payroll, "payroll_year", target_year)
                payroll = existing_payroll or _get_or_create_payroll(
                    db=db,
                    branch_id=branch.id,
                    month=run_month,
                    year=run_year,
                )
                payroll.status = PayrollStatus.PROCESSING
                db.flush()

                process_organisation_payroll.delay(
                    str(branch.organisation_id),
                    str(branch.id),
                    run_month,
                    run_year,
                )
                scheduled_branches += 1

            rule.next_run_at = compute_next_run_at(rule, now_local)
            db.commit()

        if scheduled_branches == 0:
            return {
                "status": "no_due_payroll_rules"
                if skipped_branches == 0
                else "already_scheduled_or_processed",
                "scheduled_branches": 0,
                "skipped_branches": skipped_branches,
                "checked_date": now_utc.date().isoformat(),
            }

        return {
            "status": "scheduled",
            "scheduled_branches": scheduled_branches,
            "skipped_branches": skipped_branches,
            "checked_date": now_utc.date().isoformat(),
        }

    finally:
        db.close()