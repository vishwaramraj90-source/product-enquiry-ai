import logging
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import Blueprint, current_app, g, jsonify, request
from pymongo.errors import DuplicateKeyError

from .auth import admin_required
from .db import get_db

logger = logging.getLogger(__name__)

bp = Blueprint("notifications", __name__)

ADMIN_RECIPIENT = "admin"
CUSTOMER_SUBJECT = "customer"


def customer_recipient(email):
    return f"customer:{str(email or '').strip().lower()}"


def create_customer_token(email):
    """Issue a scoped JWT token allowing a customer to access only their own notifications/enquiries."""
    clean_email = str(email or "").strip().lower()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=30)
    payload = {
        "sub": CUSTOMER_SUBJECT,
        "email": clean_email,
        "role": "customer",
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": expires,
    }
    return jwt.encode(
        payload,
        current_app.config["JWT_SECRET_KEY"],
        algorithm=current_app.config["JWT_ALGORITHM"],
    )


def customer_required(view):
    """Protect customer/user notification routes with a scoped customer or user JWT."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify({"error": "Customer authentication required."}), 401
        token = header[len("Bearer "):].strip()
        try:
            claims = jwt.decode(
                token,
                current_app.config["JWT_SECRET_KEY"],
                algorithms=[current_app.config["JWT_ALGORITHM"]],
                options={"require": ["exp", "sub", "email"]},
            )
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Customer notification link expired."}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid customer token."}), 401

        role = claims.get("role")
        if role == "customer" and claims.get("sub") == CUSTOMER_SUBJECT:
            g.customer_claims = claims
            return view(*args, **kwargs)

        if role == "user":
            jti = claims.get("jti")
            if jti and get_db().revoked_tokens.find_one({"jti": jti}):
                return jsonify({"error": "Session has been logged out."}), 401
            g.customer_claims = claims
            return view(*args, **kwargs)

        return jsonify({"error": "Customer access required."}), 403

    return wrapper


def serialize_notification(doc):
    return {
        "id": doc["notification_id"],
        "notification_id": doc["notification_id"],
        "recipient": doc["recipient"],
        "title": doc["title"],
        "message": doc["message"],
        "notification_type": doc["notification_type"],
        "related_enquiry_id": doc.get("related_enquiry_id"),
        "customer_name": doc.get("customer_name"),
        "customer_email": doc.get("customer_email"),
        "product_name": doc.get("product_name"),
        "enquiry_message": doc.get("enquiry_message"),
        "is_read": bool(doc.get("is_read", False)),
        "created_at": doc["created_at"].isoformat() if doc.get("created_at") else None,
    }


def create_notification(
    db,
    *,
    recipient,
    title,
    message,
    notification_type,
    related_enquiry_id=None,
    customer_name=None,
    customer_email=None,
    product_name=None,
    enquiry_message=None,
    dedupe_key=None,
):
    """Persist a notification in MongoDB, preventing duplicates when dedupe_key is provided."""
    now = datetime.now(timezone.utc)
    doc = {
        "notification_id": uuid.uuid4().hex,
        "recipient": recipient,
        "title": str(title).strip(),
        "message": str(message).strip(),
        "notification_type": str(notification_type).strip(),
        "related_enquiry_id": str(related_enquiry_id) if related_enquiry_id else None,
        "is_read": False,
        "created_at": now,
    }
    if customer_name:
        doc["customer_name"] = customer_name
    if customer_email:
        doc["customer_email"] = customer_email
    if product_name:
        doc["product_name"] = product_name
    if enquiry_message:
        doc["enquiry_message"] = enquiry_message
    if dedupe_key:
        doc["dedupe_key"] = dedupe_key

    try:
        db.notifications.insert_one(doc)
        return doc
    except DuplicateKeyError:
        if dedupe_key:
            existing = db.notifications.find_one({"dedupe_key": dedupe_key})
            if existing:
                return existing
        raise


def _list_for_recipient(recipient):
    db = get_db()
    unread_only = request.args.get("unread_only", "").lower() == "true"
    try:
        limit = min(max(int(request.args.get("limit", "50")), 1), 200)
    except ValueError:
        limit = 50

    query = {"recipient": recipient}
    if unread_only:
        query["is_read"] = False

    docs = list(db.notifications.find(query).sort("created_at", -1).limit(limit))
    unread_count = db.notifications.count_documents({"recipient": recipient, "is_read": False})
    total_count = db.notifications.count_documents({"recipient": recipient})
    return {
        "notifications": [serialize_notification(d) for d in docs],
        "unread_count": unread_count,
        "total_count": total_count,
    }


# ---------- Admin notification endpoints ----------

@bp.route("/api/admin/notifications", methods=["GET"])
@admin_required
def list_admin_notifications():
    return jsonify(_list_for_recipient(ADMIN_RECIPIENT)), 200


@bp.route("/api/admin/notifications/<notification_id>/read", methods=["PATCH"])
@admin_required
def mark_admin_notification_read(notification_id):
    db = get_db()
    doc = db.notifications.find_one_and_update(
        {"notification_id": notification_id, "recipient": ADMIN_RECIPIENT},
        {"$set": {"is_read": True}},
        return_document=True,
    )
    if doc is None:
        return jsonify({"error": "Notification not found."}), 404
    unread_count = db.notifications.count_documents({"recipient": ADMIN_RECIPIENT, "is_read": False})
    return jsonify({
        "message": "Notification marked as read.",
        "notification": serialize_notification(doc),
        "unread_count": unread_count,
    }), 200


@bp.route("/api/admin/notifications/read-all", methods=["PATCH"])
@admin_required
def mark_all_admin_notifications_read():
    db = get_db()
    result = db.notifications.update_many(
        {"recipient": ADMIN_RECIPIENT, "is_read": False},
        {"$set": {"is_read": True}},
    )
    return jsonify({
        "message": "All notifications marked as read.",
        "modified_count": result.modified_count,
        "unread_count": 0,
    }), 200


@bp.route("/api/admin/notifications/<notification_id>", methods=["DELETE"])
@admin_required
def delete_admin_notification(notification_id):
    db = get_db()
    result = db.notifications.delete_one(
        {"notification_id": notification_id, "recipient": ADMIN_RECIPIENT}
    )
    if result.deleted_count == 0:
        return jsonify({"error": "Notification not found."}), 404
    unread_count = db.notifications.count_documents({"recipient": ADMIN_RECIPIENT, "is_read": False})
    return jsonify({
        "message": "Notification deleted.",
        "unread_count": unread_count,
    }), 200


# ---------- Customer notification endpoints ----------

@bp.route("/api/customer/notifications", methods=["GET"])
@customer_required
def list_customer_notifications():
    recipient = customer_recipient(g.customer_claims["email"])
    data = _list_for_recipient(recipient)
    data["customer_email"] = g.customer_claims["email"]
    return jsonify(data), 200


@bp.route("/api/customer/notifications/<notification_id>/read", methods=["PATCH"])
@customer_required
def mark_customer_notification_read(notification_id):
    db = get_db()
    recipient = customer_recipient(g.customer_claims["email"])
    doc = db.notifications.find_one_and_update(
        {"notification_id": notification_id, "recipient": recipient},
        {"$set": {"is_read": True}},
        return_document=True,
    )
    if doc is None:
        return jsonify({"error": "Notification not found."}), 404
    unread_count = db.notifications.count_documents({"recipient": recipient, "is_read": False})
    return jsonify({
        "message": "Notification marked as read.",
        "notification": serialize_notification(doc),
        "unread_count": unread_count,
    }), 200


@bp.route("/api/customer/notifications/read-all", methods=["PATCH"])
@customer_required
def mark_all_customer_notifications_read():
    db = get_db()
    recipient = customer_recipient(g.customer_claims["email"])
    result = db.notifications.update_many(
        {"recipient": recipient, "is_read": False},
        {"$set": {"is_read": True}},
    )
    return jsonify({
        "message": "All notifications marked as read.",
        "modified_count": result.modified_count,
        "unread_count": 0,
    }), 200


@bp.route("/api/customer/notifications/<notification_id>", methods=["DELETE"])
@customer_required
def delete_customer_notification(notification_id):
    db = get_db()
    recipient = customer_recipient(g.customer_claims["email"])
    result = db.notifications.delete_one(
        {"notification_id": notification_id, "recipient": recipient}
    )
    if result.deleted_count == 0:
        return jsonify({"error": "Notification not found."}), 404
    unread_count = db.notifications.count_documents({"recipient": recipient, "is_read": False})
    return jsonify({
        "message": "Notification deleted.",
        "unread_count": unread_count,
    }), 200
