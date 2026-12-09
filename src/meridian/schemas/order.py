from typing import List, Optional
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int = 1


class OrderCreate(BaseModel):
    items: List[OrderItemCreate]
    shipping_method: str = "standard"
    shipping_address: Optional[str] = None
    promo_code: Optional[str] = None
    notes: Optional[str] = None


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    quantity: int
    unit_price: float
    line_total: float


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    status: str
    subtotal: float
    tax_amount: float
    shipping_amount: float
    discount_amount: float
    total: float
    shipping_method: str
    shipping_address: Optional[str] = None
    promo_code: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None
    items: List[OrderItemOut] = []


class OrderStatusUpdate(BaseModel):
    status: str
