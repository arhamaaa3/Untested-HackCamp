
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from security_scan_centre.backend import scanner
from security_scan_centre.database import get_db
from security_scan_centre.models import Repository, Scan, now
from security_scan_centre.schemas.scan import ScanCreate, ScanOut


router = APIRouter(
    prefix="/api/scans",
    tags=["Security Scan Centre"]
)


# Server-managed background scan workers.
scan_executor = ThreadPoolExecutor(
    max_workers=2,
    thread_name_prefix="security-scan"
)

scan_lock = Lock()


# ==========================================
# START A BACKGROUND SCAN
# ==========================================

@router.post(
    "",
    response_model=ScanOut,
    status_code=202
)
def start_scan(
    data: ScanCreate,
    db: Session = Depends(get_db)
):

    with scan_lock:

        repo = db.get(Repository, data.repository_id)

        if not repo:
            raise HTTPException(
                status_code=404,
                detail="Repository not found"
            )

        # Prevent duplicate scans for the same repository.
        running = db.query(Scan).filter(
            Scan.repository_id == repo.id,
            Scan.status.in_(["Queued", "Running"])
        ).first()

        if running:
            raise HTTPException(
                status_code=409,
                detail=f"Scan {running.id} is already running"
            )

        # Save the scan before starting background execution.
        scan = Scan(
            repository_id=repo.id,
            scan_type=data.scan_type,
            status="Queued"
        )

        db.add(scan)
        db.commit()
        db.refresh(scan)

        scan_id = scan.id

        # Capture the response before the worker updates the scan.
        response = ScanOut.model_validate(scan)

        try:

            # Execute independently of the browser request.
            scan_executor.submit(
                scanner.run_scan_job,
                scan_id
            )

        except RuntimeError as exc:

            scan.status = "Failed"
            scan.error = "Could not schedule background scan"
            scan.finished_at = now()

            db.commit()

            raise HTTPException(
                status_code=503,
                detail="Could not schedule background scan"
            ) from exc

    # Return immediately without waiting for Snyk to finish.
    return response


# ==========================================
# RETRIEVE SCAN HISTORY OR ACTIVE SCANS
# ==========================================

@router.get("", response_model=list[ScanOut])
def scan_history(
    repository_id: int | None = None,
    active_only: bool = False,
    db: Session = Depends(get_db)
):

    query = db.query(Scan)

    if repository_id is not None:
        query = query.filter(
            Scan.repository_id == repository_id
        )

    if active_only:

        return query.filter(
            Scan.status.in_(["Queued", "Running"])
        ).order_by(
            Scan.started_at.desc()
        ).all()

    return query.order_by(
        Scan.started_at.desc()
    ).limit(50).all()


# ==========================================
# RETRIEVE INDIVIDUAL SCAN
# ==========================================

@router.get("/{scan_id}", response_model=ScanOut)
def get_scan(
    scan_id: int,
    db: Session = Depends(get_db)
):

    scan = db.get(Scan, scan_id)

    if not scan:
        raise HTTPException(
            status_code=404,
            detail="Scan not found"
        )

    return scan
