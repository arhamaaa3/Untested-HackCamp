
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from security_scan_centre.backend.recommendations import (
    latest_recommendation,
)
from security_scan_centre.backend.repository import resolve_repo_path
from security_scan_centre.backend.workbench import (
    ProposalError,
    build_proposal,
)
from security_scan_centre.database import get_db

from security_scan_centre.models import (
    Proposal,
    Recommendation,
    Repository,
    ValidationRun,
    Vulnerability,
)

from security_scan_centre.schemas.recommendation import RecommendationOut
from security_scan_centre.schemas.vulnerability import VulnerabilityOut

from security_scan_centre.schemas.workbench import (
    ProposalCreate,
    ProposalOut,
    ValidationOut,
    WorkbenchOut,
)


router = APIRouter(
    prefix="/api",
    tags=["Vulnerability Workbench"]
)


@router.get(
    "/vulnerabilities/{vuln_id}/workbench",
    response_model=WorkbenchOut
)
def workbench(
    vuln_id: int,
    db: Session = Depends(get_db)
):

    vuln = db.get(Vulnerability, vuln_id)

    if not vuln:
        raise HTTPException(
            status_code=404,
            detail="Vulnerability not found"
        )

    rec = latest_recommendation(db, vuln_id)

    proposals = []
    latest_validation = None

    if rec:

        proposals = (
            db.query(Proposal)
            .filter_by(recommendation_id=rec.id)
            .order_by(Proposal.id)
            .all()
        )

        if proposals:

            latest_validation = (
                db.query(ValidationRun)
                .filter_by(proposal_id=proposals[-1].id)
                .order_by(ValidationRun.id.desc())
                .first()
            )

    return WorkbenchOut(
        vulnerability=VulnerabilityOut.model_validate(vuln),

        recommendation=(
            RecommendationOut.model_validate(rec)
            if rec else None
        ),

        proposals=[
            ProposalOut.model_validate(p)
            for p in proposals
        ],

        latest_validation=(
            ValidationOut.model_validate(latest_validation)
            if latest_validation else None
        ),
    )


@router.post(
    "/proposals",
    response_model=ProposalOut,
    status_code=201
)
def create_proposal(
    data: ProposalCreate,
    db: Session = Depends(get_db)
):

    rec = db.get(
        Recommendation,
        data.recommendation_id
    )

    if not rec:
        raise HTTPException(
            status_code=404,
            detail="Recommendation not found"
        )

    fixes = rec.payload.get("fixes", [])

    if data.fix_index < 0 or data.fix_index >= len(fixes):
        raise HTTPException(
            status_code=422,
            detail="That fix option does not exist"
        )

    vuln = db.get(
        Vulnerability,
        rec.vulnerability_id
    )

    if not vuln:
        raise HTTPException(
            status_code=404,
            detail="Vulnerability not found"
        )

    repo = db.get(
        Repository,
        vuln.repository_id
    )

    if not repo:
        raise HTTPException(
            status_code=404,
            detail="Repository not found"
        )

    try:

        built = build_proposal(
            str(resolve_repo_path(repo.path)),
            vuln.file_path,
            fixes[data.fix_index]
        )

    except (ProposalError, ValueError, OSError) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    proposal = Proposal(
        recommendation_id=rec.id,
        fix_index=data.fix_index,
        status="Pending review",
        **built
    )

    vuln.status = "in_review"

    db.add(proposal)
    db.commit()
    db.refresh(proposal)

    return proposal


@router.get(
    "/proposals/{proposal_id}",
    response_model=ProposalOut
)
def get_proposal(
    proposal_id: int,
    db: Session = Depends(get_db)
):

    proposal = db.get(
        Proposal,
        proposal_id
    )

    if not proposal:
        raise HTTPException(
            status_code=404,
            detail="Proposal not found"
        )

    return proposal
