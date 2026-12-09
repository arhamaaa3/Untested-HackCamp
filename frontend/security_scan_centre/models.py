
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)

from security_scan_centre.database import Base


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ==========================================
# USER ACCOUNTS
# ==========================================

class User(Base):
    __tablename__ = "users"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    username = Column(
        String(100),
        nullable=False,
        unique=True,
        index=True
    )

    password_hash = Column(
        String(512),
        nullable=False
    )

    role = Column(
        String(20),
        nullable=False,
        default="customer"
    )

    is_active = Column(
        Boolean,
        nullable=False,
        default=True
    )

    created_at = Column(
        DateTime,
        default=now
    )


# ==========================================
# LOGIN SESSIONS
# ==========================================

class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    token_hash = Column(
        String(64),
        nullable=False,
        unique=True,
        index=True
    )

    created_at = Column(
        DateTime,
        default=now,
        nullable=False
    )

    expires_at = Column(
        DateTime,
        nullable=False
    )

    revoked_at = Column(
        DateTime,
        nullable=True
    )


# ==========================================
# REPOSITORIES
# ==========================================

class Repository(Base):
    __tablename__ = "repositories"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(
        String(100),
        nullable=False,
        unique=True
    )

    path = Column(String, nullable=False)

    health_score = Column(Integer, default=100)

    status = Column(String(30), default="Not scanned")

    last_scan_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=now)


# ==========================================
# SCANS
# ==========================================

class Scan(Base):
    __tablename__ = "scans"

    id = Column(Integer, primary_key=True, index=True)

    repository_id = Column(
        Integer,
        ForeignKey("repositories.id"),
        nullable=False,
        index=True
    )

    scan_type = Column(String(20), default="full")

    status = Column(String(20), default="Queued")

    progress = Column(Integer, default=0)

    issues_found = Column(Integer, default=0)

    error = Column(Text, nullable=True)

    started_at = Column(DateTime, default=now)

    finished_at = Column(DateTime, nullable=True)


# ==========================================
# VULNERABILITIES
# ==========================================

class Vulnerability(Base):
    __tablename__ = "vulnerabilities"

    id = Column(Integer, primary_key=True, index=True)

    repository_id = Column(
        Integer,
        ForeignKey("repositories.id"),
        nullable=False,
        index=True
    )

    scan_id = Column(
        Integer,
        ForeignKey("scans.id"),
        nullable=True
    )

    snyk_id = Column(String, nullable=True)

    source = Column(
        String(20),
        default="snyk_code"
    )

    title = Column(String(500), nullable=False)

    severity = Column(String(20), nullable=False)

    description = Column(Text, nullable=True)

    file_path = Column(String, nullable=True)

    line_number = Column(Integer, nullable=True)

    package = Column(String, nullable=True)

    current_version = Column(String, nullable=True)

    fixed_in = Column(String, nullable=True)

    cwe = Column(String, nullable=True)

    owasp_category = Column(String, nullable=True)

    # open -> in_review -> validated ->
    # approved -> resolved (or wont_fix)

    status = Column(String(20), default="open")

    created_at = Column(DateTime, default=now)

    resolved_at = Column(DateTime, nullable=True)


# ==========================================
# AI RECOMMENDATIONS
# ==========================================

class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)

    vulnerability_id = Column(
        Integer,
        ForeignKey("vulnerabilities.id"),
        nullable=False,
        index=True
    )

    model_used = Column(String(100), nullable=True)

    prompt_inputs = Column(JSON, nullable=False)

    payload = Column(JSON, nullable=False)

    status = Column(String(20), default="pending")

    created_at = Column(DateTime, default=now)


# ==========================================
# WORKBENCH PROPOSALS
# ==========================================

class Proposal(Base):
    __tablename__ = "proposals"

    id = Column(Integer, primary_key=True, index=True)

    recommendation_id = Column(
        Integer,
        ForeignKey("recommendations.id"),
        nullable=False,
        index=True
    )

    fix_index = Column(Integer, default=0)

    status = Column(
        String(20),
        default="Pending review"
    )

    file_path = Column(String, nullable=False)

    original_code = Column(Text, nullable=False)

    proposed_code = Column(Text, nullable=False)

    diff = Column(Text, nullable=False)

    created_at = Column(DateTime, default=now)


# ==========================================
# VALIDATION
# ==========================================

class ValidationRun(Base):
    __tablename__ = "validation_runs"

    id = Column(Integer, primary_key=True, index=True)

    proposal_id = Column(
        Integer,
        ForeignKey("proposals.id"),
        nullable=False,
        index=True
    )

    overall = Column(String(20), nullable=False)

    checks = Column(JSON, nullable=False)

    created_at = Column(DateTime, default=now)


# ==========================================
# APPROVALS
# ==========================================

class Approval(Base):
    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, index=True)

    proposal_id = Column(
        Integer,
        ForeignKey("proposals.id"),
        nullable=False,
        index=True
    )

    decision = Column(String(10), nullable=False)

    reviewer = Column(String(100), nullable=False)

    comments = Column(Text, default="")

    override_validation = Column(
        Boolean,
        default=False
    )

    created_at = Column(DateTime, default=now)
