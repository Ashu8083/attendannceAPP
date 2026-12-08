from celery import group
from app.celery_app import celery_app
from app.db.database import SessionLocal
from app.enums.organissation_status_enums import OrganizationStatus
from app.models import Branch
from app.models.organisation_payroll_rule import OrganisationPayrollRule
from app.tasks.payroll_worker import process_organisation_payroll


@celery_app.task(name="app.tasks.get_active_organisation")
def get_active_organisation():

    db = SessionLocal()

    try:
        branches = (
            db.query(Branch)
            .join(
                OrganisationPayrollRule,
                Branch.organisation_id == OrganisationPayrollRule.organisation_id
            )
            .filter(
                Branch.status == OrganizationStatus.ACTIVE
            )
            .distinct()
            .all()
        )

        if not branches:
            return {"status": "no_active_branches"}

        for branch in branches:

            process_organisation_payroll.delay(
                str(branch.organisation_id),
                str(branch.id)
            )

        return {
            "status": "scheduled",
            "total_branches": len(branches)
        }

    finally:
        db.close()