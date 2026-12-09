from pathlib import Path

from sqlalchemy import func

from security_scan_centre.config import settings
from security_scan_centre.models import Vulnerability

WEIGHTS = {"critical": 25, "high": 10, "medium":3, "low":1}


def open_severity_counts(db, repository_id: int) -> dict:
    rows = (
        db.query(func.lower(Vulnerability.severity), func.count(Vulnerability.id))
        .filter(Vulnerability.repository_id == repository_id, Vulnerability.status != "resolved")
        .group_by(func.lower(Vulnerability.severity))
        .all()
    )
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for severity, number in rows:
        counts[severity] = counts.get(severity, 0) + number
    return counts


def health_score(counts: dict) -> int:
    return max(0, 100 - sum(WEIGHTS.get(sev, 0) * n for sev, n in counts.items()))


def security_status(counts: dict) -> str:
    if counts.get("critical"):
        return "Critical"
    if counts.get("high"):
        return "At risk"
    if counts.get("medium") or counts.get("low"):
        return "Needs attention"
    return "Secure"


def resolve_repo_path(path_str: str) -> Path:
    base = Path(settings.REPOS_DIR).resolve()
    candidate = Path(path_str)
    if not candidate.is_absolute():
        candidate = base / candidate
    candidate = candidate.resolve()
    if not candidate.is_relative_to(base):
        raise ValueError("Repository must be inside the configured repositories folder")
    if not candidate.is_dir():
        raise ValueError("Repository folder does not exist")
    return candidate