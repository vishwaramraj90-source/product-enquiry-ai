import re
from datetime import datetime, timezone

from flask import Blueprint, current_app, g, jsonify, request

from .auth import admin_required
from .config import validate_email_config
from .db import get_db
from .platforms import ensure_default_merchants, get_platform_statuses, sync_offers_for_product
from .security import log_admin_activity
from .uploads import is_cloudinary_configured

bp = Blueprint("admin_extra", __name__)

DEFAULT_SETTINGS = {
    "site_name": "PricePilot AI",
    "tagline": "Find the Best Price. Shop Smarter with AI.",
    "low_stock_threshold": 5,
    "price_alert_interval_seconds": 300,
    "show_demo_badge": True,
    "default_currency": "INR",
}


@bp.route("/api/admin/analytics", methods=["GET"])
@admin_required
def admin_analytics():
    db = get_db()
    ensure_default_merchants(db)

    total_users = db.users.count_documents({})
    total_products = db.products.count_documents({})
    tracked_product_ids = db.price_history.distinct("product_id")
    active_alerts = db.price_alerts.count_documents({"status": "active"})
    triggered_alerts = db.price_alerts.count_documents({"status": "triggered"})
    total_offers = db.product_offers.count_documents({})
    total_enquiries = db.enquiries.count_documents({})
    unread_admin_notifs = db.notifications.count_documents({"recipient": "admin", "is_read": False})

    # Recent price history changes
    recent_prices = list(db.price_history.find({}).sort("recorded_at", -1).limit(10))
    product_names = {
        str(p["_id"]): p["name"]
        for p in db.products.find({}, {"name": 1})
    }

    recent_notifications = list(
        db.notifications.find({"recipient": "admin"}).sort("created_at", -1).limit(6)
    )

    category_agg = list(
        db.products.aggregate([
            {"$group": {"_id": "$category", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ])
    )

    enquiry_agg = list(
        db.enquiries.aggregate([
            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
        ])
    )

    return jsonify({
        "overview": {
            "total_users": total_users,
            "total_products": total_products,
            "tracked_products": len(tracked_product_ids),
            "active_price_alerts": active_alerts,
            "triggered_price_alerts": triggered_alerts,
            "total_merchant_offers": total_offers,
            "total_enquiries": total_enquiries,
            "unread_notifications": unread_admin_notifs,
        },
        "category_breakdown": [
            {"category": row["_id"] or "Other", "count": row["count"]}
            for row in category_agg
        ],
        "enquiry_breakdown": [
            {"status": row["_id"] or "New", "count": row["count"]}
            for row in enquiry_agg
        ],
        "recent_price_changes": [
            {
                "product_id": r["product_id"],
                "product_name": product_names.get(r["product_id"], "Product"),
                "merchant_name": r.get("merchant_name", "Catalog"),
                "price": float(r["price"]),
                "is_demo": bool(r.get("is_demo", False)),
                "recorded_at": r["recorded_at"].isoformat() if r.get("recorded_at") else None,
            }
            for r in recent_prices
        ],
        "recent_notifications": [
            {
                "notification_id": n["notification_id"],
                "title": n["title"],
                "message": n["message"],
                "is_read": bool(n.get("is_read", False)),
                "created_at": n["created_at"].isoformat() if n.get("created_at") else None,
            }
            for n in recent_notifications
        ],
        "platforms": get_platform_statuses(db, current_app.config),
    }), 200


@bp.route("/api/admin/users", methods=["GET"])
@admin_required
def admin_list_users():
    db = get_db()
    docs = list(db.users.find({}).sort("created_at", -1).limit(200))
    return jsonify({
        "users": [
            {
                "user_id": u["user_id"],
                "name": u["name"],
                "email": u["email"],
                "phone": u.get("phone", ""),
                "role": u.get("role", "user"),
                "status": u.get("status", "active"),
                "email_alerts": bool(u.get("email_alerts", True)),
                "created_at": u["created_at"].isoformat() if u.get("created_at") else None,
            }
            for u in docs
        ]
    }), 200


@bp.route("/api/admin/users/<user_id>", methods=["PATCH"])
@admin_required
def admin_update_user(user_id):
    db = get_db()
    user_doc = db.users.find_one({"user_id": user_id})
    if not user_doc:
        return jsonify({"error": "User not found."}), 404

    data = request.get_json(silent=True) or {}
    updates = {}
    if "status" in data:
        status = str(data["status"]).strip().lower()
        if status not in ("active", "suspended"):
            return jsonify({"error": "Status must be 'active' or 'suspended'."}), 400
        updates["status"] = status
    if "role" in data:
        role = str(data["role"]).strip().lower()
        if role not in ("user", "moderator"):
            return jsonify({"error": "Role must be 'user' or 'moderator'."}), 400
        updates["role"] = role

    if not updates:
        return jsonify({"error": "Nothing to update."}), 400

    updates["updated_at"] = datetime.now(timezone.utc)
    db.users.update_one({"user_id": user_id}, {"$set": updates})
    updated = db.users.find_one({"user_id": user_id})
    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="update_user",
        target_type="user",
        target_id=user_id,
        details=str(updates),
    )

    return jsonify({
        "message": "User updated.",
        "user": {
            "user_id": updated["user_id"],
            "name": updated["name"],
            "email": updated["email"],
            "role": updated.get("role", "user"),
            "status": updated.get("status", "active"),
        },
    }), 200


@bp.route("/api/admin/platforms", methods=["GET"])
@admin_required
def admin_platforms():
    return jsonify({"platforms": get_platform_statuses(get_db(), current_app.config)}), 200


@bp.route("/api/admin/platforms/<slug>", methods=["PATCH"])
@admin_required
def admin_toggle_platform(slug):
    db = get_db()
    ensure_default_merchants(db)
    merchant = db.merchants.find_one({"slug": slug.lower()})
    if not merchant:
        return jsonify({"error": "Platform not found."}), 404

    data = request.get_json(silent=True) or {}
    if "is_enabled" not in data:
        return jsonify({"error": "is_enabled is required."}), 400

    is_enabled = bool(data["is_enabled"])
    db.merchants.update_one(
        {"slug": slug.lower()},
        {"$set": {"is_enabled": is_enabled, "updated_at": datetime.now(timezone.utc)}},
    )
    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="toggle_platform",
        target_type="merchant",
        target_id=slug,
        details=f"is_enabled={is_enabled}",
    )
    return jsonify({
        "message": f"{merchant['name']} {'enabled' if is_enabled else 'disabled'}.",
        "platforms": get_platform_statuses(db, current_app.config),
    }), 200


