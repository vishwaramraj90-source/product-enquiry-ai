import re
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, g, jsonify, request

from .auth import admin_required
from .db import get_db
from .platforms import ensure_default_merchants, get_platform_statuses, sync_offers_for_product
from .security import log_admin_activity
from .uploads import resolve_image_url
from .validation import is_valid_object_id
from .wishlist_alerts import check_price_alerts

bp = Blueprint("comparison", __name__)


def _serialize_offer(doc):
    return {
        "id": str(doc.get("_id", "")),
        "product_id": doc.get("product_id", ""),
        "merchant_slug": doc["merchant_slug"],
        "merchant_name": doc["merchant_name"],
        "price": float(doc["price"]),
        "delivery_charge": float(doc.get("delivery_charge", 0.0)),
        "total_price": float(doc.get("total_price", doc["price"])),
        "availability": doc.get("availability", "In stock"),
        "product_url": doc.get("product_url", ""),
        "variant_key": doc.get("variant_key", "Standard"),
        "is_demo": bool(doc.get("is_demo", False)),
        "source": doc.get("source", "admin"),
        "last_updated": doc["last_updated"].isoformat() if doc.get("last_updated") else None,
    }


def _normalize_match_token(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").strip().lower())


def match_product_offers(product_doc, offers, variant_key=None):
    """Filter and match offers accurately, never conflating different variants."""
    requested_variant = _normalize_match_token(variant_key) if variant_key else None
    matched = []
    for offer in offers:
        offer_variant = _normalize_match_token(offer.get("variant_key") or "Standard")
        if requested_variant and offer_variant and offer_variant != requested_variant:
            continue
        matched.append(offer)

    # Sort available offers by lowest total_price first, out-of-stock last
    matched.sort(
        key=lambda o: (
            0 if str(o.get("availability", "")).lower() == "in stock" else 1,
            float(o.get("total_price", o.get("price", 0))),
        )
    )
    return matched


def summarize_offers(product_doc, offers, variant_key=None):
    """Compute best verified deal and legitimate savings without fabricating discounts."""
    matched = match_product_offers(product_doc, offers, variant_key=variant_key)
    serialized = [_serialize_offer(o) for o in matched]
    in_stock = [o for o in serialized if o["availability"].lower() == "in stock"]
    best = in_stock[0] if in_stock else (serialized[0] if serialized else None)

    savings = 0.0
    highest_in_stock = max((o["total_price"] for o in in_stock), default=0.0)
    if best and highest_in_stock > best["total_price"]:
        savings = round(highest_in_stock - best["total_price"], 2)
    else:
        mrp = product_doc.get("mrp")
        if best and mrp and float(mrp) > best["total_price"]:
            savings = round(float(mrp) - best["total_price"], 2)

    return {
        "offers": serialized,
        "best_verified_deal": best,
        "lowest_total_price": best["total_price"] if best else float(product_doc.get("price") or 0),
        "verified_savings": savings,
        "offer_count": len(serialized),
        "contains_demo_offers": any(o["is_demo"] for o in serialized),
    }


def record_price_snapshot(db, product_id, price, merchant_slug="catalog", merchant_name="Catalog", is_demo=False):
    """Persist a historical price snapshot into price_history."""
    now = datetime.now(timezone.utc)
    doc = {
        "product_id": str(product_id),
        "merchant_slug": merchant_slug,
        "merchant_name": merchant_name,
        "price": round(float(price), 2),
        "is_demo": bool(is_demo),
        "recorded_at": now,
    }
    db.price_history.insert_one(doc)
    return doc


def get_product_offers_with_sync(db, product_doc, config):
    pid = str(product_doc["_id"])
    offers = list(db.product_offers.find({"product_id": pid}))
    if not offers:
        offers = sync_offers_for_product(db, product_doc, config, only_missing=True)
        offers = list(db.product_offers.find({"product_id": pid}))
    return offers


def get_price_history_summary(db, product_doc):
    """Return actual recorded price history and verified min/max/previous stats."""
    pid = str(product_doc["_id"])
    records = list(db.price_history.find({"product_id": pid}).sort("recorded_at", 1).limit(365))
    if not records:
        # Record a single baseline snapshot of the current actual catalog price (never fake past history)
        baseline = record_price_snapshot(
            db,
            pid,
            product_doc["price"],
            merchant_slug="catalog",
            merchant_name="Verified Catalog",
            is_demo=False,
        )
        records = [baseline]

    prices = [float(r["price"]) for r in records]
    current_price = prices[-1]
    previous_price = prices[-2] if len(prices) >= 2 else None
    min_recorded = min(prices)
    max_recorded = max(prices)

    return {
        "product_id": pid,
        "product_name": product_doc["name"],
        "current_price": current_price,
        "previous_price": previous_price,
        "min_recorded_price": min_recorded,
        "max_recorded_price": max_recorded,
        "last_updated": records[-1]["recorded_at"].isoformat(),
        "records": [
            {
                "price": float(r["price"]),
                "merchant_slug": r.get("merchant_slug", "catalog"),
                "merchant_name": r.get("merchant_name", "Catalog"),
                "is_demo": bool(r.get("is_demo", False)),
                "recorded_at": r["recorded_at"].isoformat(),
            }
            for r in records
        ],
    }


@bp.route("/api/products/<product_id>/compare", methods=["GET"])
def compare_single_product(product_id):
    if not is_valid_object_id(product_id):
        return jsonify({"error": "Product not found."}), 404
    db = get_db()
    doc = db.products.find_one({"_id": ObjectId(product_id)})
    if not doc:
        return jsonify({"error": "Product not found."}), 404

    variant = request.args.get("variant", "").strip() or None
    offers = get_product_offers_with_sync(db, doc, current_app.config)
    summary = summarize_offers(doc, offers, variant_key=variant)

    return jsonify({
        "product": {
            "id": str(doc["_id"]),
            "name": doc["name"],
            "brand": doc.get("brand", ""),
            "model_number": doc.get("model_number", ""),
            "category": doc["category"],
            "price": float(doc["price"]),
            "mrp": doc.get("mrp"),
            "specs": doc.get("specs", {}),
            "variants": doc.get("variants", ["Standard"]),
            "image_url": resolve_image_url(doc),
        },
        **summary,
    }), 200


@bp.route("/api/compare", methods=["GET"])
def compare_multiple_products():
    raw_ids = request.args.get("ids", "").strip()
    ids = [i.strip() for i in raw_ids.split(",") if i.strip()][:4]
    if not ids:
        return jsonify({"items": []}), 200

    db = get_db()
    items = []
    for pid in ids:
        if not is_valid_object_id(pid):
            continue
        doc = db.products.find_one({"_id": ObjectId(pid)})
        if not doc:
            continue
        offers = get_product_offers_with_sync(db, doc, current_app.config)
        summary = summarize_offers(doc, offers)
        items.append({
            "id": str(doc["_id"]),
            "name": doc["name"],
            "brand": doc.get("brand", ""),
            "model_number": doc.get("model_number", ""),
            "category": doc["category"],
            "price": float(doc["price"]),
            "mrp": doc.get("mrp"),
            "rating": doc.get("rating"),
            "specs": doc.get("specs", {}),
            "variants": doc.get("variants", ["Standard"]),
            "image_url": resolve_image_url(doc),
            **summary,
        })

    # Compute spec comparison keys across compared products
    all_spec_keys = sorted({k for item in items for k in (item.get("specs") or {}).keys()})
    return jsonify({"items": items, "spec_keys": all_spec_keys}), 200


@bp.route("/api/products/<product_id>/price-history", methods=["GET"])
def product_price_history(product_id):
    if not is_valid_object_id(product_id):
        return jsonify({"error": "Product not found."}), 404
    db = get_db()
    doc = db.products.find_one({"_id": ObjectId(product_id)})
    if not doc:
        return jsonify({"error": "Product not found."}), 404

    return jsonify(get_price_history_summary(db, doc)), 200


@bp.route("/api/platforms", methods=["GET"])
def public_platforms():
    db = get_db()
    statuses = get_platform_statuses(db, current_app.config)
    return jsonify({"platforms": statuses}), 200


# ---------- Admin Offer, Price & Snapshot Management ----------

@bp.route("/api/admin/products/<product_id>/offers", methods=["GET"])
@admin_required
def admin_list_offers(product_id):
    if not is_valid_object_id(product_id):
        return jsonify({"error": "Product not found."}), 404
    db = get_db()
    doc = db.products.find_one({"_id": ObjectId(product_id)})
    if not doc:
        return jsonify({"error": "Product not found."}), 404
    offers = get_product_offers_with_sync(db, doc, current_app.config)
    return jsonify({"offers": [_serialize_offer(o) for o in offers]}), 200


@bp.route("/api/admin/products/<product_id>/offers", methods=["POST"])
@admin_required
def admin_upsert_offer(product_id):
    if not is_valid_object_id(product_id):
        return jsonify({"error": "Product not found."}), 404
    db = get_db()
    doc = db.products.find_one({"_id": ObjectId(product_id)})
    if not doc:
        return jsonify({"error": "Product not found."}), 404

    data = request.get_json(silent=True) or {}
    ensure_default_merchants(db)

    merchant_slug = str(data.get("merchant_slug", "")).strip().lower()
    if not merchant_slug:
        return jsonify({"error": "Select a merchant platform."}), 400
    merchant = db.merchants.find_one({"slug": merchant_slug})
    merchant_name = str(data.get("merchant_name") or (merchant["name"] if merchant else merchant_slug.title())).strip()

    try:
        price = round(float(data.get("price")), 2)
        delivery = round(float(data.get("delivery_charge", 0) or 0), 2)
        if price <= 0 or delivery < 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Enter valid price and delivery charge."}), 400

    availability = str(data.get("availability", "In stock")).strip()
    if availability not in ("In stock", "Out of stock"):
        return jsonify({"error": "Availability must be 'In stock' or 'Out of stock'."}), 400

    variant_key = str(data.get("variant_key", "Standard")).strip() or "Standard"
    product_url = str(data.get("product_url", "")).strip()
    is_demo = bool(data.get("is_demo", False))
    now = datetime.now(timezone.utc)

    offer_doc = {
        "product_id": product_id,
        "merchant_slug": merchant_slug,
        "merchant_name": merchant_name,
        "price": price,
        "delivery_charge": delivery,
        "total_price": round(price + delivery, 2),
        "availability": availability,
        "product_url": product_url,
        "variant_key": variant_key,
        "is_demo": is_demo,
        "source": "admin_verified" if not is_demo else "demo_adapter",
        "last_updated": now,
    }

    db.product_offers.update_one(
        {"product_id": product_id, "merchant_slug": merchant_slug, "variant_key": variant_key},
        {"$set": offer_doc},
        upsert=True,
    )

    # Record price history snapshot & evaluate price alerts
    record_price_snapshot(
        db,
        product_id,
        offer_doc["total_price"],
        merchant_slug=merchant_slug,
        merchant_name=merchant_name,
        is_demo=is_demo,
    )
    alerts_triggered = check_price_alerts(db, product_id=product_id)

    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="upsert_offer",
        target_type="product_offer",
        target_id=product_id,
        details=f"{merchant_name} ({variant_key}) = ₹{offer_doc['total_price']}",
    )

    updated_offers = list(db.product_offers.find({"product_id": product_id}))
    return jsonify({
        "message": "Merchant offer saved.",
        "offer": _serialize_offer(offer_doc),
        "summary": summarize_offers(doc, updated_offers),
        "alerts_triggered": alerts_triggered,
    }), 200


@bp.route("/api/admin/price-snapshots/run", methods=["POST"])
@admin_required
def admin_run_price_snapshots():
    db = get_db()
    products = list(db.products.find({}))
    snapshots_created = 0
    alerts_triggered = 0

    for doc in products:
        pid = str(doc["_id"])
        offers = get_product_offers_with_sync(db, doc, current_app.config)
        summary = summarize_offers(doc, offers)
        best = summary.get("best_verified_deal")
        snap_price = best["total_price"] if best else float(doc["price"])
        record_price_snapshot(
            db,
            pid,
            snap_price,
            merchant_slug=best["merchant_slug"] if best else "catalog",
            merchant_name=best["merchant_name"] if best else "Catalog",
            is_demo=best["is_demo"] if best else False,
        )
        snapshots_created += 1
        alerts_triggered += check_price_alerts(db, product_id=pid)

    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="run_price_snapshots",
        target_type="price_history",
        details=f"Recorded {snapshots_created} snapshots; triggered {alerts_triggered} alerts",
    )
    return jsonify({
        "message": "Price snapshots recorded.",
        "snapshots_created": snapshots_created,
        "alerts_triggered": alerts_triggered,
    }), 200
