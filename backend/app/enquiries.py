
import re
import logging
from datetime import datetime, timezone, timedelta

from bson import ObjectId
from flask import Blueprint, jsonify, request

from .auth import admin_required
from .db import get_db
from .validation import is_valid_object_id
from .email_service import (
    send_new_enquiry_notification,
    send_customer_enquiry_confirmation,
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

    if not re.fullmatch(r"[0-9+\-\s()]{7,20}", phone):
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

    # Save enquiry first
    result = db.enquiries.insert_one(doc)
    doc["_id"] = result.inserted_id

    logger.info(
        "Enquiry saved successfully. Customer email: %s",
        email,
    )

    # Send admin notification
    print("\n========== ADMIN EMAIL TEST ==========")
    admin_result = send_new_enquiry_notification(doc)
    print("ADMIN EMAIL RESULT:", admin_result)
    print("========== ADMIN EMAIL TEST END ==========\n")

    # Send customer confirmation
    print("\n========== CUSTOMER EMAIL TEST ==========")
    print("Customer email:", email)
    print("CUSTOMER EMAIL: Starting")

    customer_result = send_customer_enquiry_confirmation(doc)

    print("CUSTOMER EMAIL RESULT:", customer_result)
    print("========== CUSTOMER EMAIL TEST END ==========\n")

    return jsonify({
        "message": "Your enquiry has been submitted successfully.",
        "enquiry": _enquiry_data(doc),
    }), 201


# Admin views all enquiries
@bp.route("/api/admin/enquiries", methods=["GET"])
@admin_required
def list_enquiries():
    docs = get_db().enquiries.find().sort("created_at", -1)

    return jsonify({
        "enquiries": [_enquiry_data(doc) for doc in docs]
    }), 200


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