@bp.route("/api/admin/platforms/<slug>/sync", methods=["POST"])
@admin_required
def admin_sync_platform(slug):
    db = get_db()
    ensure_default_merchants(db)
    merchant = db.merchants.find_one({"slug": slug.lower()})
    if not merchant:
        return jsonify({"error": "Platform not found."}), 404

    products = list(db.products.find({}))
    for doc in products:
        sync_offers_for_product(db, doc, current_app.config, only_missing=False)

    now = datetime.now(timezone.utc)
    db.merchants.update_one({"slug": slug.lower()}, {"$set": {"last_synced_at": now}})
    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="sync_platform",
        target_type="merchant",
        target_id=slug,
        details=f"Synced offers across {len(products)} products",
    )
    return jsonify({
        "message": f"Synchronized offers for {merchant['name']}.",
        "platforms": get_platform_statuses(db, current_app.config),
    }), 200


@bp.route("/api/admin/categories", methods=["GET"])
@admin_required
def admin_list_categories():
    db = get_db()
    base = list(current_app.config["PRODUCT_CATEGORIES"])
    custom = [c["name"] for c in db.categories.find({}, {"name": 1})]
    names = []
    for n in base + custom:
        if n not in names:
            names.append(n)
    return jsonify({
        "categories": [
            {
                "name": name,
                "slug": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
                "product_count": db.products.count_documents({"category": name}),
                "is_default": name in base,
            }
            for name in names
        ]
    }), 200


