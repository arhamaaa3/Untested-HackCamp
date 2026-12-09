from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from meridian.database import get_db
from meridian.models.user import User
from meridian.schemas.user import UserCreate, UserLogin, UserOut, TokenResponse
from meridian.utils.helpers import check_email
from meridian.utils.security import hash_password, verify_password, create_session_token, parse_session_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    if not check_email(payload.email):
        raise HTTPException(status_code=400, detail="Invalid email")

    existing = (
        db.query(User)
        .filter((User.email == payload.email) | (User.username == payload.username))
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="User already exists")

    user = User(
        email=payload.email,
        username=payload.username,
        full_name=payload.full_name,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role="customer",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_session_token(user.id)
    user.session_token = token
    user.last_login = datetime.utcnow()
    db.commit()
    return TokenResponse(access_token=token, user_id=user.id, role=user.role)


@router.get("/me", response_model=UserOut)
def me(token: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.session_token == token).first()
    if not user:
        user_id = parse_session_token(token)
        if user_id:
            user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user
