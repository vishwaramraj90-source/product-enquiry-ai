
import re
import logging
import uuid
from datetime import datetime, timezone, timedelta

from bson import ObjectId
from flask import Blueprint, current_app, g, jsonify, request

from .auth import admin_required
from .config import (
    get_email_warnings,
    select_effective_email_provider,
    validate_email_config,
    validate_smtp_config,
)
from .db import get_db
from .security import rate_limit
from .notifications import (
    ADMIN_RECIPIENT,
    create_customer_token,
    create_notification,
    customer_recipient,
    customer_required,
)
from .validation import is_valid_object_id
from .email_service import (
    get_last_email_error,
    get_last_email_provider,
    send_admin_reply_email,
    send_customer_enquiry_confirmation,
    send_customer_message_notification_to_admin,
    send_customer_status_update_email,
    send_new_enquiry_notification,
    send_test_email,
    verify_resend_connection,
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
        "replies": doc.get("replies", []),
        "email_status": doc.get("email_status"),
        "created_at": doc["created_at"].isoformat(),
        "updated_at": doc["updated_at"].isoformat(),
    }


# Customer submits an enquiry
@bp.route("/api/enquiries", methods=["POST"])
@rate_limit("enquiries-create", limit=10, window_seconds=60)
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

    # Create persistent in-app notifications (admin + customer)
    create_notification(
        db,
        recipient=ADMIN_RECIPIENT,
        title=f"New enquiry: {product['name']}",
        message=f"{customer_name} sent an enquiry about {product['name']}.",
        notification_type="enquiry_created",
        related_enquiry_id=str(doc["_id"]),
        customer_name=customer_name,
        customer_email=email,
        product_name=product["name"],
        enquiry_message=message,
        dedupe_key=f"admin:enquiry_created:{doc['_id']}",
    )
    create_notification(
        db,
        recipient=customer_recipient(email),
        title=f"Enquiry submitted: {product['name']}",
        message=f"Your enquiry for {product['name']} has been received. We will follow up soon.",
        notification_type="enquiry_submitted",
        related_enquiry_id=str(doc["_id"]),
        product_name=product["name"],
        enquiry_message=message,
        dedupe_key=f"customer:enquiry_submitted:{doc['_id']}",
    )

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
        "customer_token": create_customer_token(email),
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


