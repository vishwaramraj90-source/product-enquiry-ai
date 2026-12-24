import logging
import threading
import time
import uuid
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, g, jsonify, request

from .auth import admin_required, user_required
from .db import get_db
from .email_service import send_price_alert_email
from .notifications import create_notification, customer_recipient
from .uploads import resolve_image_url
from .validation import is_valid_object_id

logger = logging.getLogger(__name__)

bp = Blueprint("wishlist_alerts", __name__)


def _current_lowest_offer(db, product_doc):
    pid = str(product_doc["_id"])
    offers = list(db.product_offers.find({"product_id": pid}))
    in_stock = [o for o in offers if str(o.get("availability", "")).lower() == "in stock"]
    pool = in_stock or offers
    if pool:
        best = min(pool, key=lambda o: float(o.get("total_price", o.get("price", 0))))
        return float(best.get("total_price", best.get("price"))), best.get("merchant_name")
    return float(product_doc.get("price") or 0), None


def check_price_alerts(db, product_id=None):
    """Evaluate active price alerts and send non-duplicate notifications/emails when target price is reached."""
    query = {"status": "active"}
    if product_id:
        query["product_id"] = str(product_id)

    alerts = list(db.price_alerts.find(query))
    triggered_count = 0
    now = datetime.now(timezone.utc)

    for alert in alerts:
        pid = alert.get("product_id")
        if not is_valid_object_id(pid):
            continue
        product = db.products.find_one({"_id": ObjectId(pid)})
        if not product:
            continue

        current_price, merchant_name = _current_lowest_offer(db, product)
        target_price = float(alert.get("target_price") or 0)
        if current_price <= 0 or current_price > target_price:
            continue

        dedupe = f"alert:{alert['alert_id']}:{current_price:.2f}"
        already_notified = db.notifications.find_one({"dedupe_key": dedupe})
        if already_notified:
            continue

        user_email = alert.get("user_email", "")
        user_name = alert.get("user_name", "")
        user_doc = db.users.find_one({"user_id": alert.get("user_id")}) if alert.get("user_id") else None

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
        triggered_count += 1

    return triggered_count


def _serialize_alert(alert, product_doc=None, current_price=None):
    return {
        "alert_id": alert["alert_id"],
        "product_id": alert["product_id"],
        "product_name": product_doc["name"] if product_doc else alert.get("product_name", ""),
        "product_image": resolve_image_url(product_doc) if product_doc else None,
        "current_price": current_price if current_price is not None else (float(product_doc["price"]) if product_doc else None),
        "target_price": float(alert["target_price"]),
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
    items = []
    for entry in entries:
        pid = entry["product_id"]
        if not is_valid_object_id(pid):
            continue
        p = db.products.find_one({"_id": ObjectId(pid)})
        if not p:
            continue
        lowest, merchant = _current_lowest_offer(db, p)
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
    result = []
    for a in alerts:
        p = db.products.find_one({"_id": ObjectId(a["product_id"])}) if is_valid_object_id(a["product_id"]) else None
        curr = _current_lowest_offer(db, p)[0] if p else None
        result.append(_serialize_alert(a, p, curr))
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
        if target_price <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Target price must be greater than 0."}), 400

    db = get_db()
    product = db.products.find_one({"_id": ObjectId(product_id)})
    if not product:
        return jsonify({"error": "Product not found."}), 404

    uid = g.user_claims["sub"]
    email = g.user_claims.get("email", "")
    name = g.user_claims.get("name") or g.user_claims.get("username") or "Shopper"
    now = datetime.now(timezone.utc)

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
    db.price_alerts.insert_one(alert_doc)

    # Check immediately in case current verified price already meets target
    check_price_alerts(db, product_id=product_id)
    refreshed = db.price_alerts.find_one({"alert_id": alert_doc["alert_id"]})
    curr_price = _current_lowest_offer(db, product)[0]

    return jsonify({
        "message": "Price alert created.",
        "alert": _serialize_alert(refreshed, product, curr_price),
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
    if "target_price" in data:
        try:
            tp = round(float(data["target_price"]), 2)
            if tp <= 0:
                raise ValueError
            updates["target_price"] = tp
        except (TypeError, ValueError):
            return jsonify({"error": "Target price must be greater than 0."}), 400

    if "status" in data:
        st = str(data["status"]).strip().lower()
        if st not in ("active", "paused", "cancelled"):
            return jsonify({"error": "Invalid alert status."}), 400
        updates["status"] = st

    if not updates:
        return jsonify({"error": "Nothing to update."}), 400

    updates["updated_at"] = datetime.now(timezone.utc)
    db.price_alerts.update_one({"alert_id": alert_id, "user_id": uid}, {"$set": updates})
    if updates.get("status", alert["status"]) == "active":
        check_price_alerts(db, product_id=alert["product_id"])

    updated = db.price_alerts.find_one({"alert_id": alert_id, "user_id": uid})
    p = db.products.find_one({"_id": ObjectId(updated["product_id"])}) if is_valid_object_id(updated["product_id"]) else None
    curr = _current_lowest_offer(db, p)[0] if p else None
    return jsonify({"message": "Price alert updated.", "alert": _serialize_alert(updated, p, curr)}), 200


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
