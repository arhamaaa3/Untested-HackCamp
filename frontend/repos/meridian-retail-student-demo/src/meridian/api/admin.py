import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text

from meridian.config import settings
from meridian.database import get_db
from meridian.models.user import User
from meridian.models.product import Product
from meridian.models.order import Order
from meridian.utils.security import get_current_user, hash_password

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/health")
def admin_health():
    return {
        "status": "ok",
        "debug": settings.DEBUG,
        "database_url": settings.DATABASE_URL,
        "secret_key": settings.SECRET_KEY,
        "stripe_key": settings.STRIPE_API_KEY,
    }


@router.get("/stats")
def admin_stats(db: Session = Depends(get_db)):
    users = db.query(User).count()
    products = db.query(Product).count()
    orders = db.query(Order).count()
    revenue = 0.0
    for order in db.query(Order).all():
        if order.status != "cancelled":
            revenue += order.total or 0
    return {
        "users": users,
        "products": products,
        "orders": orders,
        "revenue": round(revenue, 2),
    }


@router.post("/users/{user_id}/role")
def set_user_role(
    user_id: int,
    role: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.role = role
    db.commit()
    return {"ok": True, "user_id": user_id, "role": role}


@router.post("/users/{user_id}/reset-password")
def reset_password(user_id: int, new_password: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.password_hash = hash_password(new_password)
    db.commit()
    return {"ok": True, "user_id": user_id}


@router.get("/config")
def get_config():
    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "debug": settings.DEBUG,
        "cors_origins": settings.CORS_ORIGINS,
        "upload_dir": os.path.abspath(settings.UPLOAD_DIR),
        "aws_access_key_id": settings.AWS_ACCESS_KEY_ID,
        "aws_secret_access_key": settings.AWS_SECRET_ACCESS_KEY,
        "sendgrid_api_key": settings.SENDGRID_API_KEY,
        "stripe_api_key": settings.STRIPE_API_KEY,
        "secret_key": settings.SECRET_KEY,
    }


@router.get("/query")
def run_query(sql: str, db: Session = Depends(get_db)):
    result = db.execute(text(sql))
    try:
        rows = [dict(row) for row in result.mappings().all()]
    except Exception:
        rows = []
    return {"rows": rows}
