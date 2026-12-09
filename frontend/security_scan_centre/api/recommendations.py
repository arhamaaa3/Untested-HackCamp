from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from security_scan_centre.backend import recommendations as ai
from security_scan_centre.database import get_db
from security_scan_centre.models import Recommendation, Repository, Vulnerability
from security_scan_centre.schemas.recommendation import RecommendationOut, RecommendationResult

router = APIRouter(prefix="/api/vulnerabilities", tags=["AI Recommendations"])


@router.post("/{vuln_id}/recommendations", response_model=RecommendationResult)
def generate(vuln_id: int, provider: str = "gemini", force: bool = False, db: Session = Depends(get_db)):
    if provider not in ["gemini", "openai"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid AI provider."
        )

    vuln= db.get(Vulnerability, vuln_id)

    if not vuln:
        raise HTTPException(
            status_code=404,
            detail="Vulnerability not found"
        )

    repo = db.get(Repository, vuln.repository_id)

    result = ai.generate_recommendation(
        db,
        vuln,
        repo,
        provider=provider,
        force=force
    )

    row = result["row"]

    return RecommendationResult(
        status=result["status"],
        error_message=result["error_message"],
        recommendation=(
            RecommendationOut.model_validate(row)
            if row else None
        )
    )



@router.get("/{vuln_id}/recommendations", response_model=list[RecommendationOut])
def history(vuln_id: int, db: Session = Depends(get_db)):
    """Every saved recommendation for this vulnerability, newest first."""
    return (
        db.query(Recommendation)
        .filter(Recommendation.vulnerability_id == vuln_id)
        .order_by(Recommendation.id.desc())
        .all()
    )