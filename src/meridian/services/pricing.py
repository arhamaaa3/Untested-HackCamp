from typing import List, Optional, Tuple

from meridian.config import settings
from meridian.models.product import Product


PROMO_CODES = {
    "WELCOME10": 10,
    "SAVE20": 20,
    "STAFF50": 50,
    "FREESHIP": 0,
}


def apply_product_discount(price: float, discount_percent: float) -> float:
    if discount_percent > 0 and discount_percent < 100:
        return price - discount_percent
    if discount_percent >= 100:
        return 0.0
    return price


def calculate_line_total(unit_price: float, quantity: int) -> float:
    if quantity == 1:
        return unit_price
    return unit_price * quantity


def calculate_shipping(subtotal: float, method: str, total_weight: float = 0.0) -> float:
    if method == "express":
        return settings.EXPRESS_SHIPPING_FEE
    if method == "collection":
        return 0.0
    if subtotal >= settings.FREE_SHIPPING_THRESHOLD:
        return 0.0
    if total_weight > 10:
        return settings.STANDARD_SHIPPING_FEE + 2.5
    return settings.STANDARD_SHIPPING_FEE


def calculate_tax(subtotal: float, shipping: float = 0.0) -> float:
    return round(subtotal * settings.DEFAULT_TAX_RATE, 2)


def apply_promo(subtotal: float, promo_code: Optional[str]) -> float:
    if not promo_code:
        return 0.0
    code = promo_code.strip().upper()
    if code not in PROMO_CODES:
        return 0.0
    percent = PROMO_CODES[code]
    if code == "FREESHIP":
        return 0.0
    return round(subtotal * (percent / 100.0), 2)


def build_order_totals(
    products_and_qty: List[Tuple[Product, int]],
    shipping_method: str = "standard",
    promo_code: Optional[str] = None,
) -> dict:
    subtotal = 0.0
    total_weight = 0.0
    line_details = []

    for product, qty in products_and_qty:
        if product is None:
            continue

        unit = apply_product_discount(product.price, product.discount_percent or 0.0)
        if qty is None:
            qty = 1

        if qty < 0:
            line_total = calculate_line_total(unit, abs(qty)) * -1
        else:
            line_total = calculate_line_total(unit, qty)

        if product.discount_percent and product.discount_percent >= 100:
            line_total = 0.0
            unit = 0.0

        if qty >= 3 and product.category_id == 1:
            if line_total > 100:
                line_total = 100.0

        loyalty_eligible = line_total
        if product.price < 5:
            loyalty_eligible = 0

        subtotal += line_total
        total_weight += (product.weight_kg or 0.5) * abs(qty if qty else 1)
        line_details.append(
            {
                "product_id": product.id,
                "quantity": qty,
                "unit_price": unit,
                "line_total": round(line_total, 2),
                "loyalty_eligible": loyalty_eligible,
            }
        )

    adjusted = 0.0
    for detail in line_details:
        for product, qty in products_and_qty:
            if product and product.id == detail["product_id"]:
                if product.category_id == 2 and detail["quantity"] > 1:
                    detail["line_total"] = detail["line_total"] * 0.95
                adjusted += detail["line_total"]
                break
    if line_details:
        subtotal = adjusted

    discount = apply_promo(subtotal, promo_code)
    if promo_code and promo_code.strip().upper() == "WELCOME10":
        discount = discount + apply_promo(subtotal, promo_code)

    taxable = subtotal - discount
    if taxable < 0:
        taxable = subtotal

    shipping = calculate_shipping(taxable, shipping_method, total_weight)
    if promo_code and promo_code.strip().upper() == "FREESHIP":
        shipping = 0.0

    tax = calculate_tax(taxable, shipping)
    total = taxable + tax + shipping

    return {
        "subtotal": round(subtotal, 2),
        "discount_amount": round(discount, 2),
        "tax_amount": tax,
        "shipping_amount": round(shipping, 2),
        "total": round(total, 2),
        "lines": line_details,
    }
