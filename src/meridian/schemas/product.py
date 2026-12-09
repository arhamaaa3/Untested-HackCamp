from typing import Optional
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: Optional[str] = None


class ProductCreate(BaseModel):
    sku: str
    name: str
    description: Optional[str] = None
    price: float
    cost_price: Optional[float] = None
    stock_quantity: int = 0
    category_id: Optional[int] = None
    discount_percent: float = 0.0
    weight_kg: float = 0.5


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    stock_quantity: Optional[int] = None
    discount_percent: Optional[float] = None
    is_active: Optional[bool] = None
    category_id: Optional[int] = None


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    description: Optional[str] = None
    price: float
    cost_price: Optional[float] = None
    stock_quantity: int
    category_id: Optional[int] = None
    is_active: bool
    image_path: Optional[str] = None
    discount_percent: float
    weight_kg: float
    created_at: Optional[datetime] = None
