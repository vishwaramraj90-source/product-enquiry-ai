import re
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, g, jsonify, request
from pymongo.errors import DuplicateKeyError

from .auth import admin_required
from .config import DEFAULT_GEMINI_MODEL, validate_email_config
from .db import get_db
from .platforms import (
    clear_adapter_caches,
    ensure_default_merchants,
    get_platform_statuses,
    sync_offers_for_product,
)
from .security import log_admin_activity
from .uploads import is_cloudinary_configured
from .validation import get_allowed_categories, is_valid_object_id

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
    recent_oids = [
        ObjectId(r["product_id"])
        for r in recent_prices
        if is_valid_object_id(r.get("product_id"))
    ]
    product_names = (
        {
            str(p["_id"]): p["name"]
            for p in db.products.find({"_id": {"$in": recent_oids}}, {"name": 1})
        }
        if recent_oids
        else {}
    )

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
    updates = {}
    summary_parts = []

    if "is_enabled" in data:
        is_enabled = bool(data["is_enabled"])
        updates["is_enabled"] = is_enabled
        summary_parts.append(f"is_enabled={is_enabled}")

    if "categories" in data:
        raw_categories = data["categories"]
        if not isinstance(raw_categories, list):
            return jsonify({"error": "categories must be a list of category names."}), 400
        allowed_lookup = {c.casefold(): c for c in get_allowed_categories(db)}
        cleaned_categories = []
        invalid = []
        seen = set()
        for raw_cat in raw_categories:
            name = " ".join(str(raw_cat or "").strip().split())
            if not name:
                continue
            canonical = allowed_lookup.get(name.casefold())
            if not canonical:
                invalid.append(name)
            elif canonical.casefold() not in seen:
                cleaned_categories.append(canonical)
                seen.add(canonical.casefold())
        if invalid:
            return jsonify({"error": f"Invalid platform categories: {', '.join(invalid)}."}), 400
        updates["categories"] = cleaned_categories
        updates["categories_customized"] = True
        summary_parts.append(f"categories={len(cleaned_categories)}")

    if not updates:
        return jsonify({"error": "Provide is_enabled and/or categories to update."}), 400

    updates["updated_at"] = datetime.now(timezone.utc)
    db.merchants.update_one(
        {"slug": slug.lower()},
        {"$set": updates},
    )
    clear_adapter_caches(slug.lower())
    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="update_platform",
        target_type="merchant",
        target_id=slug,
        details=", ".join(summary_parts),
    )
    if "is_enabled" in updates and "categories" not in updates:
        msg = f"{merchant['name']} {'enabled' if updates['is_enabled'] else 'disabled'}."
    else:
        msg = f"{merchant['name']} settings updated."
    return jsonify({
        "message": msg,
        "platforms": get_platform_statuses(db, current_app.config),
    }), 200


@bp.route("/api/admin/platforms/<slug>/sync", methods=["POST"])
@admin_required
def admin_sync_platform(slug):
    db = get_db()
    ensure_default_merchants(db)
    merchant_slug = slug.lower()
    merchant = db.merchants.find_one({"slug": merchant_slug})
    if not merchant:
        return jsonify({"error": "Platform not found."}), 404

    clear_adapter_caches(merchant_slug)
    products = list(db.products.find({}))
    synced_count = 0
    live_count = 0
    demo_count = 0
    for doc in products:
        offers = sync_offers_for_product(
            db,
            doc,
            current_app.config,
            only_missing=False,
            platform_slug=merchant_slug,
        )
        synced_count += len(offers)
        for offer in offers:
            if offer.get("is_demo", False):
                demo_count += 1
            else:
                live_count += 1

    now = datetime.now(timezone.utc)
    db.merchants.update_one({"slug": merchant_slug}, {"$set": {"last_synced_at": now}})
    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="sync_platform",
        target_type="merchant",
        target_id=merchant_slug,
        details=f"Synced {synced_count} offers ({live_count} live/verified, {demo_count} demo)",
    )
    return jsonify({
        "message": f"Synchronized offers for {merchant['name']}.",
        "synced_count": synced_count,
        "live_count": live_count,
        "demo_count": demo_count,
        "platforms": get_platform_statuses(db, current_app.config),
    }), 200


@bp.route("/api/admin/categories", methods=["GET"])
@admin_required
def admin_list_categories():
    db = get_db()
    base = list(current_app.config["PRODUCT_CATEGORIES"])
    custom = [c["name"] for c in db.categories.find({}, {"name": 1})]
    names = []
    seen = set()
    for n in base + custom:
        key = str(n or "").strip()
        if key and key.casefold() not in seen:
            names.append(key)
            seen.add(key.casefold())
    product_counts = {
        row["_id"]: row["count"]
        for row in db.products.aggregate([
            {"$group": {"_id": "$category", "count": {"$sum": 1}}}
        ])
    }
    return jsonify({
        "categories": [
            {
                "name": name,
                "slug": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
                "product_count": product_counts.get(name, 0),
                "is_default": name in base,
            }
            for name in names
        ]
    }), 200


@bp.route("/api/admin/categories", methods=["POST"])
@admin_required
def admin_add_category():
    data = request.get_json(silent=True) or {}
    name = " ".join(str(data.get("name", "")).strip().split())
    if len(name) < 2 or len(name) > 40:
        return jsonify({"error": "Category name must be 2–40 characters."}), 400
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        return jsonify({"error": "Category name must contain letters or numbers."}), 400
    db = get_db()
    default_slugs = {
        re.sub(r"[^a-z0-9]+", "-", c.lower()).strip("-")
        for c in current_app.config["PRODUCT_CATEGORIES"]
    }
    if slug in default_slugs or db.categories.find_one({"slug": slug}):
        return jsonify({"error": "Category already exists."}), 409
    try:
        db.categories.insert_one({
            "name": name,
            "slug": slug,
            "created_at": datetime.now(timezone.utc),
        })
    except DuplicateKeyError:
        return jsonify({"error": "Category already exists."}), 409

    # Optionally attach the new category to selected platforms right away.
    attached_platforms = []
    raw_platforms = data.get("platforms")
    if isinstance(raw_platforms, list) and raw_platforms:
        ensure_default_merchants(db)
        slugs = [str(p or "").strip().lower() for p in raw_platforms if str(p or "").strip()]
        if slugs:
            matched = list(db.merchants.find({"slug": {"$in": slugs}}, {"slug": 1}))
            matched_slugs = [m["slug"] for m in matched]
            if matched_slugs:
                db.merchants.update_many(
                    {"slug": {"$in": matched_slugs}},
                    {"$addToSet": {"categories": name}, "$set": {"updated_at": datetime.now(timezone.utc)}},
                )
                attached_platforms = matched_slugs

    return jsonify({
        "message": "Category added.",
        "category": {"name": name, "slug": slug, "platforms": attached_platforms},
    }), 201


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
                "details": (
                    f"Model: {str(cfg.get('GEMINI_MODEL') or '').strip() or DEFAULT_GEMINI_MODEL}"
                    if gemini_ok
                    else "GEMINI_API_KEY missing (deterministic fallback active)"
                ),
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
