import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

from flask import current_app

NAME_MIN, NAME_MAX = 2, 120
DESCRIPTION_MAX = 1000
IMAGE_URL_MAX = 2048
PRICE_MAX = Decimal("10000000")
STOCK_MAX = 1000000
OBJECT_ID_RE = re.compile(r"^[0-9a-fA-F]{24}$")


def clean_image_url(raw_url):
    """Validate an external image URL (http/https). Returns cleaned URL or None if empty."""
    url = str(raw_url or "").strip()
    if not url:
        return None
    if len(url) > IMAGE_URL_MAX:
        raise ValidationError({"image_url": f"Image URL must be at most {IMAGE_URL_MAX} characters."})
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationError({"image_url": "Enter a valid image URL starting with http:// or https://."})
    return url


class ValidationError(Exception):
    def __init__(self, errors):
        super().__init__("Validation failed")
        self.errors = errors


def is_valid_object_id(value):
    return bool(OBJECT_ID_RE.match(str(value)))


def _parse_price(raw, errors):
    try:
        price = Decimal(str(raw).strip())
    except (InvalidOperation, ValueError):
        errors["price"] = "Price must be a number."
        return None
    if not price.is_finite() or price <= 0 or price > PRICE_MAX:
        errors["price"] = f"Price must be greater than 0 and at most {PRICE_MAX}."
        return None
    if price.as_tuple().exponent < -2:
        errors["price"] = "Price can have at most 2 decimal places."
        return None
    return float(price.quantize(Decimal("0.01")))


def _parse_stock(raw, errors):
    try:
        stock = int(str(raw).strip())
    except ValueError:
        errors["stock"] = "Stock must be a whole number."
        return None
    if stock < 0 or stock > STOCK_MAX:
        errors["stock"] = f"Stock must be between 0 and {STOCK_MAX}."
        return None
    return stock


def clean_product_fields(form, partial=False):
    """Validate product form fields. With partial=True, only fields present in the form are checked."""
    errors = {}
    cleaned = {}

    def present(key):
        return key in form

    if not partial or present("name"):
        name = str(form.get("name", "")).strip()
        if not (NAME_MIN <= len(name) <= NAME_MAX):
            errors["name"] = f"Name must be {NAME_MIN}-{NAME_MAX} characters."
        else:
            cleaned["name"] = name

    if present("description") or not partial:
        description = str(form.get("description", "")).strip()
        if len(description) > DESCRIPTION_MAX:
            errors["description"] = f"Description must be at most {DESCRIPTION_MAX} characters."
        else:
            cleaned["description"] = description

    if not partial or present("category"):
        category = str(form.get("category", "")).strip()
        if category not in current_app.config["PRODUCT_CATEGORIES"]:
            errors["category"] = "Choose a valid category."
        else:
            cleaned["category"] = category

    if not partial or present("price"):
        price = _parse_price(form.get("price", ""), errors)
        if price is not None:
            cleaned["price"] = price

    if not partial or present("stock"):
        stock = _parse_stock(form.get("stock", ""), errors)
        if stock is not None:
            cleaned["stock"] = stock

    if errors:
        raise ValidationError(errors)
    return cleaned
