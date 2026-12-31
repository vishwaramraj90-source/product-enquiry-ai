import json
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

from flask import current_app

NAME_MIN, NAME_MAX = 2, 120
DESCRIPTION_MAX = 1000
BRAND_MAX = 60
MODEL_MAX = 80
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


def get_allowed_categories(db=None):
    """Return default categories combined with custom admin-created categories from MongoDB."""
    allowed = list(current_app.config.get("PRODUCT_CATEGORIES", []))
    seen = {c.casefold() for c in allowed}
    target_db = db if db is not None else current_app.extensions.get("db")
    if target_db is not None:
        try:
            for doc in target_db.categories.find({}, {"name": 1}):
                name = str(doc.get("name") or "").strip()
                if name and name.casefold() not in seen:
                    allowed.append(name)
                    seen.add(name.casefold())
        except Exception:
            pass
    return allowed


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
        allowed_categories = get_allowed_categories()
        allowed_lookup = {c.casefold(): c for c in allowed_categories}
        canonical = allowed_lookup.get(category.casefold())
        if not canonical:
            errors["category"] = "Choose a valid category."
        else:
            cleaned["category"] = canonical

    if not partial or present("price"):
        price = _parse_price(form.get("price", ""), errors)
        if price is not None:
            cleaned["price"] = price

    if not partial or present("stock"):
        stock = _parse_stock(form.get("stock", ""), errors)
        if stock is not None:
            cleaned["stock"] = stock

    if present("brand"):
        brand = str(form.get("brand", "")).strip()
        if len(brand) > BRAND_MAX:
            errors["brand"] = f"Brand must be at most {BRAND_MAX} characters."
        else:
            cleaned["brand"] = brand

    if present("model_number"):
        model_number = str(form.get("model_number", "")).strip()
        if len(model_number) > MODEL_MAX:
            errors["model_number"] = f"Model number must be at most {MODEL_MAX} characters."
        else:
            cleaned["model_number"] = model_number

    if present("mrp") and str(form.get("mrp", "")).strip() != "":
        mrp = _parse_price(form.get("mrp", ""), {})
        if mrp is None:
            errors["mrp"] = "MRP must be a valid positive number."
        else:
            cleaned["mrp"] = mrp

    if present("rating") and str(form.get("rating", "")).strip() != "":
        try:
            rating = float(str(form.get("rating")).strip())
            if not (0 <= rating <= 5):
                raise ValueError
            cleaned["rating"] = round(rating, 1)
        except ValueError:
            errors["rating"] = "Rating must be between 0 and 5."

    if present("is_trending"):
        raw_trending = str(form.get("is_trending", "")).strip().lower()
        cleaned["is_trending"] = raw_trending in ("1", "true", "yes", "on")

    if present("specs"):
        raw_specs = form.get("specs", "")
        if isinstance(raw_specs, dict):
            cleaned["specs"] = {str(k)[:50]: str(v)[:200] for k, v in raw_specs.items() if str(k).strip()}
        elif str(raw_specs).strip():
            try:
                parsed = json.loads(str(raw_specs))
                if not isinstance(parsed, dict):
                    raise ValueError
                cleaned["specs"] = {str(k)[:50]: str(v)[:200] for k, v in parsed.items() if str(k).strip()}
            except ValueError:
                errors["specs"] = "Specifications must be valid JSON key-value pairs."
        else:
            cleaned["specs"] = {}

    if present("variants"):
        raw_variants = form.get("variants", "")
        if isinstance(raw_variants, list):
            cleaned["variants"] = [str(v).strip()[:60] for v in raw_variants if str(v).strip()]
        elif str(raw_variants).strip():
            try:
                parsed_v = json.loads(str(raw_variants))
                if isinstance(parsed_v, list):
                    cleaned["variants"] = [str(v).strip()[:60] for v in parsed_v if str(v).strip()]
                else:
                    raise ValueError
            except ValueError:
                cleaned["variants"] = [v.strip()[:60] for v in str(raw_variants).split(",") if v.strip()]
        else:
            cleaned["variants"] = []

    if errors:
        raise ValidationError(errors)
    return cleaned
