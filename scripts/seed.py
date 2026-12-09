from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from meridian.models.user import User
from meridian.models.product import Product, Category
from meridian.models.order import Order, OrderItem
from meridian.models.review import Review
from meridian.utils.security import hash_password, create_session_token


def seed_if_empty(db: Session) -> None:
    if db.query(User).count() > 0:
        return
    seed(db)


def seed(db: Session) -> None:
    categories = [
        Category(name="Home & Living", description="Furniture and home accessories"),
        Category(name="Electronics", description="Consumer electronics and accessories"),
        Category(name="Outdoor", description="Garden and outdoor equipment"),
        Category(name="Office", description="Desk and workplace supplies"),
    ]
    db.add_all(categories)
    db.flush()

    products = [
        Product(sku="HL-1001", name="Oak Desk Lamp", description="Warm LED desk lamp with adjustable arm.", price=34.99, cost_price=18.00, stock_quantity=40, category_id=categories[0].id),
        Product(sku="HL-1002", name="Linen Cushion Set", description=None, price=24.50, cost_price=10.00, stock_quantity=75, category_id=categories[0].id, discount_percent=5),
        Product(sku="EL-2001", name="Wireless Earbuds", description="Bluetooth 5 earbuds with charging case.", price=59.99, cost_price=28.00, stock_quantity=120, category_id=categories[1].id, discount_percent=10),
        Product(sku="EL-2002", name="USB-C Hub", description="7-in-1 hub for laptops.", price=39.99, cost_price=16.50, stock_quantity=0, category_id=categories[1].id),
        Product(sku="OD-3001", name="Camping Lantern", description="Rechargeable lantern, 500 lumen.", price=29.00, cost_price=12.00, stock_quantity=55, category_id=categories[2].id),
        Product(sku="OD-3002", name="Picnic Blanket", description="Waterproof picnic blanket for four.", price=19.99, cost_price=7.50, stock_quantity=90, category_id=categories[2].id, discount_percent=15),
        Product(sku="OF-4001", name="Notebook Bundle", description="Pack of three A5 notebooks.", price=12.99, cost_price=4.00, stock_quantity=200, category_id=categories[3].id),
        Product(sku="OF-4002", name="Ergonomic Mouse", description="Vertical wireless mouse.", price=44.00, cost_price=20.00, stock_quantity=33, category_id=categories[3].id),
        Product(sku="HL-1003", name="Clearance Throw", description="End-of-line woven throw.", price=15.00, cost_price=6.00, stock_quantity=8, category_id=categories[0].id, discount_percent=100),
        Product(sku="EL-2003", name="Portable Charger", description="10,000 mAh power bank.", price=22.50, cost_price=9.00, stock_quantity=64, category_id=categories[1].id),
    ]
    db.add_all(products)
    db.flush()

    admin = User(
        email="admin@meridian.example",
        username="admin",
        full_name="Alex Admin",
        password_hash=hash_password("admin123"),
        role="admin",
        phone="01610000001",
        address_line1="1 Meridian Way",
        city="Manchester",
        postcode="M1 1AA",
        country="GB",
        session_token=create_session_token(1),
        last_login=datetime.utcnow(),
    )
    alice = User(
        email="alice@example.com",
        username="alice",
        full_name="Alice Carter",
        password_hash=hash_password("password"),
        role="customer",
        phone="07700900001",
        address_line1="14 Brook Street",
        city="Salford",
        postcode="M5 4WT",
        country="GB",
        loyalty_points=120,
        session_token=create_session_token(2),
    )
    bob = User(
        email="bob@example.com",
        username="bob",
        full_name="Bob Nguyen",
        password_hash=hash_password("bobpass"),
        role="customer",
        phone="07700900002",
        address_line1="22 Quay Road",
        city="Manchester",
        postcode="M3 4AE",
        country="GB",
        loyalty_points=40,
        session_token=create_session_token(3),
    )
    db.add_all([admin, alice, bob])
    db.flush()

    order = Order(
        user_id=alice.id,
        status="shipped",
        subtotal=94.98,
        tax_amount=18.99,
        shipping_amount=0.0,
        discount_amount=0.0,
        total=113.97,
        shipping_method="standard",
        shipping_address="14 Brook Street, Salford, M5 4WT, GB",
        created_at=datetime.utcnow() - timedelta(days=5),
    )
    db.add(order)
    db.flush()
    db.add_all(
        [
            OrderItem(order_id=order.id, product_id=products[0].id, quantity=1, unit_price=34.99, line_total=34.99),
            OrderItem(order_id=order.id, product_id=products[2].id, quantity=1, unit_price=59.99, line_total=59.99),
        ]
    )

    bob_order = Order(
        user_id=bob.id,
        status="pending",
        subtotal=19.99,
        tax_amount=3.99,
        shipping_amount=3.99,
        discount_amount=0.0,
        total=27.97,
        shipping_method="standard",
        shipping_address="22 Quay Road, Manchester, M3 4AE, GB",
    )
    db.add(bob_order)
    db.flush()
    db.add(
        OrderItem(order_id=bob_order.id, product_id=products[5].id, quantity=1, unit_price=19.99, line_total=19.99)
    )

    db.add_all(
        [
            Review(product_id=products[0].id, user_id=alice.id, rating=5, title="Great lamp", body="Really pleased with the build quality."),
            Review(product_id=products[2].id, user_id=bob.id, rating=4, title="Good sound", body="Battery lasts all day."),
            Review(product_id=products[2].id, user_id=alice.id, rating=3, title="Average", body="Case feels cheap."),
        ]
    )
    db.commit()


if __name__ == "__main__":
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    sys.path.insert(0, str(root))

    from meridian.database import SessionLocal, Base, engine

    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        seed(session)
        print("Seeded Meridian Retail demo data.")
    finally:
        session.close()
