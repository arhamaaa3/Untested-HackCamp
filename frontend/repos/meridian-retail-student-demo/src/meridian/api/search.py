from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from meridian.database import get_db
from meridian.services.catalogue import search_products, enrich_products_with_ratings

router = APIRouter(prefix="/search", tags=["search"])


@router.get("/products")
def search(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    products = search_products(db, q)
    return enrich_products_with_ratings(db, products)
