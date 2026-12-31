from collections import defaultdict
import math
import re
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, g, jsonify, request

from .ai_modules.matching import classify_product_url, evaluate_offer_match
from .auth import admin_required
from .db import get_db
from .platforms import (
    ADAPTERS,
    DEFAULT_PLATFORMS,
    ensure_default_merchants,
    get_platform_statuses,
    sync_offers_for_product,
)
from .platforms.base import (
    EXPIRED_PRICE_LABEL,
    PRICE_UNAVAILABLE_LABEL,
    is_offer_expired,
    offer_source_label,
)
from .security import log_admin_activity
from .uploads import resolve_image_url
from .validation import ValidationError, clean_image_url, is_valid_object_id

bp = Blueprint("comparison", __name__)


def _safe_price_and_delivery(doc):
    raw_price = doc.get("price")
    if raw_price is None or doc.get("is_unavailable") or str(doc.get("source") or "").lower() == "unavailable":
        return None, None, None
    try:
        price = float(raw_price)
    except (TypeError, ValueError):
        return None, None, None
    if not math.isfinite(price) or price <= 0:
        return None, None, None
    price = round(price, 2)
    raw_delivery = doc.get("delivery_charge", 0.0)
    try:
        delivery = float(raw_delivery or 0.0)
        if not math.isfinite(delivery) or delivery < 0:
            delivery = 0.0
    except (TypeError, ValueError):
        delivery = 0.0
    delivery = round(delivery, 2)
    return price, delivery, round(price + delivery, 2)


def _max_price_age_hours():
    try:
        return max(1, int(current_app.config.get("PLATFORM_PRICE_MAX_AGE_HOURS", 24)))
    except RuntimeError:
        return 24


def _serialize_offer(doc, product_doc=None, requested_variant=None):
    price, delivery, total_price = _safe_price_and_delivery(doc)
    is_demo = bool(doc.get("is_demo", False))
    source = str(doc.get("source") or ("demo_adapter" if is_demo else "admin"))
    merchant_slug = doc["merchant_slug"]
    product_url = str(doc.get("product_url") or "").strip()
    url_meta = classify_product_url(product_url, merchant_slug)

    last_updated = doc.get("last_updated")
    is_unavailable = price is None or str(doc.get("availability") or "").lower() == "price unavailable"
    is_expired = bool(
        not is_demo
        and not is_unavailable
        and last_updated
        and is_offer_expired(last_updated, max_age_hours=_max_price_age_hours())
    )

    if product_doc is not None:
        match_eval = evaluate_offer_match(product_doc, doc, requested_variant=requested_variant)
        exact_match = bool(match_eval["exact_match"])
        match_score_val = match_eval["score"]
        match_confidence = match_eval["confidence"]
        match_label = match_eval["confidence_label"]
        match_conflicts = match_eval["conflicts"]
        match_reasons = match_eval["match_reasons"]
    else:
        exact_match = bool(doc.get("exact_match", not is_demo))
        match_score_val = doc.get("match_score")
        match_confidence = doc.get("match_confidence") or ("demo" if is_demo else ("high" if exact_match else "mismatch"))
        match_label = doc.get("match_label") or ("Demo Estimate" if is_demo else ("Exact Match" if exact_match else "No exact match found."))
        match_conflicts = list(doc.get("match_conflicts") or [])
        match_reasons = []

    is_mismatch = bool(match_confidence == "mismatch" or (match_conflicts and "insufficient_exact_identifiers" not in match_conflicts))
    if is_unavailable:
        price_status = "unavailable"
        source_label = PRICE_UNAVAILABLE_LABEL
    elif is_mismatch:
        price_status = "mismatch"
        source_label = "No exact match found."
    elif is_expired:
        price_status = "expired"
        source_label = EXPIRED_PRICE_LABEL
    elif is_demo:
        price_status = "demo_estimate"
        source_label = doc.get("source_label") or offer_source_label(source, True)
    else:
        price_status = "verified"
        source_label = doc.get("source_label") or offer_source_label(source, False)

    is_verified = bool(price_status == "verified" and exact_match and not is_demo)
    serialized = {
        "id": str(doc.get("_id", "")),
        "product_id": doc.get("product_id", ""),
        "merchant_slug": merchant_slug,
        "merchant_name": doc["merchant_name"],
        "price": price,
        "delivery_charge": delivery,
        "total_price": total_price,
        "delivery_known": not bool(doc.get("delivery_estimated", False)) and delivery is not None,
        "availability": PRICE_UNAVAILABLE_LABEL if is_unavailable else doc.get("availability", "In stock"),
        "product_url": product_url,
        "url_type": doc.get("url_type") or url_meta["url_type"],
        "is_search_url": bool(doc.get("is_search_url", url_meta["is_search_url"])),
        "url_label": doc.get("url_label") or url_meta["url_label"],
        "variant_key": str(doc.get("variant_key") or "Standard").strip() or "Standard",
        "is_demo": is_demo,
        "is_expired": is_expired,
        "is_unavailable": is_unavailable,
        "is_verified": is_verified,
        "exact_match": exact_match,
        "match_score": match_score_val,
        "match_confidence": match_confidence,
        "match_label": match_label,
        "price_status": price_status,
        "source": source,
        "source_label": source_label,
        "last_updated": last_updated.isoformat() if isinstance(last_updated, datetime) else (str(last_updated) if last_updated else None),
    }
    if match_conflicts:
        serialized["match_conflicts"] = match_conflicts
    if match_reasons:
        serialized["match_reasons"] = match_reasons
    for optional_key in ("fallback_reason", "sku", "brand", "model_number", "matched_title", "size", "color"):
        if doc.get(optional_key):
            serialized[optional_key] = doc[optional_key]
    if doc.get("delivery_estimated") is not None:
        serialized["delivery_estimated"] = bool(doc["delivery_estimated"])
    return serialized


