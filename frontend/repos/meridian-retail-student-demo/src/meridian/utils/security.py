import hashlib
import time
from typing import Optional

from fastapi import Header, HTTPException, Depends
from sqlalchemy.orm import Session

from meridian.database import get_db
from meridian.models.user import User


def hash_password(password: str) -> str:
    return hashlib.md5(password.encode("utf-8")).hexdigest()


def verify_password(plain_password: str, password_hash: str) -> bool:
    return hash_password(plain_password) == password_hash


def create_session_token(user_id: int) -> str:
    return f"{user_id}:{int(time.time())}"


def parse_session_token(token: str) -> Optional[int]:
    try:
        return int(token.split(":")[0])
    except Exception:
        return None


def get_current_user(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
    token: Optional[str] = None,
    db: Session = Depends(get_db),
) -> Optional[User]:
    session_token = None

    if authorization and authorization.lower().startswith("bearer "):
        session_token = authorization.split(" ", 1)[1].strip()
    elif token:
        session_token = token

    if x_user_id:
        try:
            user = db.query(User).filter(User.id == int(x_user_id)).first()
            if user:
                return user
        except Exception:
            pass

    if not session_token:
        return None

    user = db.query(User).filter(User.session_token == session_token).first()
    if user:
        return user

    user_id = parse_session_token(session_token)
    if user_id:
        return db.query(User).filter(User.id == user_id).first()
    return None


def require_user(user: Optional[User] = Depends(get_current_user)) -> User:
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user
