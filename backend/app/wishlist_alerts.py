import logging
import math
import re
import threading
import time
import uuid
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, g, jsonify, request

from .auth import admin_required, user_required
from .comparison import fetch_offers_by_product_ids
from .db import get_db
from .email_service import send_price_alert_email
from .notifications import create_notification, customer_recipient
from .platforms.base import offer_source_label
from .uploads import resolve_image_url
from .validation import is_valid_object_id

logger = logging.getLogger(__name__)

bp = Blueprint("wishlist_alerts", __name__)

_ALERT_MUTATION_LOCK = threading.Lock()
DUPLICATE_ALERT_MESSAGE = (
    "An active price alert already exists for this product, variant, and target price."
)


def _norm_variant(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").strip().lower())


def _canonical_alert_variant(variant_key, product_doc=None):
    """Return a canonical variant token for duplicate detection across legacy and explicit alerts."""
    norm = _norm_variant(variant_key)
    if norm:
        return norm
    # Legacy alerts or quick-alerts omit variant_key; on single-variant / Standard products
    # an omitted variant monitors the exact same offer as "Standard".
    if product_doc:
        variants = [
            _norm_variant(v)
            for v in (product_doc.get("variants") or [])
            if _norm_variant(v)
        ]
        if not variants or variants == ["standard"]:
            return "standard"
        default_var = _norm_variant(product_doc.get("default_variant"))
        if default_var == "standard" and len(variants) == 1:
            return "standard"
    return ""


def _find_duplicate_active_alert(
    db,
    user_id,
    product_id,
    variant_key,
    target_price,
    product_doc=None,
    exclude_alert_id=None,
):
    """Find an existing active alert for the same user, product, canonical variant, and target price."""
    target_norm = _canonical_alert_variant(variant_key, product_doc)
    target_val = round(float(target_price), 2)
    candidates = db.price_alerts.find({
        "user_id": user_id,
        "product_id": str(product_id),
        "status": "active",
    })
    for existing in candidates:
        if exclude_alert_id and existing.get("alert_id") == exclude_alert_id:
            continue
        try:
            existing_target = round(float(existing.get("target_price") or 0), 2)
        except (TypeError, ValueError):
            continue
        if existing_target != target_val:
            continue
        existing_norm = _canonical_alert_variant(existing.get("variant_key"), product_doc)
        if existing_norm == target_norm:
            return existing
    return None


def _offer_total_price(offer):
    price = round(float(offer.get("price") or 0.0), 2)
    delivery = round(max(0.0, float(offer.get("delivery_charge", 0.0) or 0.0)), 2)
    return round(price + delivery, 2)


def _lowest_offer_detail(product_doc, offers, variant_key=None):
    """Return dict describing the lowest accurate offer (including delivery charge) for product/variant."""
    filtered = offers
    if variant_key:
        target = _norm_variant(variant_key)
        filtered = [o for o in offers if _norm_variant(o.get("variant_key") or "Standard") == target]
    in_stock = [o for o in filtered if str(o.get("availability", "")).lower() == "in stock"]
    pool = in_stock or filtered
    if pool:
        best = min(pool, key=_offer_total_price)
        is_demo = bool(best.get("is_demo", False))
        source = str(best.get("source") or ("demo_adapter" if is_demo else "admin"))
        return {
            "total_price": _offer_total_price(best),
            "merchant_name": best.get("merchant_name"),
            "is_demo": is_demo,
            "source_label": best.get("source_label") or offer_source_label(source, is_demo),
        }
    if variant_key and offers:
        return None
    return {
        "total_price": round(float(product_doc.get("price") or 0), 2),
        "merchant_name": None,
        "is_demo": False,
        "source_label": "Catalog",
    }


def _lowest_offer_from_list(product_doc, offers, variant_key=None):
    detail = _lowest_offer_detail(product_doc, offers, variant_key=variant_key)
    if not detail:
        return None, None
    return detail["total_price"], detail["merchant_name"]


def _current_lowest_offer(db, product_doc, variant_key=None):
    pid = str(product_doc["_id"])
    offers = list(db.product_offers.find({"product_id": pid}))
    return _lowest_offer_from_list(product_doc, offers, variant_key=variant_key)


def _fetch_products_and_offers(db, product_ids):
    """Batch-load products and their offers for a collection of product ID strings."""
    valid_ids = list(dict.fromkeys(str(pid) for pid in product_ids if is_valid_object_id(pid)))
    if not valid_ids:
        return {}, {}
    products_by_id = {
        str(doc["_id"]): doc
        for doc in db.products.find({"_id": {"$in": [ObjectId(pid) for pid in valid_ids]}})
    }
    offers_by_product = fetch_offers_by_product_ids(db, list(products_by_id.keys()))
    return products_by_id, offers_by_product


def check_price_alerts(db, product_id=None):
    """Evaluate active price alerts and send non-duplicate notifications/emails when target price is reached."""
    query = {"status": "active"}
    if product_id:
        query["product_id"] = str(product_id)

    alerts = list(db.price_alerts.find(query))
    if not alerts:
        return 0

    products_by_id, offers_by_product = _fetch_products_and_offers(
        db, [a.get("product_id") for a in alerts]
    )

    candidates = []
    for alert in alerts:
        pid = alert.get("product_id")
        product = products_by_id.get(str(pid))
        if not product:
            continue
        variant_key = alert.get("variant_key") or None
        current_price, merchant_name = _lowest_offer_from_list(
            product,
            offers_by_product.get(str(pid), []),
            variant_key=variant_key,
        )
        target_price = float(alert.get("target_price") or 0)
        if current_price is None or current_price <= 0 or current_price > target_price:
            continue
        variant_suffix = f":{_norm_variant(variant_key)}" if variant_key else ""
        dedupe = f"alert:{alert['alert_id']}:{pid}{variant_suffix}:{current_price:.2f}"
        candidates.append((alert, product, current_price, target_price, merchant_name, dedupe))

    if not candidates:
        return 0

    existing_dedupes = {
        n["dedupe_key"]
        for n in db.notifications.find(
            {"dedupe_key": {"$in": [c[5] for c in candidates]}},
            {"dedupe_key": 1},
        )
    }
    user_ids = list({
        c[0].get("user_id")
        for c in candidates
        if c[0].get("user_id") and c[5] not in existing_dedupes
    })
    users_by_id = (
        {
            u["user_id"]: u
            for u in db.users.find({"user_id": {"$in": user_ids}}, {"user_id": 1, "email_alerts": 1})
        }
        if user_ids
        else {}
    )

    triggered_count = 0
    now = datetime.now(timezone.utc)

    for alert, product, current_price, target_price, merchant_name, dedupe in candidates:
        if dedupe in existing_dedupes:
            continue

        user_email = alert.get("user_email", "")
        user_name = alert.get("user_name", "")
        user_doc = users_by_id.get(alert.get("user_id")) if alert.get("user_id") else None

        merchant_suffix = f" on {merchant_name}" if merchant_name else ""
        if user_email:
            create_notification(
                db,
                recipient=customer_recipient(user_email),
                title=f"Target Price Reached: {product['name']}",
                message=(
                    f"{product['name']} dropped to ₹{current_price:,.2f}{merchant_suffix} "
                    f"(your target: ₹{target_price:,.2f})."
                ),
                notification_type="target_price_reached",
                related_enquiry_id=None,
                product_name=product["name"],
                dedupe_key=dedupe,
            )

        email_sent = False
        if user_email and (not user_doc or user_doc.get("email_alerts", True)):
            email_sent = bool(
                send_price_alert_email(
                    user_email,
                    user_name,
                    product["name"],
                    current_price,
                    target_price,
                    merchant_name=merchant_name,
                    alert_id=alert["alert_id"],
                )
            )

        db.price_alerts.update_one(
            {"alert_id": alert["alert_id"]},
            {
                "$set": {
                    "status": "triggered",
                    "last_triggered_price": current_price,
                    "triggered_at": now,
                    "email_sent": email_sent,
                    "updated_at": now,
                }
            },
        )
        existing_dedupes.add(dedupe)
        triggered_count += 1

    return triggered_count


def _serialize_alert(alert, product_doc=None, current_price=None, offer_detail=None):
    target_price = float(alert["target_price"])
    effective_price = (
        offer_detail["total_price"]
        if offer_detail is not None
        else (current_price if current_price is not None else (float(product_doc["price"]) if product_doc else None))
    )
    price_difference = (
        round(effective_price - target_price, 2)
        if effective_price is not None
        else None
    )
    target_reached = bool(effective_price is not None and 0 < effective_price <= target_price)
    return {
        "alert_id": alert["alert_id"],
        "product_id": alert["product_id"],
        "product_name": product_doc["name"] if product_doc else alert.get("product_name", ""),
        "product_image": resolve_image_url(product_doc) if product_doc else None,
        "variant_key": alert.get("variant_key") or None,
        "current_price": effective_price,
        "current_merchant": offer_detail.get("merchant_name") if offer_detail else None,
        "current_price_is_demo": bool(offer_detail.get("is_demo", False)) if offer_detail else False,
        "current_price_label": offer_detail.get("source_label") if offer_detail else None,
        "target_price": target_price,
        "price_difference": price_difference,
        "target_reached": target_reached,
        "status": alert.get("status", "active"),
        "last_triggered_price": alert.get("last_triggered_price"),
        "triggered_at": alert["triggered_at"].isoformat() if alert.get("triggered_at") else None,
        "created_at": alert["created_at"].isoformat() if alert.get("created_at") else None,
    }


# ---------- Wishlist Endpoints ----------

@bp.route("/api/wishlist", methods=["GET"])
@user_required
def list_wishlist():
    db = get_db()
    uid = g.user_claims["sub"]
    entries = list(db.wishlists.find({"user_id": uid}).sort("created_at", -1))
    products_by_id, offers_by_product = _fetch_products_and_offers(
        db, [entry.get("product_id") for entry in entries]
    )
    items = []
    for entry in entries:
        pid = entry["product_id"]
        p = products_by_id.get(pid)
        if not p:
            continue
        lowest, merchant = _lowest_offer_from_list(p, offers_by_product.get(pid, []))
        items.append({
            "product_id": pid,
            "name": p["name"],
            "brand": p.get("brand", ""),
            "category": p["category"],
            "price": float(p["price"]),
            "lowest_price": lowest,
            "best_merchant": merchant,
            "image_url": resolve_image_url(p),
            "added_at": entry["created_at"].isoformat() if entry.get("created_at") else None,
        })
    return jsonify({"items": items}), 200


@bp.route("/api/wishlist", methods=["POST"])
@user_required
def add_to_wishlist():
    data = request.get_json(silent=True) or {}
    product_id = str(data.get("product_id", "")).strip()
    if not is_valid_object_id(product_id):
        return jsonify({"error": "Invalid product id."}), 400

    db = get_db()
    product = db.products.find_one({"_id": ObjectId(product_id)})
    if not product:
        return jsonify({"error": "Product not found."}), 404

    uid = g.user_claims["sub"]
    now = datetime.now(timezone.utc)
    db.wishlists.update_one(
        {"user_id": uid, "product_id": product_id},
        {"$setOnInsert": {"user_id": uid, "product_id": product_id, "created_at": now}},
        upsert=True,
    )
    return jsonify({"message": "Added to wishlist.", "product_id": product_id}), 201


@bp.route("/api/wishlist/<product_id>", methods=["DELETE"])
@user_required
def remove_from_wishlist(product_id):
    uid = g.user_claims["sub"]
    result = get_db().wishlists.delete_one({"user_id": uid, "product_id": product_id})
    if result.deleted_count == 0:
        return jsonify({"error": "Wishlist item not found."}), 404
    return jsonify({"message": "Removed from wishlist."}), 200


# ---------- Price Alerts Endpoints ----------

@bp.route("/api/alerts", methods=["GET"])
@user_required
def list_alerts():
    db = get_db()
    uid = g.user_claims["sub"]
    alerts = list(db.price_alerts.find({"user_id": uid}).sort("created_at", -1))
    products_by_id, offers_by_product = _fetch_products_and_offers(
        db, [a.get("product_id") for a in alerts]
    )
    result = []
    for a in alerts:
        pid = a.get("product_id")
        p = products_by_id.get(pid)
        detail = _lowest_offer_detail(p, offers_by_product.get(pid, []), variant_key=a.get("variant_key")) if p else None
        result.append(_serialize_alert(a, p, offer_detail=detail))
    return jsonify({"alerts": result}), 200


@bp.route("/api/alerts", methods=["POST"])
@user_required
def create_alert():
    data = request.get_json(silent=True) or {}
    product_id = str(data.get("product_id", "")).strip()
    if not is_valid_object_id(product_id):
        return jsonify({"error": "Select a valid product."}), 400

    try:
        target_price = round(float(data.get("target_price")), 2)
        if not math.isfinite(target_price) or target_price <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Target price must be greater than 0."}), 400

    variant_key = str(data.get("variant_key", "")).strip() or None

    db = get_db()
    product = db.products.find_one({"_id": ObjectId(product_id)})
    if not product:
        return jsonify({"error": "Product not found."}), 404

    uid = g.user_claims["sub"]
    email = g.user_claims.get("email", "")
    name = g.user_claims.get("name") or g.user_claims.get("username") or "Shopper"
    now = datetime.now(timezone.utc)

    with _ALERT_MUTATION_LOCK:
        duplicate = _find_duplicate_active_alert(
            db,
            uid,
            product_id,
            variant_key,
            target_price,
            product_doc=product,
        )
        if duplicate:
            offers = list(db.product_offers.find({"product_id": product_id}))
            detail = _lowest_offer_detail(product, offers, variant_key=duplicate.get("variant_key"))
            return jsonify({
                "error": DUPLICATE_ALERT_MESSAGE,
                "duplicate": True,
                "alert": _serialize_alert(duplicate, product, offer_detail=detail),
            }), 409

        alert_doc = {
            "alert_id": uuid.uuid4().hex,
            "user_id": uid,
            "user_email": email,
            "user_name": name,
            "product_id": product_id,
            "product_name": product["name"],
            "target_price": target_price,
            "status": "active",
            "created_at": now,
            "updated_at": now,
        }
        if variant_key:
            alert_doc["variant_key"] = variant_key
        db.price_alerts.insert_one(alert_doc)

    # Check immediately in case current verified price already meets target
    check_price_alerts(db, product_id=product_id)
    refreshed = db.price_alerts.find_one({"alert_id": alert_doc["alert_id"]})
    offers = list(db.product_offers.find({"product_id": product_id}))
    detail = _lowest_offer_detail(product, offers, variant_key=variant_key)

    return jsonify({
        "message": "Price alert created.",
        "alert": _serialize_alert(refreshed, product, offer_detail=detail),
    }), 201


@bp.route("/api/alerts/<alert_id>", methods=["PATCH"])
@user_required
def update_alert(alert_id):
    db = get_db()
    uid = g.user_claims["sub"]
    alert = db.price_alerts.find_one({"alert_id": alert_id, "user_id": uid})
    if not alert:
        return jsonify({"error": "Price alert not found."}), 404

    data = request.get_json(silent=True) or {}
    updates = {}
    unsets = {}
    should_recalculate = False
    target_product = None

    if "product_id" in data:
        new_pid = str(data.get("product_id", "")).strip()
        if not is_valid_object_id(new_pid):
            return jsonify({"error": "Select a valid product."}), 400
        new_product = db.products.find_one({"_id": ObjectId(new_pid)})
        if not new_product:
            return jsonify({"error": "Product not found."}), 404
        if new_pid != str(alert.get("product_id")):
            updates["product_id"] = new_pid
            updates["product_name"] = new_product["name"]
            should_recalculate = True
            if "variant_key" not in data and alert.get("variant_key"):
                unsets["variant_key"] = ""
        target_product = new_product

    if "variant_key" in data:
        new_variant = str(data.get("variant_key") or "").strip() or None
        if new_variant != (alert.get("variant_key") or None):
            if new_variant:
                updates["variant_key"] = new_variant
            else:
                unsets["variant_key"] = ""
            should_recalculate = True

    if "target_price" in data:
        try:
            tp = round(float(data["target_price"]), 2)
            if not math.isfinite(tp) or tp <= 0:
                raise ValueError
            if tp != float(alert.get("target_price") or 0):
                updates["target_price"] = tp
                should_recalculate = True
        except (TypeError, ValueError):
            return jsonify({"error": "Target price must be greater than 0."}), 400

    explicit_status = None
    if "status" in data:
        st = str(data["status"]).strip().lower()
        if st not in ("active", "paused", "cancelled"):
            return jsonify({"error": "Invalid alert status."}), 400
        explicit_status = st
        updates["status"] = st

    if not updates and not unsets:
        return jsonify({"error": "Nothing to update."}), 400

    # When product, variant, or target price changes on a previously triggered alert,
    # reset it to active and clear stale trigger metadata so it recalculates accurately.
    if should_recalculate:
        if explicit_status is None and alert.get("status") == "triggered":
            updates["status"] = "active"
        unsets.update({
            "last_triggered_price": "",
            "triggered_at": "",
            "email_sent": "",
        })

    updates["updated_at"] = datetime.now(timezone.utc)
    mongo_update = {"$set": updates}
    if unsets:
        mongo_update["$unset"] = unsets

    effective_product_id = updates.get("product_id", alert["product_id"])
    effective_status = updates.get("status", alert["status"])
    effective_variant = (
        None
        if "variant_key" in unsets
        else updates.get("variant_key", alert.get("variant_key"))
    )
    effective_target = updates.get("target_price", alert.get("target_price"))
    effective_product = (
        target_product
        if target_product is not None
        else (db.products.find_one({"_id": ObjectId(effective_product_id)}) if is_valid_object_id(effective_product_id) else None)
    )

    with _ALERT_MUTATION_LOCK:
        if effective_status == "active":
            duplicate = _find_duplicate_active_alert(
                db,
                uid,
                effective_product_id,
                effective_variant,
                effective_target,
                product_doc=effective_product,
                exclude_alert_id=alert_id,
            )
            if duplicate:
                offers = list(db.product_offers.find({"product_id": effective_product_id})) if effective_product else []
                detail = _lowest_offer_detail(effective_product, offers, variant_key=duplicate.get("variant_key")) if effective_product else None
                return jsonify({
                    "error": DUPLICATE_ALERT_MESSAGE,
                    "duplicate": True,
                    "alert": _serialize_alert(duplicate, effective_product, offer_detail=detail),
                }), 409

        db.price_alerts.update_one({"alert_id": alert_id, "user_id": uid}, mongo_update)

    if effective_status == "active":
        check_price_alerts(db, product_id=effective_product_id)

    updated = db.price_alerts.find_one({"alert_id": alert_id, "user_id": uid})
    p = effective_product
    offers = list(db.product_offers.find({"product_id": updated["product_id"]})) if p else []
    detail = _lowest_offer_detail(p, offers, variant_key=updated.get("variant_key")) if p else None
    return jsonify({"message": "Price alert updated.", "alert": _serialize_alert(updated, p, offer_detail=detail)}), 200


@bp.route("/api/alerts/<alert_id>", methods=["DELETE"])
@user_required
def delete_alert(alert_id):
    uid = g.user_claims["sub"]
    result = get_db().price_alerts.delete_one({"alert_id": alert_id, "user_id": uid})
    if result.deleted_count == 0:
        return jsonify({"error": "Price alert not found."}), 404
    return jsonify({"message": "Price alert deleted."}), 200


@bp.route("/api/admin/alerts/check", methods=["POST"])
@admin_required
def admin_check_alerts():
    triggered = check_price_alerts(get_db())
    return jsonify({"message": "Price alerts evaluated.", "triggered_count": triggered}), 200


def start_price_alert_scheduler(app):
    """Optional background daemon thread to evaluate price alerts periodically."""
    if app.config.get("TESTING") or not app.config.get("ENABLE_BACKGROUND_SCHEDULER"):
        return None
    if app.extensions.get("price_alert_scheduler_started"):
        return None

    interval = max(30, int(app.config.get("PRICE_ALERT_INTERVAL_SECONDS", 300)))

    def _loop():
        while True:
            time.sleep(interval)
            try:
                with app.app_context():
                    check_price_alerts(get_db())
            except Exception as exc:
                logger.warning("Scheduled price alert check failed: %s", exc)

    t = threading.Thread(target=_loop, daemon=True, name="price-alert-monitor")
    t.start()
    app.extensions["price_alert_scheduler_started"] = True
    return t
