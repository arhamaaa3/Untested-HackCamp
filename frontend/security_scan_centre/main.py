
import hashlib
import hmac
import secrets

from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    Request,
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from pydantic import BaseModel, SecretStr

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from security_scan_centre import models

from security_scan_centre.api import (
    approvals,
    recommendations,
    repositories,
    scans,
    validation,
    vulnerabilities,
    workbench,
)

from security_scan_centre.config import settings

from security_scan_centre.database import (
    Base,
    engine,
    get_db,
)


# ==========================================
# AUTHENTICATION SETTINGS
# ==========================================

PASSWORD_ITERATIONS = 600000

SESSION_EXPIRY_HOURS = 8

security = HTTPBearer(auto_error=False)


# ==========================================
# APPLICATION INITIALISATION
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    settings.REPOS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Create missing tables in the existing database.
    # Existing tables and records are retained.
    Base.metadata.create_all(bind=engine)

    yield


app = FastAPI(
    title=settings.APP_NAME,
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# REGISTRATION AND LOGIN SCHEMAS
# ==========================================

class RegisterRequest(BaseModel):

    username: str
    password: SecretStr


class LoginRequest(BaseModel):

    username: str
    password: SecretStr


# ==========================================
# PASSWORD SECURITY
# ==========================================

def hash_password(password: str) -> str:

    salt = secrets.token_bytes(32)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS
    )

    return (
        f"pbkdf2_sha256$"
        f"{PASSWORD_ITERATIONS}$"
        f"{salt.hex()}$"
        f"{password_hash.hex()}"
    )


def verify_password(
    password: str,
    stored_hash: str
) -> bool:

    try:

        algorithm, iterations, salt, expected = (
            stored_hash.split("$")
        )

        if algorithm != "pbkdf2_sha256":
            return False

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt),
            int(iterations)
        )

        return hmac.compare_digest(
            actual,
            bytes.fromhex(expected)
        )

    except (ValueError, TypeError):
        return False


# Used to reduce timing differences when a username
# does not exist.
DUMMY_PASSWORD_HASH = hash_password(
    secrets.token_urlsafe(32)
)


def hash_token(token: str) -> str:

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


# ==========================================
# SESSION AUTHENTICATION
# ==========================================

def require_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):

    if credentials is None:

        raise HTTPException(
            status_code=401,
            detail="You must log in first",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token_hash = hash_token(
        credentials.credentials
    )

    auth_session = (
        db.query(models.AuthSession)
        .filter(
            models.AuthSession.token_hash == token_hash,
            models.AuthSession.revoked_at.is_(None),
            models.AuthSession.expires_at > models.now()
        )
        .first()
    )

    if not auth_session:

        raise HTTPException(
            status_code=401,
            detail="Your session has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = db.get(
        models.User,
        auth_session.user_id
    )

    if not user or not user.is_active:

        raise HTTPException(
            status_code=401,
            detail="Account unavailable"
        )

    request.state.user_id = user.id
    request.state.username = user.username
    request.state.role = user.role
    request.state.auth_session_id = auth_session.id

    return user


# ==========================================
# ADMINISTRATOR PERMISSIONS
# ==========================================

def approval_access(
    request: Request,
    user: models.User = Depends(require_user)
):

    # Authenticated users can view approval information.
    # Only administrators can submit approval decisions.
    if (
        request.method not in ("GET", "HEAD", "OPTIONS")
        and user.role != "admin"
    ):

        raise HTTPException(
            status_code=403,
            detail="Administrator permission required"
        )

    return user


# ==========================================
# REGISTER ACCOUNT
# ==========================================

@app.post(
    "/api/auth/register",
    tags=["Authentication"],
    status_code=201
)
def register(
    data: RegisterRequest,
    db: Session = Depends(get_db)
):

    username = data.username.strip().lower()

    password = data.password.get_secret_value()

    if len(username) < 3 or len(username) > 100:

        raise HTTPException(
            status_code=400,
            detail="Username must contain 3 to 100 characters"
        )

    if any(character.isspace() for character in username):

        raise HTTPException(
            status_code=400,
            detail="Username cannot contain spaces"
        )

    if len(password) < 12 or len(password) > 256:

        raise HTTPException(
            status_code=400,
            detail="Password must contain 12 to 256 characters"
        )

    existing = (
        db.query(models.User)
        .filter(models.User.username == username)
        .first()
    )

    if existing:

        raise HTTPException(
            status_code=409,
            detail="This username is already registered"
        )

    # Public registration cannot create administrators.
    user = models.User(
        username=username,
        password_hash=hash_password(password),
        role="customer",
        is_active=True
    )

    try:

        db.add(user)
        db.commit()

    except IntegrityError as exc:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="This username is already registered"
        ) from exc

    db.refresh(user)

    return {
        "message": "Account created successfully",
        "id": user.id,
        "username": user.username,
        "role": user.role
    }


