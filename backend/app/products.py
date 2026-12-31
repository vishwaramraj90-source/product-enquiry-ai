import os
import re
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, g, jsonify, request, send_from_directory

from .auth import admin_required
from .comparison import (
    batch_get_product_offers_with_sync,
    fetch_offers_by_product_ids,
    get_product_offers_with_sync,
    record_price_snapshot,
    summarize_offers,
)
from .db import get_db
from .platforms import sync_offers_for_product
from .security import log_admin_activity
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
    brand = request.args.get("brand", "").strip()
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()
    min_rating = request.args.get("min_rating", "").strip()

    query = {}

    if search:
        pattern = {
            "$regex": re.escape(search[:100]),
            "$options": "i",
        }
        query["$or"] = [
            {"name": pattern},
            {"description": pattern},
            {"brand": pattern},
            {"model_number": pattern},
        ]

    if category and category != "All":
        query["category"] = category[:60]

    if brand and brand != "All":
        query["brand"] = {"$regex": f"^{re.escape(brand[:60])}$", "$options": "i"}

    price_filter = {}
    if min_price:
        try:
            price_filter["$gte"] = float(min_price)
        except ValueError:
            pass
    if max_price:
        try:
            price_filter["$lte"] = float(max_price)
        except ValueError:
            pass
    if price_filter:
        query["price"] = price_filter

    if min_rating:
        try:
            query["rating"] = {"$gte": float(min_rating)}
        except ValueError:
            pass

    return query


def _public_product(doc, offer_summary=None, platform_filter=None):
    """Return product fields safe for customers (never exposing internal stock counts)."""
    price = float(doc["price"])
    mrp = float(doc["mrp"]) if doc.get("mrp") else None
    discount_pct = 0
    if mrp and mrp > price:
        discount_pct = round(((mrp - price) / mrp) * 100)

    data = {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "description": doc.get("description", ""),
        "category": doc["category"],
        "price": price,
        "mrp": mrp,
        "discount_pct": discount_pct,
        "brand": doc.get("brand", ""),
        "model_number": doc.get("model_number", ""),
        "rating": doc.get("rating"),
        "review_count": doc.get("review_count", 0),
        "specs": doc.get("specs", {}),
        "variants": doc.get("variants", ["Standard"]),
        "is_trending": bool(doc.get("is_trending", False)),
        "image_url": resolve_image_url(doc),
        "availability": "In stock" if doc.get("stock", 1) > 0 else "Out of stock",
    }
    if offer_summary:
        best = offer_summary.get("best_verified_deal")
        data["lowest_total_price"] = offer_summary["lowest_total_price"]
        data["best_merchant"] = best["merchant_name"] if best else None
        data["best_merchant_slug"] = best["merchant_slug"] if best else None
        data["best_deal_url"] = best.get("product_url") if best else None
        data["best_deal_url_label"] = best.get("url_label") if best else None
        data["best_deal_is_search_url"] = bool(best.get("is_search_url", False)) if best else False
        data["best_deal_is_demo"] = bool(best.get("is_demo", False)) if best else False
        data["best_deal_label"] = offer_summary.get("best_deal_label")
        data["best_deal_match_label"] = best.get("match_label") if best else None
        data["best_deal_last_updated"] = best.get("last_updated") if best else None
        data["price_unavailable"] = bool(offer_summary.get("price_unavailable", False))
        data["verified_offer_count"] = offer_summary.get("verified_offer_count", 0)
        data["data_status"] = offer_summary.get("data_status")
        data["offer_count"] = offer_summary["offer_count"]
        data["available_platforms"] = [
            {
                "slug": o["merchant_slug"],
                "name": o["merchant_name"],
                "price": o["price"],
                "delivery_charge": o["delivery_charge"],
                "total_price": o["total_price"],
                "availability": o["availability"],
                "product_url": o.get("product_url", ""),
                "url_type": o.get("url_type"),
                "is_search_url": bool(o.get("is_search_url", False)),
                "url_label": o.get("url_label"),
                "variant_key": o.get("variant_key", "Standard"),
                "is_demo": bool(o.get("is_demo", False)),
                "is_expired": bool(o.get("is_expired", False)),
                "is_unavailable": bool(o.get("is_unavailable", False)),
                "is_verified": bool(o.get("is_verified", False)),
                "exact_match": bool(o.get("exact_match", False)),
                "match_label": o.get("match_label"),
                "price_status": o.get("price_status"),
                "source_label": o.get("source_label"),
                "last_updated": o.get("last_updated"),
            }
            for o in offer_summary.get("offers", [])
        ]

        if platform_filter and platform_filter != "all":
            plat_offers = [
                o for o in offer_summary.get("offers", [])
                if o["merchant_slug"] == platform_filter
            ]
            plat_in_stock = [
                o for o in plat_offers if str(o.get("availability", "")).lower() == "in stock"
            ]
            selected_offer = (
                plat_in_stock[0] if plat_in_stock else (plat_offers[0] if plat_offers else None)
            )
            if selected_offer:
                data["platform_offer"] = selected_offer
                plat_discount = 0
                if mrp and mrp > selected_offer["total_price"]:
                    plat_discount = round(((mrp - selected_offer["total_price"]) / mrp) * 100)
                data["platform_discount_pct"] = plat_discount
    return data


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

