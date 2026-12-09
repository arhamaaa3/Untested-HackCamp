from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from security_scan_centre.database import get_db
from security_scan_centre.models import Vulnerability, now
from security_scan_centre.schemas.vulnerability import SeveritySummary, StatusUpdate, VulnerabilityOut

router = APIRouter(prefix="/api/vulnerabilities", tags=["Security Vulnerabilities"])

SEVERITY_ORDER = case(
    {"critical": 0, "high": 1, "medium": 2, "low": 3},
    value=func.lower(Vulnerability.severity),
    else_=4,
)


@router.get("", response_model=list[VulnerabilityOut])
def list_vulnerabilities(
    repository_id: Optional[int] = None,
    severity: Optional[str] = None,
    status: Optional[str] = None,
    q: Optional[str] = None,
    include_resolved: bool = False,
    db: Session = Depends(get_db),
):
    """Filter by severity / status / repository, and search title, description, file or package."""
    query = db.query(Vulnerability)
    if repository_id:
        query = query.filter(Vulnerability.repository_id == repository_id)
    if severity:
        query = query.filter(func.lower(Vulnerability.severity) == severity.lower())
    if status:
        query = query.filter(Vulnerability.status == status)
    elif not include_resolved:
        query = query.filter(Vulnerability.status != "resolved")
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Vulnerability.title.ilike(like),
                Vulnerability.description.ilike(like),
                Vulnerability.file_path.ilike(like),
                Vulnerability.package.ilike(like),
            )
        )
    return query.order_by(SEVERITY_ORDER, Vulnerability.id).all()


@router.get("/summary", response_model=SeveritySummary)
def severity_summary(repository_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(func.lower(Vulnerability.severity), func.count(Vulnerability.id)).filter(
        Vulnerability.status != "resolved"
    )
    if repository_id:
        query = query.filter(Vulnerability.repository_id == repository_id)
    counts = {severity: number for severity, number in query.group_by(func.lower(Vulnerability.severity)).all()}
    return SeveritySummary(
        critical=counts.get("critical", 0),
        high=counts.get("high", 0),
        medium=counts.get("medium", 0),
        low=counts.get("low", 0),
        total=sum(counts.values()),
    )


@router.get("/{vuln_id}", response_model=VulnerabilityOut)
def get_vulnerability(vuln_id: int, db: Session = Depends(get_db)):
    vuln = db.get(Vulnerability, vuln_id)
    if not vuln:
        raise HTTPException(status_code=404, detail="Vulnerability not found")
    return vuln


@router.patch("/{vuln_id}/status", response_model=VulnerabilityOut)
def update_status(vuln_id: int, data: StatusUpdate, db: Session = Depends(get_db)):
    vuln = db.get(Vulnerability, vuln_id)
    if not vuln:
        raise HTTPException(status_code=404, detail="Vulnerability not found")
    vuln.status = data.status
    db.commit()
    db.refresh(vuln)
    return vuln