@bp.route("/api/admin/categories", methods=["POST"])
@admin_required
def admin_add_category():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    if len(name) < 2 or len(name) > 40:
        return jsonify({"error": "Category name must be 2–40 characters."}), 400
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    db = get_db()
    if name in current_app.config["PRODUCT_CATEGORIES"] or db.categories.find_one({"slug": slug}):
        return jsonify({"error": "Category already exists."}), 409
    db.categories.insert_one({
        "name": name,
        "slug": slug,
        "created_at": datetime.now(timezone.utc),
    })
    return jsonify({"message": "Category added.", "category": {"name": name, "slug": slug}}), 201


@bp.route("/api/admin/integrations", methods=["GET"])
@admin_required
def admin_integrations_status():
    cfg = current_app.config
    db = get_db()

    mongo_ok = True
    try:
        db.products.estimated_document_count()
    except Exception:
        mongo_ok = False

    email_ok, email_problems = validate_email_config(cfg)
    cloudinary_ok = is_cloudinary_configured(cfg)
    gemini_ok = bool(str(cfg.get("GEMINI_API_KEY") or "").strip())

    return jsonify({
        "services": [
            {
                "name": "MongoDB Atlas",
                "status": "connected" if mongo_ok else "error",
                "details": f"Database: {cfg.get('MONGO_DB_NAME')}",
            },
            {
                "name": "Cloudinary Media Storage",
                "status": "connected" if cloudinary_ok else "fallback",
                "details": "Permanent cloud image uploads active" if cloudinary_ok else "Using local upload fallback (set CLOUDINARY_* keys)",
            },
            {
                "name": "Gemini AI Assistant",
                "status": "connected" if gemini_ok else "fallback",
                "details": f"Model: {cfg.get('GEMINI_MODEL')}" if gemini_ok else "GEMINI_API_KEY missing (deterministic fallback active)",
            },
            {
                "name": "Email Delivery (Resend / SMTP)",
                "status": "connected" if email_ok else "warning",
                "details": "Configured" if email_ok else "; ".join(email_problems),
            },
        ],
        "platforms": get_platform_statuses(db, cfg),
    }), 200


@bp.route("/api/admin/settings", methods=["GET"])
@admin_required
def admin_get_settings():
    db = get_db()
    stored = {doc["key"]: doc["value"] for doc in db.system_settings.find({})}
    merged = {**DEFAULT_SETTINGS, **stored}
    return jsonify({"settings": merged}), 200


@bp.route("/api/admin/settings", methods=["PUT"])
@admin_required
def admin_update_settings():
    data = request.get_json(silent=True) or {}
    db = get_db()
    now = datetime.now(timezone.utc)
    updated = {}

    for key, default_val in DEFAULT_SETTINGS.items():
        if key not in data:
            continue
        val = data[key]
        if isinstance(default_val, bool):
            val = bool(val)
        elif isinstance(default_val, int):
            try:
                val = max(1, int(val))
            except (TypeError, ValueError):
                return jsonify({"error": f"Invalid numeric setting for {key}."}), 400
        else:
            val = str(val).strip()[:120]
        db.system_settings.update_one(
            {"key": key},
            {"$set": {"key": key, "value": val, "updated_at": now}},
            upsert=True,
        )
        updated[key] = val

    if not updated:
        return jsonify({"error": "No valid settings provided."}), 400

    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="update_settings",
        target_type="system_settings",
        details=", ".join(updated.keys()),
    )
    stored = {doc["key"]: doc["value"] for doc in db.system_settings.find({})}
    return jsonify({"message": "Settings updated.", "settings": {**DEFAULT_SETTINGS, **stored}}), 200


@bp.route("/api/admin/activity-logs", methods=["GET"])
@admin_required
def admin_activity_logs():
    logs = list(get_db().admin_activity_logs.find({}).sort("created_at", -1).limit(50))
    return jsonify({
        "logs": [
            {
                "id": str(l["_id"]),
                "actor": l.get("actor", "admin"),
                "action": l.get("action", ""),
                "target_type": l.get("target_type", ""),
                "target_id": l.get("target_id"),
                "details": l.get("details", ""),
                "created_at": l["created_at"].isoformat() if l.get("created_at") else None,
            }
            for l in logs
        ]
    }), 200