# Admin checks email configuration / SMTP & Resend health without exposing secrets
@bp.route("/api/admin/email-status", methods=["GET"])
@admin_required
def email_status_check():
    cfg = current_app.config
    ok, problems = validate_email_config(cfg)
    smtp_ok, smtp_problems = validate_smtp_config(cfg)
    has_resend = bool(cfg.get("RESEND_API_KEY"))
    payload = {
        "configured": ok,
        "problems": problems,
        "warnings": get_email_warnings(cfg),
        "smtp_configured": smtp_ok,
        "smtp_problems": smtp_problems,
        "email_provider": cfg.get("EMAIL_PROVIDER", "auto"),
        "effective_provider": select_effective_email_provider(cfg),
        "is_render": bool(cfg.get("IS_RENDER")),
        "has_resend_api_key": has_resend,
        "resend_from": cfg.get("RESEND_FROM") or None,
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
        if has_resend:
            payload["resend_check"] = verify_resend_connection()
    return jsonify(payload), 200


# Admin sends a live diagnostic test email to ADMIN_EMAIL
@bp.route("/api/admin/email-status/test", methods=["POST"])
@admin_required
def send_diagnostic_test_email():
    result = send_test_email()
    if result["ok"]:
        return jsonify({
            "ok": True,
            "provider": result["provider"],
            "message": f"Test email delivered via {result['provider']}.",
        }), 200
    return jsonify({
        "ok": False,
        "provider": result["provider"],
        "error": result["error"],
    }), 502


# Admin retries failed email notifications for a saved enquiry (never duplicates already-sent ones)
@bp.route("/api/admin/enquiries/<enquiry_id>/resend-email", methods=["POST"])
@admin_required
def resend_enquiry_email(enquiry_id):
    if not is_valid_object_id(enquiry_id):
        return _error("Enquiry not found.", 404)

    db = get_db()
    doc = db.enquiries.find_one({"_id": ObjectId(enquiry_id)})
    if doc is None:
        return _error("Enquiry not found.", 404)

    status = dict(doc.get("email_status") or {})
    admin_sent = bool(status.get("admin_notified"))
    customer_sent = bool(status.get("customer_confirmed"))

    if admin_sent and customer_sent:
        return _error("Emails for this enquiry have already been delivered.", 409)

    if not admin_sent:
        admin_sent = bool(send_new_enquiry_notification(doc))
        status["admin_notified"] = admin_sent
        if admin_sent:
            status["admin_provider"] = get_last_email_provider()
            status.pop("admin_error", None)
        else:
            status["admin_error"] = get_last_email_error() or "Admin email delivery failed."

    if not customer_sent:
        customer_sent = bool(send_customer_enquiry_confirmation(doc))
        status["customer_confirmed"] = customer_sent
        if customer_sent:
            status["customer_provider"] = get_last_email_provider()
            status.pop("customer_error", None)
        else:
            status["customer_error"] = get_last_email_error() or "Customer confirmation email failed."

    db.enquiries.update_one(
        {"_id": doc["_id"]},
        {"$set": {"email_status": status, "updated_at": datetime.now(timezone.utc)}},
    )
    updated = db.enquiries.find_one({"_id": doc["_id"]})

    return jsonify({
        "message": "Notification emails resent." if admin_sent else "Email retry failed.",
        "email_sent": admin_sent,
        "enquiry": _enquiry_data(updated),
    }), 200 if admin_sent else 502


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

    previous_status = doc.get("status")
    now = datetime.now(timezone.utc)

    db.enquiries.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "status": status,
                "updated_at": now,
            }
        },
    )

    updated = db.enquiries.find_one({"_id": doc["_id"]})

    email_sent = None
    if status != previous_status:
        is_resolved = status == "Resolved"
        create_notification(
            db,
            recipient=customer_recipient(updated["email"]),
            title=(
                f"Enquiry Resolved: {updated['product_name']}"
                if is_resolved
                else f"Enquiry Status Updated: {updated['product_name']}"
            ),
            message=(
                f"Your enquiry for {updated['product_name']} has been marked as Resolved."
                if is_resolved
                else f"Your enquiry for {updated['product_name']} is now {status}."
            ),
            notification_type="enquiry_resolved" if is_resolved else "status_updated",
            related_enquiry_id=str(updated["_id"]),
            product_name=updated["product_name"],
            dedupe_key=f"customer:status:{updated['_id']}:{status}:{now.isoformat()}",
        )
        email_sent = bool(send_customer_status_update_email(updated))

    body = {
        "message": "Enquiry status updated.",
        "enquiry": _enquiry_data(updated),
    }
    if email_sent is not None:
        body["email_sent"] = email_sent

    return jsonify(body), 200