def _normalize_match_token(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").strip().lower())


def _build_marketplace_coverage(product_doc, serialized_offers, rejected_offers):
    """Build per-marketplace exact-match coverage for Amazon, Flipkart, Meesho, and Myntra."""
    by_slug = {}
    for offer in serialized_offers:
        slug = offer["merchant_slug"]
        existing = by_slug.get(slug)
        if not existing:
            by_slug[slug] = offer
            continue
        # Prefer fresh verified in-stock exact match over demo/expired/unavailable
        rank = lambda o: (
            0 if o["price_status"] == "verified" and str(o["availability"]).lower() == "in stock" else
            1 if o["price_status"] == "verified" else
            2 if o["price_status"] == "demo_estimate" else
            3 if o["price_status"] == "expired" else 4,
            o["total_price"] if o["total_price"] is not None else float("inf"),
        )
        if rank(offer) < rank(existing):
            by_slug[slug] = offer

    rejected_by_slug = {o["merchant_slug"]: o for o in rejected_offers}
    coverage = []
    for meta in DEFAULT_PLATFORMS:
        slug = meta["slug"]
        name = meta["name"]
        adapter = ADAPTERS.get(slug)
        search_url = adapter.search_url(product_doc) if adapter else ""
        offer = by_slug.get(slug)
        if offer:
            if offer["price_status"] == "verified":
                status, label = "verified", "Verified Offer"
            elif offer["price_status"] == "demo_estimate":
                status, label = "demo_estimate", "Demo Estimate"
            elif offer["price_status"] == "expired":
                status, label = "expired", EXPIRED_PRICE_LABEL
            else:
                status, label = "price_unavailable", PRICE_UNAVAILABLE_LABEL
            coverage.append({
                "merchant_slug": slug,
                "merchant_name": name,
                "status": status,
                "status_label": label,
                "matched": status in ("verified", "demo_estimate", "expired"),
                "exact_match": offer["exact_match"],
                "match_label": offer["match_label"],
                "offer": offer,
                "search_url": search_url,
                "search_label": f"Search on {name}",
            })
        elif slug in rejected_by_slug:
            coverage.append({
                "merchant_slug": slug,
                "merchant_name": name,
                "status": "no_exact_match",
                "status_label": "No exact match found.",
                "matched": False,
                "exact_match": False,
                "match_label": "No exact match found.",
                "match_conflicts": rejected_by_slug[slug].get("match_conflicts", []),
                "offer": None,
                "search_url": search_url,
                "search_label": f"Search on {name}",
            })
        else:
            coverage.append({
                "merchant_slug": slug,
                "merchant_name": name,
                "status": "no_exact_match",
                "status_label": "No exact match found.",
                "matched": False,
                "exact_match": False,
                "match_label": "No exact match found.",
                "offer": None,
                "search_url": search_url,
                "search_label": f"Search on {name}",
            })
    return coverage


def match_product_offers(product_doc, offers, variant_key=None):
    """Filter and match offers accurately by variant & exact product match, sorting verified first."""
    requested_variant = _normalize_match_token(variant_key) if variant_key else None
    matched = []
    for offer in offers:
        offer_variant = _normalize_match_token(offer.get("variant_key") or "Standard")
        if requested_variant and offer_variant != requested_variant:
            continue
        evaluation = evaluate_offer_match(product_doc, offer, requested_variant=variant_key)
        hard_conflict = any(
            c != "insufficient_exact_identifiers" for c in evaluation.get("conflicts", [])
        )
        if hard_conflict:
            continue
        matched.append(offer)

    # Sort fresh verified in-stock lowest total_price first, then demo, then expired/out-of-stock/unavailable
    def _sort_key(o):
        price, _, total = _safe_price_and_delivery(o)
        is_demo = bool(o.get("is_demo", False))
        is_unavail = price is None
        is_expired = bool(
            not is_demo
            and not is_unavail
            and o.get("last_updated")
            and is_offer_expired(o.get("last_updated"), max_age_hours=_max_price_age_hours())
        )
        in_stock = str(o.get("availability", "")).lower() == "in stock"
        if not is_unavail and not is_expired and not is_demo and in_stock:
            tier = 0
        elif not is_unavail and is_demo and in_stock:
            tier = 1
        elif not is_unavail and not is_expired and not is_demo:
            tier = 2
        elif not is_unavail and is_demo:
            tier = 3
        elif is_expired:
            tier = 4
        else:
            tier = 5
        return (tier, total if total is not None else float("inf"))

    matched.sort(key=_sort_key)
    return matched


def summarize_offers(product_doc, offers, variant_key=None):
    """Compute cheapest verified offer and legitimate savings strictly from comparable verified prices."""
    available_variants = sorted({
        str(o.get("variant_key") or "Standard").strip() or "Standard"
        for o in offers
    })
    matched_raw = match_product_offers(product_doc, offers, variant_key=variant_key)
    matched_ids = {id(o) for o in matched_raw}
    rejected_raw = [
        o for o in offers
        if id(o) not in matched_ids and (
            not variant_key or _normalize_match_token(o.get("variant_key") or "Standard") == _normalize_match_token(variant_key)
        )
    ]

    serialized = [_serialize_offer(o, product_doc=product_doc, requested_variant=variant_key) for o in matched_raw]
    rejected_serialized = [_serialize_offer(o, product_doc=product_doc, requested_variant=variant_key) for o in rejected_raw]

    verified_in_stock = [
        o for o in serialized
        if o["price_status"] == "verified"
        and o["exact_match"]
        and o["total_price"] is not None
        and str(o["availability"]).lower() == "in stock"
    ]
    verified_any = [
        o for o in serialized
        if o["price_status"] == "verified" and o["exact_match"] and o["total_price"] is not None
    ]
    demo_in_stock = [
        o for o in serialized
        if o["price_status"] == "demo_estimate"
        and o["total_price"] is not None
        and str(o["availability"]).lower() == "in stock"
    ]
    expired_offers = [o for o in serialized if o["price_status"] == "expired"]
    unavailable_offers = [o for o in serialized if o["price_status"] == "unavailable"]

    cheapest_verified = verified_in_stock[0] if verified_in_stock else None
    best = (
        cheapest_verified
        or (verified_any[0] if verified_any else None)
        or (demo_in_stock[0] if demo_in_stock else None)
    )

    # Calculate savings strictly from comparable fresh verified in-stock exact-match offers
    savings = 0.0
    savings_basis = "none"
    if len(verified_in_stock) >= 2:
        highest_verified = max(o["total_price"] for o in verified_in_stock)
        if highest_verified > cheapest_verified["total_price"]:
            savings = round(highest_verified - cheapest_verified["total_price"], 2)
            savings_basis = "verified_offers"
    elif cheapest_verified:
        mrp = product_doc.get("mrp")
        if mrp and float(mrp) > cheapest_verified["total_price"]:
            savings = round(float(mrp) - cheapest_verified["total_price"], 2)
            savings_basis = "verified_vs_mrp"

    demo_count = sum(1 for o in serialized if o["is_demo"])
    verified_count = len(verified_any)
    if not serialized:
        data_status = "unavailable"
    elif verified_count > 0 and demo_count > 0:
        data_status = "mixed"
    elif verified_count > 0:
        data_status = "verified"
    elif demo_count > 0:
        data_status = "demo_estimate"
    elif expired_offers:
        data_status = "expired"
    else:
        data_status = "unavailable"

    marketplace_coverage = _build_marketplace_coverage(product_doc, serialized, rejected_serialized)
    price_unavailable = bool(best is None or best.get("total_price") is None)
    lowest_total = best["total_price"] if (best and best.get("total_price") is not None) else None

    return {
        "offers": serialized,
        "rejected_offers": rejected_serialized,
        "marketplace_coverage": marketplace_coverage,
        "cheapest_verified_offer": cheapest_verified,
        "best_verified_deal": best,
        "lowest_total_price": lowest_total if lowest_total is not None else float(product_doc.get("price") or 0),
        "price_unavailable": price_unavailable,
        "verified_savings": savings,
        "savings_basis": savings_basis,
        "offer_count": len(serialized),
        "verified_offer_count": verified_count,
        "expired_offer_count": len(expired_offers),
        "unavailable_offer_count": len(unavailable_offers),
        "mismatched_offer_count": len(rejected_serialized),
        "active_variant": variant_key or (available_variants[0] if len(available_variants) == 1 else None),
        "available_variants": available_variants,
        "contains_demo_offers": demo_count > 0,
        "data_status": data_status,
        "best_deal_label": best["source_label"] if best else PRICE_UNAVAILABLE_LABEL,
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


def fetch_offers_by_product_ids(db, product_ids):
    """Batch-fetch merchant offers for multiple product IDs in a single query."""
    unique_ids = list(dict.fromkeys(str(pid) for pid in product_ids if pid))
    grouped = defaultdict(list)
    if not unique_ids:
        return grouped
    for offer in db.product_offers.find({"product_id": {"$in": unique_ids}}):
        grouped[offer["product_id"]].append(offer)
    return grouped


def batch_get_product_offers_with_sync(db, product_docs, config):
    """Batch-fetch offers for products, lazily syncing only products with zero offers."""
    if not product_docs:
        return {}
    ids = [str(doc["_id"]) for doc in product_docs]
    grouped = fetch_offers_by_product_ids(db, ids)
    missing_docs = [doc for doc in product_docs if not grouped.get(str(doc["_id"]))]
    if missing_docs:
        missing_ids = []
        for doc in missing_docs:
            sync_offers_for_product(db, doc, config, only_missing=True)
            missing_ids.append(str(doc["_id"]))
        refreshed = fetch_offers_by_product_ids(db, missing_ids)
        for pid, offers in refreshed.items():
            grouped[pid] = offers
    return grouped


def get_product_offers_with_sync(db, product_doc, config):
    pid = str(product_doc["_id"])
    return batch_get_product_offers_with_sync(db, [product_doc], config).get(pid, [])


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
    valid_ids = [pid for pid in ids if is_valid_object_id(pid)]
    docs_by_id = (
        {
            str(d["_id"]): d
            for d in db.products.find({"_id": {"$in": [ObjectId(pid) for pid in valid_ids]}})
        }
        if valid_ids
        else {}
    )
    ordered_docs = [docs_by_id[pid] for pid in valid_ids if pid in docs_by_id]
    offers_by_product = batch_get_product_offers_with_sync(db, ordered_docs, current_app.config)

    items = []
    for doc in ordered_docs:
        pid = str(doc["_id"])
        offers = offers_by_product.get(pid, [])
        summary = summarize_offers(doc, offers)
        items.append({
            "id": pid,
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
    return jsonify({"offers": [_serialize_offer(o, product_doc=doc) for o in offers]}), 200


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

    is_unavailable = bool(data.get("is_unavailable") or data.get("price_unavailable"))
    if is_unavailable:
        price = None
        delivery = None
        total_price = None
        availability = PRICE_UNAVAILABLE_LABEL
    else:
        try:
            price = round(float(data.get("price")), 2)
            delivery = round(float(data.get("delivery_charge", 0) or 0), 2)
            if not math.isfinite(price) or not math.isfinite(delivery) or price <= 0 or delivery < 0:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"error": "Enter valid price and delivery charge."}), 400
        total_price = round(price + delivery, 2)
        availability = str(data.get("availability", "In stock")).strip()
        if availability not in ("In stock", "Out of stock"):
            return jsonify({"error": "Availability must be 'In stock' or 'Out of stock'."}), 400

    variant_key = str(data.get("variant_key", "Standard")).strip() or "Standard"
    raw_product_url = str(data.get("product_url", "")).strip()
    try:
        product_url = clean_image_url(raw_product_url) or "" if raw_product_url else ""
    except ValidationError:
        return jsonify({"error": "Product URL must start with http:// or https://."}), 400
    url_meta = classify_product_url(product_url, merchant_slug)
    is_demo = bool(data.get("is_demo", False)) and not is_unavailable
    source = "unavailable" if is_unavailable else ("demo_adapter" if is_demo else "admin_verified")
    now = datetime.now(timezone.utc)

    offer_doc = {
        "product_id": product_id,
        "merchant_slug": merchant_slug,
        "merchant_name": merchant_name,
        "price": price,
        "delivery_charge": delivery,
        "total_price": total_price,
        "availability": availability,
        "product_url": product_url,
        "url_type": url_meta["url_type"],
        "is_search_url": url_meta["is_search_url"],
        "url_label": url_meta["url_label"],
        "variant_key": variant_key,
        "is_demo": is_demo,
        "is_unavailable": is_unavailable,
        "source": source,
        "source_label": offer_source_label(source, is_demo),
        "last_updated": now,
    }
    for optional_key in ("sku", "brand", "model_number", "matched_title", "size", "color", "specs"):
        if data.get(optional_key):
            offer_doc[optional_key] = data[optional_key]

    db.product_offers.update_one(
        {"product_id": product_id, "merchant_slug": merchant_slug, "variant_key": variant_key},
        {"$set": offer_doc},
        upsert=True,
    )

    alerts_triggered = 0
    if not is_unavailable and total_price is not None:
        # Record price history snapshot & evaluate price alerts
        record_price_snapshot(
            db,
            product_id,
            total_price,
            merchant_slug=merchant_slug,
            merchant_name=merchant_name,
            is_demo=is_demo,
        )
        from .wishlist_alerts import check_price_alerts
        alerts_triggered = check_price_alerts(db, product_id=product_id)

    log_admin_activity(
        db,
        actor=g.admin_claims.get("username"),
        action="upsert_offer",
        target_type="product_offer",
        target_id=product_id,
        details=f"{merchant_name} ({variant_key}) = {PRICE_UNAVAILABLE_LABEL if is_unavailable else f'₹{total_price}'}",
    )

    updated_offers = list(db.product_offers.find({"product_id": product_id}))
    return jsonify({
        "message": "Merchant offer saved.",
        "offer": _serialize_offer(offer_doc, product_doc=doc),
        "summary": summarize_offers(doc, updated_offers),
        "alerts_triggered": alerts_triggered,
    }), 200


@bp.route("/api/admin/price-snapshots/run", methods=["POST"])
@admin_required
def admin_run_price_snapshots():
    db = get_db()
    products = list(db.products.find({}))
    offers_by_product = batch_get_product_offers_with_sync(db, products, current_app.config)
    now = datetime.now(timezone.utc)
    snapshot_docs = []

    for doc in products:
        pid = str(doc["_id"])
        offers = offers_by_product.get(pid, [])
        summary = summarize_offers(doc, offers)
        best = summary.get("best_verified_deal")
        snap_price = best["total_price"] if best else float(doc["price"])
        snapshot_docs.append({
            "product_id": pid,
            "merchant_slug": best["merchant_slug"] if best else "catalog",
            "merchant_name": best["merchant_name"] if best else "Catalog",
            "price": round(float(snap_price), 2),
            "is_demo": bool(best["is_demo"]) if best else False,
            "recorded_at": now,
        })

    if snapshot_docs:
        db.price_history.insert_many(snapshot_docs)
    from .wishlist_alerts import check_price_alerts
    snapshots_created = len(snapshot_docs)
    alerts_triggered = check_price_alerts(db)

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
