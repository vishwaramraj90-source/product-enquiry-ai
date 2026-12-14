
import os
import re
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, jsonify, request, send_from_directory

from .auth import admin_required
from .db import get_db
from .uploads import (
    ImageUploadError,
    cleanup_image,
    resolve_image_url,
    store_image,
    validate_image_upload,
)
from .validation import (
    ValidationError,
    clean_image_url,
    clean_product_fields,
    is_valid_object_id,
)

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
        pattern = {
            "$regex": re.escape(search[:100]),
            "$options": "i",
        }
        query["$or"] = [
            {"name": pattern},
            {"description": pattern},
        ]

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
        "image_url": resolve_image_url(doc),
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


def _cleanup_unused_image(db, exclude_id, filename=None, public_id=None):
    """Delete an old local or Cloudinary asset only if no other product uses it."""
    safe_filename = None
    if filename:
        still_used = db.products.count_documents({
            "_id": {"$ne": exclude_id},
            "image_filename": filename,
        })
        if still_used == 0:
            safe_filename = filename

    safe_public_id = None
    if public_id:
        still_used = db.products.count_documents({
            "_id": {"$ne": exclude_id},
            "cloudinary_public_id": public_id,
        })
        if still_used == 0:
            safe_public_id = public_id

    cleanup_image(filename=safe_filename, public_id=safe_public_id)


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
    uploaded_file = request.files.get("image")
    has_file = bool(uploaded_file and uploaded_file.filename)
    raw_image_url = request.form.get("image_url", "")

    try:
        fields = clean_product_fields(request.form)
        image_ext = validate_image_upload(uploaded_file) if has_file else None
        external_url = clean_image_url(raw_image_url) if not has_file else None
        if not has_file and not external_url:
            raise ValidationError({"image": "Please choose an image file."})
    except ValidationError as exc:
        return _error(
            "Please fix the highlighted fields.", 400, exc.errors
        )

    if image_ext is not None:
        try:
            stored = store_image(uploaded_file, image_ext)
        except ImageUploadError as exc:
            return _error(str(exc), 502)
    else:
        stored = {
            "image_url": external_url,
            "cloudinary_public_id": None,
            "image_filename": None,
        }

    now = datetime.now(timezone.utc)
    doc = {
        **fields,
        **stored,
        "created_at": now,
        "updated_at": now,
    }

    try:
        result = get_db().products.insert_one(doc)
    except Exception:
        cleanup_image(
            filename=stored.get("image_filename"),
            public_id=stored.get("cloudinary_public_id"),
        )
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

    new_image = request.files.get("image")
    has_file = bool(new_image and new_image.filename)
    has_image_url_field = "image_url" in request.form

    try:
        fields = clean_product_fields(request.form, partial=True)
        image_ext = validate_image_upload(new_image) if has_file else None
        external_url = (
            clean_image_url(request.form.get("image_url", ""))
            if (not has_file and has_image_url_field)
            else None
        )
    except ValidationError as exc:
        return _error(
            "Please fix the highlighted fields.", 400, exc.errors
        )

    if not fields and image_ext is None and external_url is None:
        return _error("Nothing to update.", 400)

    old_filename = doc.get("image_filename")
    old_public_id = doc.get("cloudinary_public_id")
    stored = None

    if image_ext is not None:
        try:
            stored = store_image(new_image, image_ext)
        except ImageUploadError as exc:
            return _error(str(exc), 502)
        fields.update(stored)
    elif external_url is not None and external_url != doc.get("image_url"):
        fields["image_url"] = external_url
        fields["image_filename"] = None
        fields["cloudinary_public_id"] = None

    if not fields:
        return _error("Nothing to update.", 400)

    fields["updated_at"] = datetime.now(timezone.utc)

    try:
        get_db().products.update_one(
            {"_id": doc["_id"]},
            {"$set": fields}
        )
    except Exception:
        if stored is not None:
            cleanup_image(
                filename=stored.get("image_filename"),
                public_id=stored.get("cloudinary_public_id"),
            )
        raise

    if stored is not None or (external_url is not None and external_url != doc.get("image_url")):
        _cleanup_unused_image(
            get_db(),
            exclude_id=doc["_id"],
            filename=old_filename,
            public_id=old_public_id,
        )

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
    _cleanup_unused_image(
        get_db(),
        exclude_id=doc["_id"],
        filename=doc.get("image_filename"),
        public_id=doc.get("cloudinary_public_id"),
    )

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
                "stock": {"$sum": {"$ifNull": ["$stock", 0]}}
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
                "category": d["category"],
                "image_url": resolve_image_url(d),
            }
            for d in low_docs
        ],
    }), 200
