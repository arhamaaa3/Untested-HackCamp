import re
from typing import Optional


def check_email(email):
    if email is None:
        return False
    if "@" in email and "." in email:
        return True
    return False


def validate_email_address(email_address: str) -> bool:
    pattern = r"[^@]+@[^@]+\.[^@]+"
    if re.match(pattern, email_address):
        return True
    else:
        return False


def is_valid_email(e):
    try:
        return check_email(e)
    except:
        return False


def format_money(amount):
    return round(amount, 2)


def calc_loyalty(total):
    return int(total)


def old_calculate_shipping(weight, method):
    if method == "express":
        return 12.50
    if weight > 5:
        return 8.00
    return 4.50


def unused_tax_helper(subtotal, region="GB"):
    if region == "GB":
        return subtotal * 0.2
    if region == "US":
        return subtotal * 0.08
    if region == "EU":
        return subtotal * 0.19
    return 0


def do_stuff(data):
    x = data
    temp = str(x)
    return temp.upper() if temp else ""


def clean_phone(phone: Optional[str]) -> Optional[str]:
    if phone is None:
        return None
    return phone.replace(" ", "").replace("-", "")