def _ensure_missing_catalog_offers(db, config):
    """Lazily populate adapter offers only for catalog products that have zero offer records."""
    seeded_pids = {str(pid) for pid in db.product_offers.distinct("product_id") if pid}
    seeded_oids = [ObjectId(pid) for pid in seeded_pids if is_valid_object_id(pid)]
    missing_query = {"_id": {"$nin": seeded_oids}} if seeded_oids else {}
    for d in db.products.find(missing_query):
        if str(d["_id"]) not in seeded_pids:
            sync_offers_for_product(db, d, config, only_missing=True)


@bp.route("/api/products", methods=["GET"])
def list_products_public():
    db = get_db()
    _ensure_missing_catalog_offers(db, current_app.config)

    query = _filters_from_request()
    platform_filter = request.args.get("platform", "").strip().lower()
    is_specific_platform = bool(platform_filter and platform_filter != "all")
    sort_mode = request.args.get("sort", "newest").strip().lower()

    # When filtering by a specific platform, evaluate min/max price against that platform's offer price.
    platform_price_bounds = query.pop("price", None) if is_specific_platform else None

    docs = list(db.products.find(query).sort("created_at", -1))

    matching_ids = None
    if is_specific_platform:
        matching_ids = {
            o["product_id"]
            for o in db.product_offers.find({"merchant_slug": platform_filter}, {"product_id": 1})
        }
        docs = [d for d in docs if str(d["_id"]) in matching_ids]

    offers_by_product = fetch_offers_by_product_ids(db, [str(d["_id"]) for d in docs])

    enriched = []
    for d in docs:
        offers = offers_by_product.get(str(d["_id"]), [])
        summary = summarize_offers(d, offers) if offers else None
        item = _public_product(
            d,
            offer_summary=summary,
            platform_filter=platform_filter if is_specific_platform else None,
        )
        if platform_price_bounds:
            effective = (
                item["platform_offer"]["total_price"]
                if item.get("platform_offer")
                else item["price"]
            )
            if "$gte" in platform_price_bounds and effective < platform_price_bounds["$gte"]:
                continue
            if "$lte" in platform_price_bounds and effective > platform_price_bounds["$lte"]:
                continue
        enriched.append(item)

    def _effective_price(p):
        if is_specific_platform and p.get("platform_offer"):
            return p["platform_offer"]["total_price"]
        return p.get("lowest_total_price") or p["price"]

    def _effective_discount(p):
        if is_specific_platform and p.get("platform_discount_pct") is not None:
            return p["platform_discount_pct"]
        return p.get("discount_pct") or 0

    if sort_mode == "lowest_price":
        enriched.sort(key=_effective_price)
    elif sort_mode == "highest_price":
        enriched.sort(key=_effective_price, reverse=True)
    elif sort_mode == "popularity":
        enriched.sort(
            key=lambda p: (
                p.get("rating") or 0,
                p.get("review_count") or 0,
                1 if p.get("is_trending") else 0,
            ),
            reverse=True,
        )
    elif sort_mode == "discount":
        enriched.sort(key=_effective_discount, reverse=True)

    # Optional pagination
    total = len(enriched)
    page_raw = request.args.get("page")
    limit_raw = request.args.get("limit")
    if page_raw or limit_raw:
        try:
            page = max(1, int(page_raw or 1))
            limit = min(max(1, int(limit_raw or 12)), 100)
        except ValueError:
            page, limit = 1, 12
        start = (page - 1) * limit
        paged = enriched[start:start + limit]
        total_pages = max(1, (total + limit - 1) // limit)
    else:
        page, limit, total_pages = 1, total or 12, 1
        paged = enriched

    # Derive brand & category facets from actual available products (scoped to platform when chosen)
    facet_docs = list(db.products.find({}, {"brand": 1, "category": 1}))
    if is_specific_platform and matching_ids is not None:
        facet_docs = [d for d in facet_docs if str(d["_id"]) in matching_ids]

    brands = sorted({d.get("brand", "") for d in facet_docs if d.get("brand")})
    categories = sorted({d.get("category", "") for d in facet_docs if d.get("category")})

    return jsonify({
        "products": paged,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "platform": platform_filter if is_specific_platform else "all",
        "facets": {
            "brands": brands,
            "categories": categories,
        },
    }), 200


@bp.route("/api/products/suggestions", methods=["GET"])
def product_suggestions():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"suggestions": []}), 200
    pattern = {"$regex": re.escape(q[:60]), "$options": "i"}
    docs = list(
        get_db().products.find(
            {"$or": [{"name": pattern}, {"brand": pattern}, {"category": pattern}]},
            {"name": 1, "category": 1, "brand": 1, "price": 1, "image_url": 1, "image_filename": 1},
        ).limit(8)
    )
    return jsonify({
        "suggestions": [
            {
                "id": str(d["_id"]),
                "name": d["name"],
                "brand": d.get("brand", ""),
                "category": d["category"],
                "price": float(d["price"]),
                "image_url": resolve_image_url(d),
            }
            for d in docs
        ]
    }), 200


