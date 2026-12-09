
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)

from sqlalchemy.orm import Session

from security_scan_centre.backend.approval import (
    ApprovalBlocked,
    check_can_approve,
)

# NEW: Background validation protection.
from security_scan_centre.api.validation import validation_guard

from security_scan_centre.database import get_db

from security_scan_centre.models import (
    Approval,
    Proposal,
    Recommendation,
    ValidationRun,
    Vulnerability,
)

from security_scan_centre.schemas.workbench import (
    ApprovalCreate,
    ApprovalOut,
)


router = APIRouter(
    prefix="/api/proposals",
    tags=["Human Review"]
)


# ==========================================
# APPROVE OR REJECT A PROPOSAL
# ==========================================

@router.post(
    "/{proposal_id}/approval",
    response_model=ApprovalOut,
    status_code=201,
    dependencies=[Depends(validation_guard)]
)
def decide(
    proposal_id: int,
    data: ApprovalCreate,
    request: Request,
    db: Session = Depends(get_db)
):

    # Obtain the authenticated user's identity.
    reviewer = getattr(
        request.state,
        "username",
        None
    )

    role = getattr(
        request.state,
        "role",
        None
    )

    # Verify that the user is authenticated.
    if not reviewer:

        raise HTTPException(
            status_code=401,
            detail="You must log in first"
        )

    # Only administrators can approve or reject.
    if role != "admin":

        raise HTTPException(
            status_code=403,
            detail="Administrator permission required"
        )

    # Retrieve the selected proposal.
    proposal = db.get(
        Proposal,
        proposal_id
    )

    if not proposal:

        raise HTTPException(
            status_code=404,
            detail="Proposal not found"
        )

    # NEW: Prevent decisions during background validation.
    active_validation = (
        db.query(ValidationRun)
        .filter(
            ValidationRun.proposal_id == proposal.id,
            ValidationRun.overall.in_(
                ["Queued", "Running"]
            )
        )
        .first()
    )

    if active_validation:

        raise HTTPException(
            status_code=409,
            detail=(
                "Validation is currently running. "
                "Wait until it finishes before "
                "making an approval decision."
            )
        )

    # Prevent reviewing an already decided proposal.
    if proposal.status != "Pending review":

        raise HTTPException(
            status_code=409,
            detail=f"Proposal is already {proposal.status}"
        )

    # Retrieve the latest validation results.
    latest = (
        db.query(ValidationRun)
        .filter_by(proposal_id=proposal.id)
        .order_by(ValidationRun.id.desc())
        .first()
    )

    # Check whether the decision is permitted.
    try:

        check_can_approve(
            latest,
            data.decision,
            data.override_validation,
            data.comments
        )

    except ApprovalBlocked as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        ) from exc

    # Retrieve the associated AI recommendation.
    rec = db.get(
        Recommendation,
        proposal.recommendation_id
    )

    if not rec:

        raise HTTPException(
            status_code=404,
            detail="Recommendation not found"
        )

    # Retrieve the associated vulnerability.
    vuln = db.get(
        Vulnerability,
        rec.vulnerability_id
    )

    if not vuln:

        raise HTTPException(
            status_code=404,
            detail="Vulnerability not found"
        )

    # Create the approval record.
    # The reviewer comes from the authenticated
    # backend session, not the frontend request.
    approval = Approval(
        proposal_id=proposal.id,
        decision=data.decision,
        reviewer=reviewer,
        comments=data.comments,
        override_validation=data.override_validation
    )

    # Update the remediation status.
    if data.decision == "approve":

        proposal.status = "Approved"
        rec.status = "approved"
        vuln.status = "approved"

    else:

        proposal.status = "Rejected"
        rec.status = "rejected"
        vuln.status = "open"

    # Save the decision permanently.
    db.add(approval)
    db.commit()
    db.refresh(approval)

    return approval


# ==========================================
# RETRIEVE APPROVAL HISTORY
# ==========================================

@router.get(
    "/{proposal_id}/approvals",
    response_model=list[ApprovalOut]
)
def approval_history(
    proposal_id: int,
    db: Session = Depends(get_db)
):

    return (
        db.query(Approval)
        .filter_by(proposal_id=proposal_id)
        .order_by(Approval.id)
        .all()
    )
