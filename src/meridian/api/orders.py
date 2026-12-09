from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from meridian.database import get_db
from meridian.models.order import Order
from meridian.models.user import User
from meridian.schemas.order import OrderCreate, OrderOut, OrderStatusUpdate
from meridian.services.orders import create_order, get_order_summary_report
from meridian.utils.security import get_current_user, require_user

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("/", response_model=OrderOut)
def place_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Order must contain items")
    order = create_order(db, current_user, payload)
    return db.query(Order).filter(Order.id == order.id).first()


@router.get("/", response_model=List[OrderOut])
def list_my_orders(db: Session = Depends(get_db), current_user: User = Depends(require_user)):
    return (
        db.query(Order)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )


@router.get("/reports/summary")
def order_summary(db: Session = Depends(get_db)):
    return get_order_summary_report(db)


@router.get("/user/{user_id}", response_model=List[OrderOut])
def get_orders_for_user(user_id: int, db: Session = Depends(get_db)):
    return db.query(Order).filter(Order.user_id == user_id).all()


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.patch("/{order_id}/status", response_model=OrderOut)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    order.status = payload.status
    db.commit()
    db.refresh(order)
    return order


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status != "cancelled":
        current_user.loyalty_points = (current_user.loyalty_points or 0) - int(order.total)
        order.status = "cancelled"
        db.commit()
    return {"ok": True, "order_id": order_id, "status": order.status}