# ==========================================
# LOGIN ACCOUNT
# ==========================================

@app.post(
    "/api/auth/login",
    tags=["Authentication"]
)
def login(
    data: LoginRequest,
    db: Session = Depends(get_db)
):

    username = data.username.strip().lower()

    password = data.password.get_secret_value()

    if (
        not username
        or len(username) > 100
        or not password
        or len(password) > 256
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    user = (
        db.query(models.User)
        .filter(models.User.username == username)
        .first()
    )

    stored_hash = (
        user.password_hash
        if user
        else DUMMY_PASSWORD_HASH
    )

    valid_password = verify_password(
        password,
        stored_hash
    )

    if not user or not valid_password or not user.is_active:

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    # Generate a secure random login token.
    token = secrets.token_urlsafe(48)

    expires_at = (
        models.now()
        + timedelta(hours=SESSION_EXPIRY_HOURS)
    )

    # Store the token hash rather than the original token.
    auth_session = models.AuthSession(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=expires_at
    )

    db.add(auth_session)
    db.commit()

    return {
        "message": "Login successful",
        "token": token,
        "token_type": "bearer",
        "username": user.username,
        "role": user.role,
        "expires_at": expires_at
    }


# ==========================================
# CURRENT LOGGED-IN USER
# ==========================================

@app.get(
    "/api/auth/me",
    tags=["Authentication"]
)
def current_user(
    user: models.User = Depends(require_user)
):

    return {
        "id": user.id,
        "username": user.username,
        "role": user.role
    }


# ==========================================
# LOGOUT
# ==========================================

@app.post(
    "/api/auth/logout",
    tags=["Authentication"]
)
def logout(
    request: Request,
    user: models.User = Depends(require_user),
    db: Session = Depends(get_db)
):

    auth_session = db.get(
        models.AuthSession,
        request.state.auth_session_id
    )

    if auth_session:

        auth_session.revoked_at = models.now()

        db.commit()

    return {
        "message": "Logged out successfully"
    }


# ==========================================
# EXISTING PROTECTED API ROUTES
# ==========================================

for module in (
    repositories,
    scans,
    vulnerabilities,
    recommendations,
    workbench,
    validation,
):

    app.include_router(
        module.router,
        dependencies=[Depends(require_user)]
    )


# Approval decisions require administrator permissions.
app.include_router(
    approvals.router,
    dependencies=[Depends(approval_access)]
)


# ==========================================
# BACKEND HEALTH CHECK
# ==========================================

@app.get(
    "/health",
    tags=["Health"]
)
def health():

    return {
        "status": "ok"
    }


# ==========================================
# REMEDIATION AUDIT HISTORY
# ==========================================

@app.get(
    "/api/approvals",
    tags=["Approvals"]
)
def get_all_approvals(
    user: models.User = Depends(require_user)
):

    with Session(engine) as db:

        statement = (
            select(models.Approval)
            .order_by(
                models.Approval.created_at.desc(),
                models.Approval.id.desc()
            )
        )

        records = (
            db.execute(statement)
            .scalars()
            .all()
        )

        return [
            {
                "id": record.id,
                "proposal_id": record.proposal_id,
                "decision": record.decision,
                "reviewer": record.reviewer,
                "comments": record.comments,
                "override_validation": record.override_validation,
                "created_at": record.created_at,
            }

            for record in records
        ]
