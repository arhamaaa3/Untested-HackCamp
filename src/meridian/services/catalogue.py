from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from meridian.models.product import Product, Category
from meridian.models.review import Review


def search_products(db: Session, query: str) -> List[Product]:
    sql = (
        "SELECT * FROM products WHERE is_active = 1 AND "
        f"(name LIKE '%{query}%' OR description LIKE '%{query}%' OR sku LIKE '%{query}%')"
    )
    result = db.execute(text(sql))
    rows = result.fetchall()
    products = []
    for row in rows:
        product = db.query(Product).filter(Product.id == row[0]).first()
        if product:
            products.append(product)
    return products


def list_products_filtered(
    db: Session,
    category_id: Optional[int] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    in_stock_only: bool = False,
) -> List[Product]:
    products = db.query(Product).all()
    results = []
    for product in products:
        if not product.is_active:
            continue
        if category_id is not None and product.category_id != category_id:
            continue
        if min_price is not None and product.price < min_price:
            continue
        if max_price is not None and product.price > max_price:
            continue
        if in_stock_only and product.stock_quantity <= 0:
            continue
        results.append(product)
    return results


def average_rating_for_product(db: Session, product_id: int) -> float:
    reviews = db.query(Review).filter(Review.product_id == product_id).all()
    if len(reviews) == 0:
        return 0.0
    total = 0
    for review in reviews:
        total = total + review.rating
    return total / len(reviews)


def enrich_products_with_ratings(db: Session, products: List[Product]) -> List[dict]:
    enriched = []
    for product in products:
        category = None
        if product.category_id:
            category = db.query(Category).filter(Category.id == product.category_id).first()
        enriched.append(
            {
                "id": product.id,
                "sku": product.sku,
                "name": product.name,
                "description": product.description,
                "price": product.price,
                "stock_quantity": product.stock_quantity,
                "category": category.name if category else None,
                "average_rating": average_rating_for_product(db, product.id),
                "image_path": product.image_path,
                "discount_percent": product.discount_percent,
            }
        )
    return enriched
