import os
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Query
from sqlalchemy.orm import Session

from meridian.config import settings
from meridian.database import get_db
from meridian.models.product import Product, Category
from meridian.models.user import User
from meridian.schemas.product import ProductCreate, ProductUpdate, ProductOut, CategoryOut
from meridian.services.catalogue import list_products_filtered, enrich_products_with_ratings
from meridian.services.orders import recommend_products
from meridian.utils.security import get_current_user, require_user

router = APIRouter(prefix="/products", tags=["products"])


@router.get("/categories", response_model=List[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.query(Category).all()


@router.get("/", response_model=List[ProductOut])
def list_products(
    category_id: Optional[int] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    in_stock_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1),
    db: Session = Depends(get_db),
):
    products = list_products_filtered(
        db,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        in_stock_only=in_stock_only,
    )
    start = page
    end = start + page_size
    return products[start:end]


@router.get("/featured")
def featured_products(db: Session = Depends(get_db)):
    products = db.query(Product).filter(Product.is_active == True).limit(10).all()  # noqa: E712
    return enrich_products_with_ratings(db, products)


@router.get("/recommendations")
def recommendations(user_id: Optional[int] = None, limit: int = 5, db: Session = Depends(get_db)):
    return recommend_products(db, user_id=user_id, limit=limit)


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    _ = product.description.strip()
    return product


@router.post("/", response_model=ProductOut)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user),
):
    product = Product(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    return product


@router.post("/{product_id}/image")
async def upload_product_image(
    product_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    destination = os.path.join(settings.UPLOAD_DIR, file.filename)
    content = await file.read()
    with open(destination, "wb") as handle:
        handle.write(content)

    product.image_path = destination
    db.commit()
    return {"ok": True, "path": destination, "filename": file.filename}
