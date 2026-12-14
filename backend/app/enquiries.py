
import re
import logging
from datetime import datetime, timezone, timedelta

from bson import ObjectId
from flask import Blueprint, current_app, jsonify, request

from .auth import admin_required
from .config import get_email_warnings, validate_email_config, validate_smtp_config
from .db import get_db
from .validation import is_valid_object_id
from .email_service import (
    get_last_email_error,
    get_last_email_provider,
    send_new_enquiry_notification,
    send_customer_enquiry_confirmation,
    verify_smtp_connection,
)

logger = logging.getLogger(__name__)

bp = Blueprint("enquiries", __name__)


def _error(message, status):
    return jsonify({"error": message}), status


def _normalise_text(value):
    return " ".join(str(value or "").strip().lower().split())


def _normalise_phone(value):
    return re.sub(r"\D", "", str(value or ""))


def _enquiry_data(doc):
    return {
        "id": str(doc["_id"]),
        "product_id": doc["product_id"],
        "product_name": doc["product_name"],
        "customer_name": doc["customer_name"],
        "email": doc["email"],
        "phone": doc["phone"],
        "message": doc["message"],
        "status": doc["status"],
        "email_status": doc.get("email_status"),
        "created_at": doc["created_at"].isoformat(),
        "updated_at": doc["updated_at"].isoformat(),
    }


