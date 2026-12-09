
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from security_scan_centre.backend.repository import resolve_repo_path
from security_scan_centre.backend.validation import validate_proposal

from security_scan_centre.database import get_db, SessionLocal

from security_scan_centre.models import (
    Proposal,
    Recommendation,
    Repository,
    ValidationRun,
    Vulnerability,
)

from security_scan_centre.schemas.workbench import ValidationOut


router = APIRouter(
    prefix="/api/proposals",
    tags=["Validation"]
)


# ==========================================
# BACKGROUND VALIDATION WORKER
# ==========================================

validation_executor = ThreadPoolExecutor(
    max_workers=2,
    thread_name_prefix="background-validation"
)

validation_lock = Lock()


def validation_guard():
    with validation_lock:
        yield


# ==========================================
# EXECUTE VALIDATION IN THE BACKGROUND
# ==========================================

def run_validation_job(run_id: int):

    db = SessionLocal()

    try:

        run = db.get(ValidationRun, run_id)

        if not run:
            return

        proposal = db.get(
            Proposal,
            run.proposal_id
        )

        if not proposal:
            raise ValueError("Proposal not found")

        run.overall = "Running"
        db.commit()

        rec = db.get(
            Recommendation,
            proposal.recommendation_id
        )

        if not rec:
            raise ValueError("Recommendation not found")

        vuln = db.get(
            Vulnerability,
            rec.vulnerability_id
        )

        if not vuln:
            raise ValueError("Vulnerability not found")

        repo = db.get(
            Repository,
            vuln.repository_id
        )

        if not repo:
            raise ValueError("Repository not found")

        repo_path = resolve_repo_path(repo.path)

        # Run all existing validation checks.
        overall, checks = validate_proposal(
            str(repo_path),
            proposal,
            vuln
        )

        # Save the completed validation results.
        with validation_lock:

            run.overall = overall
            run.checks = checks

            if overall == "Passed":
                vuln.status = "validated"

            elif vuln.status == "validated":
                vuln.status = "in_review"

            if proposal.status == "Validating":
                proposal.status = "Pending review"

            db.commit()

    except Exception as exc:

        db.rollback()

        with validation_lock:

            run = db.get(ValidationRun, run_id)

            if run:

                run.overall = "Failed"

                run.checks = [
                    {
                        "name": "Validation execution",
                        "status": "Failed",
                        "detail": str(exc)[-1500:]
                    }
                ]

                proposal = db.get(
                    Proposal,
                    run.proposal_id
                )

                if (
                    proposal
                    and proposal.status == "Validating"
                ):
                    proposal.status = "Pending review"

                db.commit()

    finally:

        db.close()


# ==========================================
# START BACKGROUND VALIDATION
# ==========================================

@router.post(
    "/{proposal_id}/validate",
    response_model=ValidationOut,
    status_code=202
)
def validate(
    proposal_id: int,
    db: Session = Depends(get_db)
):

    with validation_lock:

        proposal = db.get(
            Proposal,
            proposal_id
        )

        if not proposal:

            raise HTTPException(
                status_code=404,
                detail="Proposal not found"
            )

        active = (
            db.query(ValidationRun)
            .filter(
                ValidationRun.proposal_id == proposal_id,
                ValidationRun.overall.in_(
                    ["Queued", "Running"]
                )
            )
            .first()
        )

        if active:

            raise HTTPException(
                status_code=409,
                detail="Validation is already running"
            )

        if proposal.status != "Pending review":

            raise HTTPException(
                status_code=409,
                detail="Only pending proposals can be validated"
            )

        # Create the validation record immediately.
        run = ValidationRun(
            proposal_id=proposal.id,
            overall="Queued",
            checks=[]
        )

        # Prevent approval while checks are running.
        proposal.status = "Validating"

        db.add(run)
        db.commit()
        db.refresh(run)

        run_id = run.id

        response = ValidationOut.model_validate(run)

        try:

            # Run independently of the browser.
            validation_executor.submit(
                run_validation_job,
                run_id
            )

        except RuntimeError as exc:

            run.overall = "Failed"

            run.checks = [
                {
                    "name": "Validation execution",
                    "status": "Failed",
                    "detail": "Could not schedule validation"
                }
            ]

            proposal.status = "Pending review"

            db.commit()

            raise HTTPException(
                status_code=503,
                detail="Could not schedule validation"
            ) from exc

    return response


# ==========================================
# RETRIEVE ACTIVE BACKGROUND VALIDATIONS
# ==========================================

@router.get(
    "/validations/active",
    response_model=list[ValidationOut]
)
def active_validations(
    db: Session = Depends(get_db)
):

    return (
        db.query(ValidationRun)
        .filter(
            ValidationRun.overall.in_(
                ["Queued", "Running"]
            )
        )
        .order_by(ValidationRun.id.desc())
        .all()
    )

@router.get(
    "/{proposal_id}/validations",
    response_model=list[ValidationOut]
)
def validation_history(
    proposal_id: int,
    db: Session = Depends(get_db)
):

    return (
        db.query(ValidationRun)
        .filter_by(proposal_id=proposal_id)
        .order_by(ValidationRun.id.desc())
        .all()
    )