@bp.route("/api/categories", methods=["GET"])
def list_categories():
    db = get_db()
    _ensure_missing_catalog_offers(db, current_app.config)

    platform_filter = request.args.get("platform", "").strip().lower()
    is_specific_platform = bool(platform_filter and platform_filter != "all")

    docs = list(db.products.find({}, {"_id": 1, "category": 1}))
    if is_specific_platform:
        matching_ids = {
            o["product_id"]
            for o in db.product_offers.find({"merchant_slug": platform_filter}, {"product_id": 1})
        }
        docs = [d for d in docs if str(d["_id"]) in matching_ids]

    counts = {}
    for d in docs:
        cat = str(d.get("category") or "").strip()
        if cat:
            counts[cat] = counts.get(cat, 0) + 1

    categories = [
        {
            "name": name,
            "slug": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
            "product_count": count,
        }
        for name, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))
    ]
    return jsonify({
        "categories": categories,
        "platform": platform_filter if is_specific_platform else "all",
    }), 200


@bp.route("/api/deals", methods=["GET"])
def list_deals():
    db = get_db()
    deal_type = request.args.get("type", "best").strip().lower()
    docs = list(db.products.find({}).sort("created_at", -1))
    offers_by_product = batch_get_product_offers_with_sync(db, docs, current_app.config)

    items = []
    for d in docs:
        offers = offers_by_product.get(str(d["_id"]), [])
        summary = summarize_offers(d, offers)
        item = _public_product(d, offer_summary=summary)
        item["verified_savings"] = summary["verified_savings"]
        item["best_verified_deal"] = summary["best_verified_deal"]
        items.append(item)

    if deal_type == "trending":
        items.sort(
            key=lambda x: (1 if x.get("is_trending") else 0, x.get("rating") or 0, x.get("verified_savings") or 0),
            reverse=True,
        )
    else:
        items.sort(
            key=lambda x: (x.get("verified_savings") or 0, x.get("discount_pct") or 0),
            reverse=True,
        )

    return jsonify({"deals": items[:24], "type": deal_type}), 200


@bp.route("/api/products/<product_id>", methods=["GET"])
def get_product_public(product_id):
    doc = _find_product_or_none(product_id)

    if doc is None:
        return _error("Product not found.", 404)

    db = get_db()
    offers = get_product_offers_with_sync(db, doc, current_app.config)
    summary = summarize_offers(doc, offers)
    product_payload = _public_product(doc, offer_summary=summary)
    product_payload["offers"] = summary["offers"]
    product_payload["rejected_offers"] = summary.get("rejected_offers", [])
    product_payload["marketplace_coverage"] = summary.get("marketplace_coverage", [])
    product_payload["cheapest_verified_offer"] = summary.get("cheapest_verified_offer")
    product_payload["best_verified_deal"] = summary["best_verified_deal"]
    product_payload["verified_savings"] = summary["verified_savings"]
    product_payload["savings_basis"] = summary.get("savings_basis", "none")

    return jsonify({"product": product_payload}), 200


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

    db = get_db()
    try:
        result = db.products.insert_one(doc)
    except Exception:
        cleanup_image(
            filename=stored.get("image_filename"),
            public_id=stored.get("cloudinary_public_id"),
        )
        raise

    doc["_id"] = result.inserted_id
    record_price_snapshot(db, str(doc["_id"]), doc["price"], merchant_slug="catalog", merchant_name="Catalog")
    sync_offers_for_product(db, doc, current_app.config, only_missing=True)
    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="create_product",
        target_type="product",
        target_id=str(doc["_id"]),
        details=doc["name"],
    )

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

    db = get_db()
    try:
        db.products.update_one(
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
            db,
            exclude_id=doc["_id"],
            filename=old_filename,
            public_id=old_public_id,
        )

    updated = db.products.find_one({"_id": doc["_id"]})

    if "price" in fields and float(fields["price"]) != float(doc.get("price") or 0):
        record_price_snapshot(db, str(doc["_id"]), fields["price"], merchant_slug="catalog", merchant_name="Catalog")
        from .wishlist_alerts import check_price_alerts
        check_price_alerts(db, product_id=str(doc["_id"]))

    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="update_product",
        target_type="product",
        target_id=str(doc["_id"]),
        details=updated["name"],
    )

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

    db = get_db()
    db.products.delete_one({"_id": doc["_id"]})
    db.product_offers.delete_many({"product_id": str(doc["_id"])})
    _cleanup_unused_image(
        db,
        exclude_id=doc["_id"],
        filename=doc.get("image_filename"),
        public_id=doc.get("cloudinary_public_id"),
    )
    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="delete_product",
        target_type="product",
        target_id=str(doc["_id"]),
        details=doc["name"],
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
