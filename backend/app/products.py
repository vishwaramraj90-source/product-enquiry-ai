
import os
import re
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, jsonify, request, send_from_directory

from .auth import admin_required
from .db import get_db
from .uploads import delete_image, image_url, save_image, validate_image_upload
from .validation import ValidationError, clean_product_fields, is_valid_object_id

bp = Blueprint("products", __name__)


def _upload_folder():
    """Resolve the uploads folder used by save_image()."""
    folder = current_app.config.get("UPLOAD_FOLDER")

    if not folder:
        folder = os.path.join(current_app.root_path, "..", "uploads")

    folder = os.path.abspath(folder)
    os.makedirs(folder, exist_ok=True)
    return folder


def _filters_from_request():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    query = {}

    if search:
        query["name"] = {
            "$regex": re.escape(search[:100]),
            "$options": "i"
        }

    if category:
        query["category"] = category[:60]

    return query


def _public_product(doc):
    """Return product fields safe for customers."""
    return {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "description": doc.get("description", ""),
        "category": doc["category"],
        "price": doc["price"],
        "image_url": doc.get("image_url") or image_url(
            doc.get("image_filename")
        ),
    }


def _admin_product(doc):
    data = _public_product(doc)
    data["stock"] = doc.get("stock", 0)
    data["created_at"] = (
        doc["created_at"].isoformat() if doc.get("created_at") else None
    )
    data["updated_at"] = (
        doc["updated_at"].isoformat() if doc.get("updated_at") else None
    )
    return data


def _error(message, status, errors=None):
    body = {"error": message}

    if errors:
        body["errors"] = errors

    return jsonify(body), status


def _find_product_or_none(product_id):
    if not is_valid_object_id(product_id):
        return None

    return get_db().products.find_one({"_id": ObjectId(product_id)})


@bp.route("/uploads/<path:filename>", methods=["GET"])
def serve_upload(filename):
    """Serve uploaded product images."""
    return send_from_directory(_upload_folder(), filename)


# ---------- Public customer endpoints ----------

@bp.route("/api/products", methods=["GET"])
def list_products_public():
    docs = get_db().products.find(
        _filters_from_request()
    ).sort("created_at", -1)

    return jsonify({
        "products": [_public_product(d) for d in docs]
    }), 200


@bp.route("/api/products/<product_id>", methods=["GET"])
def get_product_public(product_id):
    doc = _find_product_or_none(product_id)

    if doc is None:
        return _error("Product not found.", 404)

    return jsonify({"product": _public_product(doc)}), 200


# ---------- Admin endpoints ----------

@bp.route("/api/admin/products", methods=["GET"])
@admin_required
def list_products_admin():
    docs = get_db().products.find(
        _filters_from_request()
    ).sort("created_at", -1)

    return jsonify({
        "products": [_admin_product(d) for d in docs]
    }), 200


@bp.route("/api/admin/products/<product_id>", methods=["GET"])
@admin_required
def get_product_admin(product_id):
    doc = _find_product_or_none(product_id)

    if doc is None:
        return _error("Product not found.", 404)

    return jsonify({"product": _admin_product(doc)}), 200


@bp.route("/api/admin/products", methods=["POST"])
@admin_required
def create_product():
    try:
        fields = clean_product_fields(request.form)
        image_ext = validate_image_upload(request.files.get("image"))
    except ValidationError as exc:
        return _error(
            "Please fix the highlighted fields.", 400, exc.errors
        )

    filename = save_image(request.files["image"], image_ext)
    now = datetime.now(timezone.utc)

    doc = {
        **fields,
        "image_filename": filename,
        "created_at": now,
        "updated_at": now
    }

    try:
        result = get_db().products.insert_one(doc)
    except Exception:
        delete_image(filename)
        raise

    doc["_id"] = result.inserted_id

    return jsonify({
        "message": "Product added.",
        "product": _admin_product(doc)
    }), 201


@bp.route("/api/admin/products/<product_id>", methods=["PUT"])
@admin_required
def update_product(product_id):
    doc = _find_product_or_none(product_id)

    if doc is None:
        return _error("Product not found.", 404)

    try:
        fields = clean_product_fields(request.form, partial=True)
        new_image = request.files.get("image")

        image_ext = (
            validate_image_upload(new_image)
            if new_image and new_image.filename
            else None
        )

    except ValidationError as exc:
        return _error(
            "Please fix the highlighted fields.", 400, exc.errors
        )

    if not fields and image_ext is None:
        return _error("Nothing to update.", 400)

    old_filename = doc.get("image_filename")

    if image_ext is not None:
        new_filename = save_image(new_image, image_ext)
        fields["image_filename"] = new_filename

        # Remove the old Cloudinary URL so the new uploaded image is used.
        fields["image_url"] = None

    fields["updated_at"] = datetime.now(timezone.utc)

    try:
        get_db().products.update_one(
            {"_id": doc["_id"]},
            {"$set": fields}
        )
    except Exception:
        if image_ext is not None:
            delete_image(new_filename)
        raise

    if image_ext is not None and old_filename:
        delete_image(old_filename)

    updated = get_db().products.find_one({"_id": doc["_id"]})

    return jsonify({
        "message": "Product updated.",
        "product": _admin_product(updated)
    }), 200


@bp.route("/api/admin/products/<product_id>", methods=["DELETE"])
@admin_required
def delete_product(product_id):
    doc = _find_product_or_none(product_id)

    if doc is None:
        return _error("Product not found.", 404)

    get_db().products.delete_one({"_id": doc["_id"]})
    delete_image(doc.get("image_filename"))

    return jsonify({"message": "Product deleted."}), 200


@bp.route("/api/admin/stats", methods=["GET"])
@admin_required
def dashboard_stats():
    db = get_db()
    threshold = current_app.config["LOW_STOCK_THRESHOLD"]

    total_products = db.products.count_documents({})

    totals = list(db.products.aggregate([
        {
            "$group": {
                "_id": None,
                "stock": {"$sum": "$stock"}
            }
        }
    ]))

    total_stock = int(totals[0]["stock"]) if totals else 0

    low_docs = list(
        db.products.find({"stock": {"$lte": threshold}})
        .sort("stock", 1)
        .limit(50)
    )

    return jsonify({
        "total_products": total_products,
        "total_stock": total_stock,
        "low_stock_threshold": threshold,
        "low_stock_count": db.products.count_documents({
            "stock": {"$lte": threshold}
        }),
        "low_stock_products": [
            {
                "id": str(d["_id"]),
                "name": d["name"],
                "stock": d.get("stock", 0),
                "category": d["category"]
            }
            for d in low_docs
        ],
    }), 200