# Admin replies to an enquiry
@bp.route("/api/admin/enquiries/<enquiry_id>/reply", methods=["POST"])
@admin_required
def reply_to_enquiry(enquiry_id):
    if not is_valid_object_id(enquiry_id):
        return _error("Enquiry not found.", 404)

    db = get_db()
    doc = db.enquiries.find_one({"_id": ObjectId(enquiry_id)})
    if doc is None:
        return _error("Enquiry not found.", 404)

    data = request.get_json(silent=True) or {}
    reply_text = str(data.get("message", "")).strip()
    new_status = str(data.get("status", "")).strip()

    if not reply_text or len(reply_text) > 2000:
        return _error("Reply message is required (maximum 2000 characters).", 400)

    allowed_statuses = ["New", "In Progress", "Resolved"]
    if new_status and new_status not in allowed_statuses:
        return _error("Invalid enquiry status.", 400)

    now = datetime.now(timezone.utc)
    reply_entry = {
        "id": uuid.uuid4().hex,
        "sender": "admin",
        "message": reply_text,
        "created_at": now.isoformat(),
    }

    update_fields = {"updated_at": now}
    if new_status:
        update_fields["status"] = new_status
    elif doc.get("status") == "New":
        update_fields["status"] = "In Progress"

    db.enquiries.update_one(
        {"_id": doc["_id"]},
        {
            "$push": {"replies": reply_entry},
            "$set": update_fields,
        },
    )
    updated = db.enquiries.find_one({"_id": doc["_id"]})

    create_notification(
        db,
        recipient=customer_recipient(updated["email"]),
        title=f"Reply from Admin: {updated['product_name']}",
        message=reply_text,
        notification_type="admin_reply",
        related_enquiry_id=str(updated["_id"]),
        product_name=updated["product_name"],
        dedupe_key=f"customer:admin_reply:{reply_entry['id']}",
    )

    email_sent = bool(send_admin_reply_email(updated, reply_text))
    email_error = None if email_sent else (get_last_email_error() or "Reply email delivery failed.")

    resp = {
        "message": "Reply sent." if email_sent else "Reply saved, though the email notification could not be sent.",
        "enquiry": _enquiry_data(updated),
        "reply": reply_entry,
        "email_sent": email_sent,
    }
    if email_error:
        resp["email_error"] = email_error

    return jsonify(resp), 200


# Customer views their own enquiries
@bp.route("/api/customer/enquiries", methods=["GET"])
@customer_required
def list_customer_enquiries():
    email = g.customer_claims["email"]
    docs = get_db().enquiries.find({"email": email}).sort("created_at", -1).limit(50)
    return jsonify({
        "enquiries": [_enquiry_data(doc) for doc in docs],
        "customer_email": email,
    }), 200


# Customer sends a follow-up message on their own enquiry
@bp.route("/api/customer/enquiries/<enquiry_id>/messages", methods=["POST"])
@customer_required
@rate_limit("customer-enquiry-messages", limit=20, window_seconds=60)
def customer_followup_message(enquiry_id):
    if not is_valid_object_id(enquiry_id):
        return _error("Enquiry not found.", 404)

    db = get_db()
    email = g.customer_claims["email"]
    doc = db.enquiries.find_one({"_id": ObjectId(enquiry_id), "email": email})
    if doc is None:
        return _error("Enquiry not found.", 404)

    data = request.get_json(silent=True) or {}
    msg_text = str(data.get("message", "")).strip()
    if not msg_text or len(msg_text) > 2000:
        return _error("Message is required (maximum 2000 characters).", 400)

    now = datetime.now(timezone.utc)
    entry = {
        "id": uuid.uuid4().hex,
        "sender": "customer",
        "message": msg_text,
        "created_at": now.isoformat(),
    }

    db.enquiries.update_one(
        {"_id": doc["_id"]},
        {
            "$push": {"replies": entry},
            "$set": {"updated_at": now},
        },
    )
    updated = db.enquiries.find_one({"_id": doc["_id"]})

    create_notification(
        db,
        recipient=ADMIN_RECIPIENT,
        title=f"New message from {updated['customer_name']}",
        message=f"{updated['customer_name']} sent a message about {updated['product_name']}.",
        notification_type="customer_message",
        related_enquiry_id=str(updated["_id"]),
        customer_name=updated["customer_name"],
        customer_email=updated["email"],
        product_name=updated["product_name"],
        enquiry_message=msg_text,
        dedupe_key=f"admin:customer_message:{entry['id']}",
    )

    email_sent = bool(send_customer_message_notification_to_admin(updated, msg_text))

    return jsonify({
        "message": "Message sent.",
        "enquiry": _enquiry_data(updated),
        "reply": entry,
        "email_sent": email_sent,
    }), 201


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