# Customer submits an enquiry
@bp.route("/api/enquiries", methods=["POST"])
def create_enquiry():
    data = request.get_json(silent=True) or {}

    customer_name = str(data.get("customer_name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    message = str(data.get("message", "")).strip()
    product_id = str(data.get("product_id", "")).strip()

    if not customer_name or len(customer_name) > 100:
        return _error("Enter a valid customer name.", 400)

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 254:
        return _error("Enter a valid email address.", 400)

    if not re.fullmatch(r"[0-9+\-\s()]{7,20}", phone) or len(_normalise_phone(phone)) < 7:
        return _error("Enter a valid phone number.", 400)

    if not message or len(message) > 2000:
        return _error("Message is required (maximum 2000 characters).", 400)

    if not is_valid_object_id(product_id):
        return _error("Select a valid product.", 400)

    db = get_db()

    product = db.products.find_one({"_id": ObjectId(product_id)})

    if product is None:
        return _error("Selected product was not found.", 404)

    now = datetime.now(timezone.utc)
    duplicate_window = now - timedelta(minutes=2)

    recent_enquiries = db.enquiries.find({
        "email": email,
        "product_id": product_id,
        "created_at": {"$gte": duplicate_window},
    })

    for previous in recent_enquiries:
        same_customer = (
            _normalise_text(previous.get("customer_name"))
            == _normalise_text(customer_name)
        )

        same_phone = (
            _normalise_phone(previous.get("phone"))
            == _normalise_phone(phone)
        )

        same_message = (
            _normalise_text(previous.get("message"))
            == _normalise_text(message)
        )

        if same_customer and same_phone and same_message:
            return _error(
                "You have already submitted this enquiry. Please wait before submitting it again.",
                409,
            )

    doc = {
        "product_id": product_id,
        "product_name": product["name"],
        "customer_name": customer_name,
        "email": email,
        "phone": phone,
        "message": message,
        "status": "New",
        "created_at": now,
        "updated_at": now,
    }

    # Save enquiry first so it is never lost if email delivery fails
    result = db.enquiries.insert_one(doc)
    doc["_id"] = result.inserted_id

    logger.info("Enquiry %s saved for product %s", doc["_id"], product_id)

    admin_sent = bool(send_new_enquiry_notification(doc))
    admin_provider = get_last_email_provider()
    admin_error = None if admin_sent else (get_last_email_error() or "Admin email notification failed.")

    customer_sent = bool(send_customer_enquiry_confirmation(doc))
    customer_provider = get_last_email_provider()
    customer_error = None if customer_sent else (get_last_email_error() or "Customer confirmation email failed.")

    email_status = {
        "admin_notified": admin_sent,
        "customer_confirmed": customer_sent,
    }
    if admin_provider:
        email_status["admin_provider"] = admin_provider
    if customer_provider:
        email_status["customer_provider"] = customer_provider
    if admin_error:
        email_status["admin_error"] = admin_error
    if customer_error:
        email_status["customer_error"] = customer_error

    db.enquiries.update_one(
        {"_id": doc["_id"]},
        {"$set": {"email_status": email_status}},
    )
    doc["email_status"] = email_status

    response_body = {
        "enquiry": _enquiry_data(doc),
        "email_sent": admin_sent,
        "admin_email_sent": admin_sent,
        "customer_email_sent": customer_sent,
    }

    if admin_sent:
        response_body["message"] = "Your enquiry has been submitted successfully."
        if not customer_sent:
            response_body["warning"] = (
                "Your enquiry was submitted, but we could not send a confirmation email to your address."
            )
    else:
        logger.warning(
            "Enquiry %s saved but admin email notification failed: %s",
            doc["_id"],
            admin_error,
        )
        response_body["message"] = (
            "Your enquiry was saved, but the email notification could not be sent right now."
        )
        response_body["warning"] = (
            "Our team can still view your enquiry in the dashboard, though email delivery failed."
        )

    return jsonify(response_body), 201


# Admin checks email configuration / SMTP health without exposing secrets
@bp.route("/api/admin/email-status", methods=["GET"])
@admin_required
def email_status_check():
    cfg = current_app.config
    ok, problems = validate_email_config(cfg)
    smtp_ok, smtp_problems = validate_smtp_config(cfg)
    payload = {
        "configured": ok,
        "problems": problems,
        "warnings": get_email_warnings(cfg),
        "smtp_configured": smtp_ok,
        "smtp_problems": smtp_problems,
        "email_provider": cfg.get("EMAIL_PROVIDER", "auto"),
        "has_resend_api_key": bool(cfg.get("RESEND_API_KEY")),
        "mail_server": cfg.get("MAIL_SERVER") or None,
        "mail_port": cfg.get("MAIL_PORT"),
        "mail_use_tls": bool(cfg.get("MAIL_USE_TLS")),
        "mail_use_ssl": bool(cfg.get("MAIL_USE_SSL")) or cfg.get("MAIL_PORT") == 465,
        "has_mail_username": bool(cfg.get("MAIL_USERNAME")),
        "has_mail_password": bool(cfg.get("MAIL_PASSWORD")),
        "has_sender": bool(cfg.get("MAIL_FROM") or cfg.get("MAIL_USERNAME")),
        "has_admin_email": bool(cfg.get("ADMIN_EMAIL")),
    }
    if request.args.get("verify", "").lower() == "true":
        payload["smtp_check"] = verify_smtp_connection()
    return jsonify(payload), 200


# Admin views all enquiries
@bp.route("/api/admin/enquiries", methods=["GET"])
@admin_required
def list_enquiries():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    query = {}

    if status and status != "All":
        query["status"] = status[:30]

    if search:
        pattern = {"$regex": re.escape(search[:100]), "$options": "i"}
        query["$or"] = [
            {"customer_name": pattern},
            {"email": pattern},
            {"phone": pattern},
            {"product_name": pattern},
        ]

    docs = get_db().enquiries.find(query).sort("created_at", -1)

    return jsonify({
        "enquiries": [_enquiry_data(doc) for doc in docs]
    }), 200


# Admin views a single enquiry
@bp.route("/api/admin/enquiries/<enquiry_id>", methods=["GET"])
@admin_required
def get_enquiry(enquiry_id):
    if not is_valid_object_id(enquiry_id):
        return _error("Enquiry not found.", 404)

    doc = get_db().enquiries.find_one({"_id": ObjectId(enquiry_id)})
    if doc is None:
        return _error("Enquiry not found.", 404)

    return jsonify({"enquiry": _enquiry_data(doc)}), 200


# Admin updates enquiry status
@bp.route("/api/admin/enquiries/<enquiry_id>", methods=["PATCH"])
@admin_required
def update_enquiry(enquiry_id):
    if not is_valid_object_id(enquiry_id):
        return _error("Enquiry not found.", 404)

    db = get_db()
    doc = db.enquiries.find_one({"_id": ObjectId(enquiry_id)})

    if doc is None:
        return _error("Enquiry not found.", 404)

    data = request.get_json(silent=True) or {}
    status = str(data.get("status", "")).strip()

    allowed_statuses = ["New", "In Progress", "Resolved"]

    if status not in allowed_statuses:
        return _error("Invalid enquiry status.", 400)

    db.enquiries.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "status": status,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )

    updated = db.enquiries.find_one({"_id": doc["_id"]})

    return jsonify({
        "message": "Enquiry status updated.",
        "enquiry": _enquiry_data(updated),
    }), 200


# Admin deletes an enquiry
@bp.route("/api/admin/enquiries/<enquiry_id>", methods=["DELETE"])
@admin_required
def delete_enquiry(enquiry_id):
    if not is_valid_object_id(enquiry_id):
        return _error("Enquiry not found.", 404)

    result = get_db().enquiries.delete_one({"_id": ObjectId(enquiry_id)})
    if result.deleted_count == 0:
        return _error("Enquiry not found.", 404)

    return jsonify({"message": "Enquiry deleted."}), 200
