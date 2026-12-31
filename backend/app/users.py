import hashlib
import logging
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from bson import ObjectId
from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from .auth import create_user_token, user_required
from .db import get_db
from .email_service import send_password_reset_email, send_welcome_email
from .notifications import create_notification, customer_recipient
from .security import rate_limit
from .uploads import resolve_image_url
from .validation import is_valid_object_id

logger = logging.getLogger(__name__)

bp = Blueprint("users", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
GENERIC_FORGOT_PASSWORD_MSG = (
    "If an account with that email exists, a password reset link has been sent."
)


def _hash_reset_token(raw_token):
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _as_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _public_user(doc):
    return {
        "user_id": doc["user_id"],
        "name": doc["name"],
        "email": doc["email"],
        "phone": doc.get("phone", ""),
        "role": doc.get("role", "user"),
        "status": doc.get("status", "active"),
        "email_alerts": bool(doc.get("email_alerts", True)),
        "created_at": doc["created_at"].isoformat() if doc.get("created_at") else None,
    }


@bp.route("/api/auth/register", methods=["POST"])
@rate_limit("auth-register", limit=15, window_seconds=60)
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    password = str(data.get("password", ""))

    if len(name) < 2 or len(name) > 80:
        return jsonify({"error": "Name must be 2–80 characters."}), 400
    if not EMAIL_RE.fullmatch(email) or len(email) > 254:
        return jsonify({"error": "Enter a valid email address."}), 400
    if len(password) < 8 or len(password) > 128:
        return jsonify({"error": "Password must be at least 8 characters."}), 400
    if phone and not re.fullmatch(r"[0-9+\-\s()]{7,20}", phone):
        return jsonify({"error": "Enter a valid phone number."}), 400

    db = get_db()
    if db.users.find_one({"email": email}):
        return jsonify({"error": "An account with this email already exists."}), 409

    now = datetime.now(timezone.utc)
    user_doc = {
        "user_id": uuid.uuid4().hex,
        "name": name,
        "email": email,
        "phone": phone,
        "password_hash": generate_password_hash(password),
        "role": "user",
        "status": "active",
        "email_alerts": True,
        "created_at": now,
        "updated_at": now,
    }
    db.users.insert_one(user_doc)

    create_notification(
        db,
        recipient=customer_recipient(email),
        title="Welcome to PricePilot AI!",
        message="Your account is ready. Track prices, save wishlists, and get AI deal alerts.",
        notification_type="welcome",
        dedupe_key=f"welcome:{user_doc['user_id']}",
    )
    email_sent = bool(send_welcome_email(user_doc))

    token, payload = create_user_token(user_doc)
    return jsonify({
        "message": "Registration successful.",
        "access_token": token,
        "token_type": "Bearer",
        "expires_at": payload["exp"].isoformat(),
        "user": _public_user(user_doc),
        "welcome_email_sent": email_sent,
    }), 201


@bp.route("/api/auth/login", methods=["POST"])
@rate_limit("auth-login", limit=25, window_seconds=60)
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    db = get_db()
    user_doc = db.users.find_one({"email": email})
    if not user_doc or not check_password_hash(user_doc["password_hash"], password):
        return jsonify({"error": "Invalid email or password."}), 401
    if user_doc.get("status", "active") != "active":
        return jsonify({"error": "Your account is currently suspended. Contact support."}), 403

    token, payload = create_user_token(user_doc)
    return jsonify({
        "access_token": token,
        "token_type": "Bearer",
        "expires_at": payload["exp"].isoformat(),
        "user": _public_user(user_doc),
    }), 200


@bp.route("/api/auth/logout", methods=["POST"])
@user_required
def logout():
    claims = g.user_claims
    get_db().revoked_tokens.update_one(
        {"jti": claims["jti"]},
        {
            "$set": {
                "jti": claims["jti"],
                "expires_at": datetime.fromtimestamp(claims["exp"], tz=timezone.utc),
            }
        },
        upsert=True,
    )
    return jsonify({"message": "Logged out."}), 200


@bp.route("/api/auth/me", methods=["GET"])
@user_required
def me():
    if g.user_claims.get("role") == "admin":
        return jsonify({
            "user": {
                "user_id": "admin",
                "name": g.user_claims.get("username", "admin"),
                "email": "",
                "role": "admin",
            }
        }), 200
    return jsonify({"user": _public_user(g.current_user)}), 200


@bp.route("/api/auth/profile", methods=["PATCH"])
@user_required
def update_profile():
    if g.user_claims.get("role") != "user":
        return jsonify({"error": "Profile editing is for registered shopper accounts."}), 400

    data = request.get_json(silent=True) or {}
    updates = {}

    if "name" in data:
        name = str(data.get("name", "")).strip()
        if len(name) < 2 or len(name) > 80:
            return jsonify({"error": "Name must be 2–80 characters."}), 400
        updates["name"] = name

    if "phone" in data:
        phone = str(data.get("phone", "")).strip()
        if phone and not re.fullmatch(r"[0-9+\-\s()]{7,20}", phone):
            return jsonify({"error": "Enter a valid phone number."}), 400
        updates["phone"] = phone

    if "email_alerts" in data:
        updates["email_alerts"] = bool(data.get("email_alerts"))

    if not updates:
        return jsonify({"error": "Nothing to update."}), 400

    updates["updated_at"] = datetime.now(timezone.utc)
    db = get_db()
    db.users.update_one({"user_id": g.current_user["user_id"]}, {"$set": updates})
    updated = db.users.find_one({"user_id": g.current_user["user_id"]})
    return jsonify({"message": "Profile updated.", "user": _public_user(updated)}), 200


@bp.route("/api/auth/change-password", methods=["POST"])
@user_required
def change_password():
    if g.user_claims.get("role") != "user":
        return jsonify({"error": "Password change is only supported for shopper accounts here."}), 400

    data = request.get_json(silent=True) or {}
    current_password = str(data.get("current_password", ""))
    new_password = str(data.get("new_password", ""))

    if not check_password_hash(g.current_user["password_hash"], current_password):
        return jsonify({"error": "Current password is incorrect."}), 400
    if len(new_password) < 8 or len(new_password) > 128:
        return jsonify({"error": "New password must be at least 8 characters."}), 400

    get_db().users.update_one(
        {"user_id": g.current_user["user_id"]},
        {
            "$set": {
                "password_hash": generate_password_hash(new_password),
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )
    return jsonify({"message": "Password updated successfully."}), 200


@bp.route("/api/auth/forgot-password", methods=["POST"])
@rate_limit("auth-forgot-password", limit=5, window_seconds=300)
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()

    if not EMAIL_RE.fullmatch(email) or len(email) > 254:
        return jsonify({"error": "Enter a valid email address."}), 400

    db = get_db()
    user_doc = db.users.find_one({"email": email})

    if user_doc and user_doc.get("status", "active") == "active":
        now = datetime.now(timezone.utc)
        expires_minutes = max(5, int(current_app.config.get("PASSWORD_RESET_EXPIRES_MINUTES", 30)))
        raw_token = secrets.token_urlsafe(32)
        token_hash = _hash_reset_token(raw_token)

        # Invalidate any previously issued unused tokens for this user.
        db.password_resets.update_many(
            {"user_id": user_doc["user_id"], "used": False},
            {"$set": {"used": True, "invalidated_at": now}},
        )

        db.password_resets.insert_one({
            "token_hash": token_hash,
            "user_id": user_doc["user_id"],
            "email": user_doc["email"],
            "used": False,
            "created_at": now,
            "expires_at": now + timedelta(minutes=expires_minutes),
        })

        frontend_url = str(
            current_app.config.get("FRONTEND_URL") or "http://localhost:5173"
        ).rstrip("/")
        reset_url = f"{frontend_url}/reset-password?token={raw_token}"

        sent = bool(send_password_reset_email(user_doc, reset_url, expires_minutes=expires_minutes))
        if not sent:
            logger.warning("Password reset email delivery failed for user_id=%s", user_doc["user_id"])

    # Always return the same generic response to prevent account enumeration.
    return jsonify({"message": GENERIC_FORGOT_PASSWORD_MSG}), 200


@bp.route("/api/auth/reset-password", methods=["POST"])
@rate_limit("auth-reset-password", limit=10, window_seconds=300)
def reset_password():
    data = request.get_json(silent=True) or {}
    raw_token = str(data.get("token", "")).strip()
    new_password = str(
        data.get("new_password") if "new_password" in data else data.get("password", "")
    )

    if len(raw_token) < 16 or len(raw_token) > 256:
        return jsonify({"error": "Invalid or expired password reset link."}), 400
    if len(new_password) < 8 or len(new_password) > 128:
        return jsonify({"error": "Password must be at least 8 characters."}), 400

    db = get_db()
    now = datetime.now(timezone.utc)
    token_hash = _hash_reset_token(raw_token)

    reset_doc = db.password_resets.find_one({"token_hash": token_hash})
    if not reset_doc or reset_doc.get("used"):
        return jsonify({"error": "Invalid or expired password reset link."}), 400

    expires_at = _as_utc(reset_doc.get("expires_at"))
    if not expires_at or expires_at <= now:
        return jsonify({"error": "Invalid or expired password reset link."}), 400

    # Atomically claim this reset token so it cannot be replayed concurrently.
    claim = db.password_resets.update_one(
        {"_id": reset_doc["_id"], "used": False},
        {"$set": {"used": True, "used_at": now}},
    )
    if claim.modified_count != 1:
        return jsonify({"error": "Invalid or expired password reset link."}), 400

    user_doc = db.users.find_one({"user_id": reset_doc.get("user_id")})
    if not user_doc or user_doc.get("status", "active") != "active":
        return jsonify({"error": "Invalid or expired password reset link."}), 400

    # Update password hash and invalidate JWTs issued before this reset.
    db.users.update_one(
        {"user_id": user_doc["user_id"]},
        {
            "$set": {
                "password_hash": generate_password_hash(new_password),
                "password_reset_at_ts": int(now.timestamp()),
                "updated_at": now,
            }
        },
    )

    # Invalidate any other outstanding unused reset tokens for this user.
    db.password_resets.update_many(
        {"user_id": user_doc["user_id"], "used": False},
        {"$set": {"used": True, "invalidated_at": now}},
    )

    return jsonify({"message": "Password has been reset successfully. You can now log in."}), 200


@bp.route("/api/user/dashboard", methods=["GET"])
@user_required
def user_dashboard():
    db = get_db()
    uid = g.user_claims["sub"]
    email = g.user_claims.get("email", "")

    wishlist_count = db.wishlists.count_documents({"user_id": uid})
    active_alerts_count = db.price_alerts.count_documents({"user_id": uid, "status": "active"})
    triggered_alerts_count = db.price_alerts.count_documents({"user_id": uid, "status": "triggered"})
    recent_docs = list(db.recently_viewed.find({"user_id": uid}).sort("viewed_at", -1).limit(6))
    recent_oids = [
        ObjectId(rec["product_id"])
        for rec in recent_docs
        if is_valid_object_id(rec.get("product_id"))
    ]
    recent_products_map = (
        {
            str(p["_id"]): p
            for p in db.products.find({"_id": {"$in": recent_oids}})
        }
        if recent_oids
        else {}
    )

    recent_products = []
    for rec in recent_docs:
        p = recent_products_map.get(rec["product_id"])
        if p:
            recent_products.append({
                "id": str(p["_id"]),
                "name": p["name"],
                "brand": p.get("brand", ""),
                "category": p["category"],
                "price": p["price"],
                "image_url": resolve_image_url(p),
                "viewed_at": rec["viewed_at"].isoformat(),
            })

    unread_notifications = (
        db.notifications.count_documents({"recipient": customer_recipient(email), "is_read": False})
        if email
        else 0
    )

    return jsonify({
        "summary": {
            "wishlist_count": wishlist_count,
            "active_alerts_count": active_alerts_count,
            "triggered_alerts_count": triggered_alerts_count,
            "recently_viewed_count": len(recent_products),
            "unread_notifications": unread_notifications,
        },
        "recently_viewed": recent_products,
    }), 200


@bp.route("/api/user/recently-viewed", methods=["GET"])
@user_required
def get_recently_viewed():
    db = get_db()
    uid = g.user_claims["sub"]
    records = list(db.recently_viewed.find({"user_id": uid}).sort("viewed_at", -1).limit(20))
    record_oids = [
        ObjectId(rec["product_id"])
        for rec in records
        if is_valid_object_id(rec.get("product_id"))
    ]
    products_map = (
        {
            str(p["_id"]): p
            for p in db.products.find({"_id": {"$in": record_oids}})
        }
        if record_oids
        else {}
    )
    items = []
    for rec in records:
        p = products_map.get(rec["product_id"])
        if p:
            items.append({
                "id": str(p["_id"]),
                "name": p["name"],
                "brand": p.get("brand", ""),
                "category": p["category"],
                "price": p["price"],
                "rating": p.get("rating"),
                "image_url": resolve_image_url(p),
                "viewed_at": rec["viewed_at"].isoformat(),
            })
    return jsonify({"items": items}), 200


@bp.route("/api/user/recently-viewed/<product_id>", methods=["POST"])
@user_required
def track_recently_viewed(product_id):
    if not is_valid_object_id(product_id):
        return jsonify({"error": "Invalid product id."}), 400
    db = get_db()
    if not db.products.find_one({"_id": ObjectId(product_id)}):
        return jsonify({"error": "Product not found."}), 404

    uid = g.user_claims["sub"]
    now = datetime.now(timezone.utc)
    db.recently_viewed.update_one(
        {"user_id": uid, "product_id": product_id},
        {"$set": {"viewed_at": now}},
        upsert=True,
    )
    return jsonify({"message": "View recorded."}), 200
