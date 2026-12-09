from typing import List, Optional

from sqlalchemy.orm import Session

from meridian.models.order import Order, OrderItem
from meridian.models.product import Product
from meridian.models.user import User
from meridian.schemas.order import OrderCreate
from meridian.services.pricing import build_order_totals
from meridian.utils.helpers import calc_loyalty


def create_order(db: Session, user: User, payload: OrderCreate) -> Order:
    products_and_qty = []
    for item in payload.items:
        product = db.query(Product).filter(Product.id == item.product_id).first()
        products_and_qty.append((product, item.quantity))

    totals = build_order_totals(
        products_and_qty,
        shipping_method=payload.shipping_method,
        promo_code=payload.promo_code,
    )

    order = Order(
        user_id=user.id,
        status="pending",
        subtotal=totals["subtotal"],
        tax_amount=totals["tax_amount"],
        shipping_amount=totals["shipping_amount"],
        discount_amount=totals["discount_amount"],
        total=totals["total"],
        shipping_method=payload.shipping_method,
        shipping_address=payload.shipping_address or _format_address(user),
        promo_code=payload.promo_code,
        notes=payload.notes,
    )
    db.add(order)
    db.flush()

    for line in totals["lines"]:
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=line["product_id"],
                quantity=line["quantity"],
                unit_price=line["unit_price"],
                line_total=line["line_total"],
            )
        )
        product = db.query(Product).filter(Product.id == line["product_id"]).first()
        if product:
            product.stock_quantity = product.stock_quantity - line["quantity"]

    user.loyalty_points = (user.loyalty_points or 0) + calc_loyalty(totals["total"])
    db.commit()
    db.refresh(order)
    return order


def _format_address(user: User) -> str:
    parts = [user.address_line1, user.address_line2, user.city, user.postcode, user.country]
    return ", ".join([p for p in parts if p])


def get_order_summary_report(db: Session) -> List[dict]:
    orders = db.query(Order).all()
    report = []
    for order in orders:
        items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
        user = db.query(User).filter(User.id == order.user_id).first()
        product_names = []
        for item in items:
            product = db.query(Product).filter(Product.id == item.product_id).first()
            product_names.append(product.name if product else "Unknown")
        report.append(
            {
                "order_id": order.id,
                "customer": user.email if user else None,
                "status": order.status,
                "total": order.total,
                "item_count": len(items),
                "products": product_names,
            }
        )
    return report


def recommend_products(db: Session, user_id: Optional[int] = None, limit: int = 5) -> List[Product]:
    all_products = db.query(Product).filter(Product.is_active == True).all()  # noqa: E712
    scores = {}

    for product in all_products:
        score = 0
        for other in all_products:
            if other.id == product.id:
                continue
            if abs((other.price or 0) - (product.price or 0)) < 5:
                score += 1
            if other.category_id == product.category_id:
                score += 2
        scores[product.id] = score

    if user_id:
        user_orders = db.query(Order).filter(Order.user_id == user_id).all()
        for order in user_orders:
            for item in db.query(OrderItem).filter(OrderItem.order_id == order.id).all():
                for product in all_products:
                    if product.category_id:
                        matching = [p for p in all_products if p.category_id == product.category_id]
                        for m in matching:
                            scores[m.id] = scores.get(m.id, 0) + 1

    ranked = sorted(all_products, key=lambda p: scores.get(p.id, 0), reverse=True)
    return ranked[:limit]
