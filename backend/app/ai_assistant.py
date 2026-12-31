import json
import uuid
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, current_app, jsonify, request
from google import genai

from .ai_modules import (
    analyze_price_trend,
    analyze_product_sentiment,
    match_score,
    recommend_products,
)
from .comparison import (
    batch_get_product_offers_with_sync,
    get_price_history_summary,
    summarize_offers,
)
from .config import DEFAULT_GEMINI_FALLBACK_MODELS, DEFAULT_GEMINI_MODEL
from .db import get_db
from .security import rate_limit
from .uploads import resolve_image_url
from .validation import is_valid_object_id

bp = Blueprint("ai_assistant", __name__)


def _normalize_variant_key(value):
    return str(value or "Standard").strip().casefold() or "standard"


def _format_offer_price_detail(offer):
    total = offer.get("total_price")
    if total is None:
        return "Price unavailable"
    price = offer.get("price")
    delivery = float(offer.get("delivery_charge") or 0.0)
    if price is not None and delivery > 0:
        return f"₹{total:,.2f} (₹{price:,.2f} + ₹{delivery:,.2f} delivery)"
    return f"₹{total:,.2f}"


def _serialize_compact_offer(offer):
    return {
        "merchant_slug": offer.get("merchant_slug"),
        "merchant_name": offer.get("merchant_name"),
        "variant_key": offer.get("variant_key") or "Standard",
        "price": offer.get("price"),
        "delivery_charge": offer.get("delivery_charge"),
        "total_price": offer.get("total_price"),
        "availability": offer.get("availability"),
        "price_status": offer.get("price_status"),
        "source_label": offer.get("source_label"),
        "is_demo": bool(offer.get("is_demo", False)),
        "is_verified": bool(offer.get("is_verified", False)),
        "exact_match": bool(offer.get("exact_match", False)),
        "match_confidence": offer.get("match_confidence"),
        "match_conflicts": list(offer.get("match_conflicts") or []),
        "match_label": offer.get("match_label"),
        "product_url": offer.get("product_url") or None,
        "url_label": offer.get("url_label"),
        "is_search_url": bool(offer.get("is_search_url", False)),
        "last_updated": offer.get("last_updated"),
    }


def _build_marketplace_comparison_context(summary):
    """Build complete, consistent marketplace offer comparison data from summarize_offers()."""
    raw_offers = list(summary.get("offers") or [])
    raw_coverage = list(summary.get("marketplace_coverage") or [])

    marketplace_offers = [_serialize_compact_offer(o) for o in raw_offers]
    marketplace_coverage = []
    for entry in raw_coverage:
        status = entry.get("status") or "no_exact_match"
        offer = entry.get("offer")
        if offer and status in ("verified", "demo_estimate", "expired"):
            compact = _serialize_compact_offer(offer)
            status_label = entry.get("status_label") or compact["source_label"]
            marketplace_coverage.append({
                "merchant_slug": entry.get("merchant_slug"),
                "merchant_name": entry.get("merchant_name"),
                "status": status,
                "status_label": status_label,
                "matched": True,
                **compact,
            })
        elif status == "price_unavailable":
            marketplace_coverage.append({
                "merchant_slug": entry.get("merchant_slug"),
                "merchant_name": entry.get("merchant_name"),
                "status": "price_unavailable",
                "status_label": "Price unavailable",
                "matched": False,
                "price": None,
                "delivery_charge": None,
                "total_price": None,
                "availability": "Price unavailable",
                "is_demo": False,
                "is_verified": False,
                "product_url": (offer.get("product_url") or None) if offer else None,
                "url_label": offer.get("url_label") if offer else None,
                "is_search_url": bool(offer.get("is_search_url", False)) if offer else False,
                "last_updated": offer.get("last_updated") if offer else None,
            })
        else:
            marketplace_coverage.append({
                "merchant_slug": entry.get("merchant_slug"),
                "merchant_name": entry.get("merchant_name"),
                "status": "no_exact_match",
                "status_label": "No exact match found",
                "matched": False,
                "price": None,
                "delivery_charge": None,
                "total_price": None,
                "availability": None,
                "is_demo": False,
                "is_verified": False,
                "product_url": None,
                "url_label": None,
                "is_search_url": False,
                "last_updated": None,
            })

    verified_in_stock = sorted(
        [
            o for o in marketplace_offers
            if o["price_status"] == "verified"
            and o["exact_match"]
            and o["total_price"] is not None
            and str(o.get("availability") or "").lower() == "in stock"
        ],
        key=lambda o: o["total_price"],
    )
    demo_in_stock = sorted(
        [
            o for o in marketplace_offers
            if o["price_status"] == "demo_estimate"
            and o.get("match_confidence") != "mismatch"
            and not o.get("match_conflicts")
            and o["total_price"] is not None
            and str(o.get("availability") or "").lower() == "in stock"
        ],
        key=lambda o: o["total_price"],
    )

    lowest_verified = verified_in_stock[0] if verified_in_stock else None
    highest_verified = None
    verified_diff = None
    if lowest_verified:
        same_var_verified = [
            o for o in verified_in_stock
            if _normalize_variant_key(o["variant_key"]) == _normalize_variant_key(lowest_verified["variant_key"])
        ]
        if len(same_var_verified) >= 2:
            highest_verified = same_var_verified[-1]
            verified_diff = round(highest_verified["total_price"] - lowest_verified["total_price"], 2)

    lowest_estimated = demo_in_stock[0] if demo_in_stock else None
    highest_estimated = None
    estimated_diff = None
    if lowest_estimated:
        same_var_demo = [
            o for o in demo_in_stock
            if _normalize_variant_key(o["variant_key"]) == _normalize_variant_key(lowest_estimated["variant_key"])
        ]
        if len(same_var_demo) >= 2:
            highest_estimated = same_var_demo[-1]
            estimated_diff = round(highest_estimated["total_price"] - lowest_estimated["total_price"], 2)

    return {
        "marketplace_offers": marketplace_offers,
        "marketplace_coverage": marketplace_coverage,
        "lowest_verified_offer": lowest_verified,
        "highest_verified_offer": highest_verified,
        "verified_price_difference": verified_diff,
        "lowest_estimated_offer": lowest_estimated,
        "highest_estimated_offer": highest_estimated,
        "estimated_price_difference": estimated_diff,
        "verified_savings": float(summary.get("verified_savings") or 0.0),
        "savings_basis": summary.get("savings_basis") or "none",
        "data_status": summary.get("data_status") or "unavailable",
        "missing_marketplaces": [
            c["merchant_name"] for c in marketplace_coverage if c["status"] == "no_exact_match"
        ],
    }


def _coverage_sort_key(entry):
    status = entry.get("status")
    in_stock = str(entry.get("availability") or "").lower() == "in stock"
    total = entry.get("total_price")
    if status == "verified" and in_stock:
        tier = 0
    elif status == "demo_estimate" and in_stock:
        tier = 1
    elif status == "verified":
        tier = 2
    elif status == "demo_estimate":
        tier = 3
    elif status == "expired":
        tier = 4
    elif status == "price_unavailable":
        tier = 5
    else:
        tier = 6
    return (tier, total if total is not None else float("inf"), str(entry.get("merchant_name") or ""))


def _serialize_ai_product(product, offer_summary=None):
    comparison_ctx = _build_marketplace_comparison_context(offer_summary) if offer_summary else None
    return {
        "id": str(product["_id"]),
        "name": product.get("name", ""),
        "brand": product.get("brand", ""),
        "description": product.get("description", ""),
        "category": product.get("category", ""),
        "price": float(product.get("price", 0)),
        "lowest_total_price": (
            offer_summary["lowest_total_price"]
            if offer_summary
            else float(product.get("price", 0))
        ),
        "best_merchant": (
            offer_summary["best_verified_deal"]["merchant_name"]
            if offer_summary and offer_summary.get("best_verified_deal")
            else None
        ),
        "best_merchant_slug": (
            offer_summary["best_verified_deal"]["merchant_slug"]
            if offer_summary and offer_summary.get("best_verified_deal")
            else None
        ),
        "best_deal_is_demo": (
            bool(offer_summary["best_verified_deal"].get("is_demo", False))
            if offer_summary and offer_summary.get("best_verified_deal")
            else False
        ),
        "best_deal_label": (
            offer_summary["best_verified_deal"].get("source_label")
            if offer_summary and offer_summary.get("best_verified_deal")
            else "Price unavailable"
        ),
        "best_deal_url": (
            offer_summary["best_verified_deal"].get("product_url")
            if offer_summary and offer_summary.get("best_verified_deal")
            else None
        ),
        "best_deal_url_label": (
            offer_summary["best_verified_deal"].get("url_label")
            if offer_summary and offer_summary.get("best_verified_deal")
            else None
        ),
        "best_deal_is_search_url": (
            bool(offer_summary["best_verified_deal"].get("is_search_url", False))
            if offer_summary and offer_summary.get("best_verified_deal")
            else False
        ),
        "best_deal_match_label": (
            offer_summary["best_verified_deal"].get("match_label")
            if offer_summary and offer_summary.get("best_verified_deal")
            else None
        ),
        "best_deal_last_updated": (
            offer_summary["best_verified_deal"].get("last_updated")
            if offer_summary and offer_summary.get("best_verified_deal")
            else None
        ),
        "price_unavailable": (
            bool(offer_summary.get("price_unavailable", False))
            if offer_summary
            else False
        ),
        "marketplace_offers": comparison_ctx["marketplace_offers"] if comparison_ctx else [],
        "marketplace_coverage": comparison_ctx["marketplace_coverage"] if comparison_ctx else [],
        "verified_savings": comparison_ctx["verified_savings"] if comparison_ctx else 0.0,
        "verified_price_difference": comparison_ctx["verified_price_difference"] if comparison_ctx else None,
        "estimated_price_difference": comparison_ctx["estimated_price_difference"] if comparison_ctx else None,
        "missing_marketplaces": comparison_ctx["missing_marketplaces"] if comparison_ctx else [],
        "image_url": resolve_image_url(product),
        "availability": "In stock" if product.get("stock", 0) > 0 else "Out of stock",
    }


def _fallback_chat_reply(message, products_with_offers):
    """Deterministic fallback response when Gemini API is unavailable."""
    matched = recommend_products(
        [item["catalog"] for item in products_with_offers],
        query=message,
        limit=4,
    )
    if not matched:
        return (
            "I couldn't find an exact match in our current catalog for that query. "
            "Try asking about Electronics, Fashion, Home & Kitchen, Beauty, or Sports products, or browse our Search page.",
            [],
        )

    lines = ["Here are the best matching products from our catalog (offline AI summary):"]
    recommended = []
    by_id = {str(p["raw"]["_id"]): p for p in products_with_offers}
    for m in matched:
        entry = by_id.get(m["id"])
        if not entry:
            continue
        raw = entry["raw"]
        summary = entry["summary"]
        comparison = entry.get("comparison") or _build_marketplace_comparison_context(summary)
        availability = "In stock" if raw.get("stock", 0) > 0 else "Out of stock"
        lines.append(f"• {raw['name']} — Catalog price: ₹{float(raw['price']):,.2f} [{availability}]")

        represented = set()
        for cov in sorted(comparison["marketplace_coverage"], key=_coverage_sort_key):
            name = cov["merchant_name"]
            status = cov["status"]
            if cov.get("matched") and cov.get("total_price") is not None:
                represented.add((cov["merchant_slug"], _normalize_variant_key(cov.get("variant_key"))))
                if status == "demo_estimate":
                    status_tag = "Demo Estimate"
                elif status == "expired":
                    status_tag = "Expired Price"
                else:
                    status_tag = cov.get("source_label") or "Verified Offer"
                avail_note = ""
                if str(cov.get("availability") or "").lower() == "out of stock":
                    avail_note = ", Out of stock"
                lines.append(f"  - {name}: {_format_offer_price_detail(cov)} ({status_tag}{avail_note})")
            elif status == "price_unavailable":
                lines.append(f"  - {name}: Price unavailable")
            else:
                lines.append(f"  - {name}: No exact match found")

        for extra in comparison["marketplace_offers"]:
            key = (extra["merchant_slug"], _normalize_variant_key(extra.get("variant_key")))
            if key in represented:
                continue
            represented.add(key)
            if extra["total_price"] is None:
                lines.append(f"  - {extra['merchant_name']} ({extra['variant_key']}): Price unavailable")
                continue
            status_tag = (
                "Demo Estimate"
                if extra["price_status"] == "demo_estimate"
                else ("Expired Price" if extra["price_status"] == "expired" else extra.get("source_label") or "Verified Offer")
            )
            avail_note = ", Out of stock" if str(extra.get("availability") or "").lower() == "out of stock" else ""
            lines.append(
                f"  - {extra['merchant_name']} ({extra['variant_key']}): {_format_offer_price_detail(extra)} ({status_tag}{avail_note})"
            )

        lowest_ver = comparison["lowest_verified_offer"]
        highest_ver = comparison["highest_verified_offer"]
        ver_diff = comparison["verified_price_difference"]
        lowest_est = comparison["lowest_estimated_offer"]
        highest_est = comparison["highest_estimated_offer"]
        est_diff = comparison["estimated_price_difference"]

        if lowest_ver:
            if highest_ver and ver_diff is not None:
                if ver_diff > 0:
                    lines.append(
                        f"  - Lowest verified price: {lowest_ver['merchant_name']} at ₹{lowest_ver['total_price']:,.2f} "
                        f"(₹{ver_diff:,.2f} lower than {highest_ver['merchant_name']} at ₹{highest_ver['total_price']:,.2f}, verified offers)."
                    )
                else:
                    lines.append(
                        f"  - Lowest verified price: {lowest_ver['merchant_name']} and {highest_ver['merchant_name']} "
                        f"tied at ₹{lowest_ver['total_price']:,.2f} (verified offers)."
                    )
            else:
                lines.append(
                    f"  - Lowest verified price: {lowest_ver['merchant_name']} at ₹{lowest_ver['total_price']:,.2f} ({lowest_ver['source_label']})."
                )

        if lowest_est:
            if highest_est and est_diff is not None:
                if est_diff > 0:
                    lines.append(
                        f"  - Lowest estimated price: {lowest_est['merchant_name']} at ₹{lowest_est['total_price']:,.2f} (Demo Estimate) — "
                        f"₹{est_diff:,.2f} lower than {highest_est['merchant_name']} at ₹{highest_est['total_price']:,.2f} (Demo Estimate). "
                        f"Demo estimates are not official or verified live prices."
                    )
                else:
                    lines.append(
                        f"  - Lowest estimated price: {lowest_est['merchant_name']} and {highest_est['merchant_name']} "
                        f"tied at ₹{lowest_est['total_price']:,.2f} (Demo Estimate). "
                        f"Demo estimates are not official or verified live prices."
                    )
            else:
                lines.append(
                    f"  - Lowest estimated price: {lowest_est['merchant_name']} at ₹{lowest_est['total_price']:,.2f} "
                    f"(Demo Estimate; not an official or verified live price)."
                )

        if not lowest_ver and not lowest_est:
            lines.append("  - Verified live price unavailable; no active exact-match offer found.")

        recommended.append(_serialize_ai_product(raw, summary))

    return "\n".join(lines), recommended


def _candidate_gemini_models(config):
    """Return deduplicated primary + fallback Gemini model names with safe defaults."""
    primary = str(config.get("GEMINI_MODEL") or "").strip() or DEFAULT_GEMINI_MODEL
    fallbacks = config.get("GEMINI_FALLBACK_MODELS")
    if fallbacks is None:
        fallbacks = DEFAULT_GEMINI_FALLBACK_MODELS
    candidates = []
    for model in [primary, *list(fallbacks)]:
        clean = str(model or "").strip()
        if clean and clean not in candidates:
            candidates.append(clean)
    return candidates or [DEFAULT_GEMINI_MODEL]


def _generate_with_gemini_fallback(api_key, prompt, config):
    """Try configured Gemini model and gracefully fall back across backup models."""
    client = genai.Client(api_key=api_key)
    candidates = _candidate_gemini_models(config)
    last_error = None
    for idx, model_name in enumerate(candidates):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            text = (getattr(response, "text", None) or "").strip()
            if text:
                return text, model_name
            last_error = ValueError(f"Empty response from model {model_name}")
            current_app.logger.warning(
                "Gemini model %s returned empty text%s",
                model_name,
                "; trying fallback model" if idx < len(candidates) - 1 else "",
            )
        except Exception as exc:
            last_error = exc
            current_app.logger.warning(
                "Gemini model %s failed (%s)%s",
                model_name,
                type(exc).__name__,
                "; trying fallback model" if idx < len(candidates) - 1 else "",
            )
    if last_error:
        raise last_error
    raise RuntimeError("No Gemini model candidates available.")


def _save_conversation(db, session_id, user_message, assistant_reply, product_ids):
    try:
        db.ai_conversations.insert_one({
            "session_id": session_id,
            "user_message": user_message,
            "assistant_reply": assistant_reply,
            "recommended_product_ids": product_ids,
            "created_at": datetime.now(timezone.utc),
        })
    except Exception:
        pass


@bp.route("/api/assistant/chat", methods=["POST"])
@rate_limit("ai-chat", limit=30, window_seconds=60)
def chat():
    data = request.get_json(silent=True) or {}
    message = data.get("message", "")
    session_id = str(data.get("session_id") or uuid.uuid4().hex)[:64]

    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Please enter a message."}), 400

    message = message.strip()
    if len(message) > 1000:
        return jsonify({"error": "Message must be under 1000 characters."}), 400

    db = get_db()
    products = list(
        db.products.find(
            {},
            {
                "name": 1,
                "brand": 1,
                "model_number": 1,
                "sku": 1,
                "size": 1,
                "color": 1,
                "description": 1,
                "category": 1,
                "price": 1,
                "mrp": 1,
                "rating": 1,
                "stock": 1,
                "specs": 1,
                "variants": 1,
                "default_variant": 1,
                "is_trending": 1,
                "image_url": 1,
                "image_filename": 1,
            },
        ).limit(100)
    )

    offers_by_product = batch_get_product_offers_with_sync(db, products, current_app.config)
    products_with_offers = []
    product_details = []
    for product in products:
        offers = offers_by_product.get(str(product["_id"]), [])
        summary = summarize_offers(product, offers)
        comparison = _build_marketplace_comparison_context(summary)
        serialized_catalog = {
            "id": str(product["_id"]),
            "name": product.get("name", ""),
            "brand": product.get("brand", ""),
            "category": product.get("category", ""),
            "description": product.get("description", ""),
            "price": float(product.get("price", 0)),
            "lowest_total_price": summary["lowest_total_price"],
            "stock": product.get("stock", 0),
            "rating": product.get("rating"),
            "is_trending": bool(product.get("is_trending", False)),
        }
        products_with_offers.append({
            "raw": product,
            "summary": summary,
            "comparison": comparison,
            "catalog": serialized_catalog,
        })

        best = summary.get("best_verified_deal")
        lowest_ver = comparison["lowest_verified_offer"]
        lowest_est = comparison["lowest_estimated_offer"]
        product_details.append({
            "name": product.get("name", ""),
            "brand": product.get("brand", ""),
            "model_number": product.get("model_number", ""),
            "description": product.get("description", ""),
            "category": product.get("category", ""),
            "catalog_price": float(product.get("price", 0)),
            "mrp": product.get("mrp"),
            "data_status": comparison["data_status"],
            "cheapest_verified_price": lowest_ver["total_price"] if lowest_ver else None,
            "cheapest_verified_merchant": lowest_ver["merchant_name"] if lowest_ver else None,
            "highest_verified_price": comparison["highest_verified_offer"]["total_price"] if comparison["highest_verified_offer"] else None,
            "verified_price_difference": comparison["verified_price_difference"],
            "verified_savings": comparison["verified_savings"],
            "savings_basis": comparison["savings_basis"],
            "lowest_estimated_price": lowest_est["total_price"] if lowest_est else None,
            "lowest_estimated_merchant": lowest_est["merchant_name"] if lowest_est else None,
            "highest_estimated_price": comparison["highest_estimated_offer"]["total_price"] if comparison["highest_estimated_offer"] else None,
            "highest_estimated_merchant": comparison["highest_estimated_offer"]["merchant_name"] if comparison["highest_estimated_offer"] else None,
            "estimated_price_difference": comparison["estimated_price_difference"],
            "lowest_offer_price": summary["lowest_total_price"] if not summary.get("price_unavailable") else None,
            "best_merchant": best["merchant_name"] if best else None,
            "offers_is_demo": bool(best and best.get("is_demo")),
            "price_status": best.get("price_status") if best else "unavailable",
            "match_label": best.get("match_label") if best else "No exact match found",
            "last_updated": best.get("last_updated") if best else None,
            "url_label": best.get("url_label") if best else None,
            "marketplace_coverage": comparison["marketplace_coverage"],
            "marketplace_offers": comparison["marketplace_offers"],
            "missing_marketplaces": comparison["missing_marketplaces"],
            "specs": product.get("specs", {}),
            "availability": "In stock" if product.get("stock", 0) > 0 else "Out of stock",
        })

    api_key = str(current_app.config.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        if current_app.config.get("TESTING") and not current_app.config.get("ALLOW_AI_FALLBACK_IN_TESTS"):
            return jsonify({"error": "AI assistant is not configured."}), 503
        reply, rec_products = _fallback_chat_reply(message, products_with_offers)
        _save_conversation(db, session_id, message, reply, [p["id"] for p in rec_products])
        return jsonify({"reply": reply, "products": rec_products, "mode": "fallback", "session_id": session_id}), 200

    try:
        prompt = f"""
You are PricePilot AI, a professional, transparent shopping & price comparison assistant.

Help customers:
- Discover products and compare verified prices across platforms.
- Find the best products within their budget.
- Compare specifications and check availability.
- Explain price trends and help decide when to buy or set a Price Alert.
- Guide users to view product details, compare offers, or send a product enquiry.

IMPORTANT RULES:
1. Use ONLY the supplied product, specification, `marketplace_coverage`, and `marketplace_offers` information.
2. NEVER invent products, live prices, discounts, product URLs, availability, specifications, or reviews.
3. Always show prices in Indian Rupees (₹), preserving exact decimal amounts (e.g., ₹872.03, ₹913.38, ₹41.35).
4. Never reveal exact stock quantities.
5. When comparing a product across marketplaces, include EVERY marketplace in `marketplace_coverage` and every matching offer in `marketplace_offers` — INCLUDING Demo Estimate offers. NEVER say a marketplace has "no offer listed" if it appears with a price in `marketplace_coverage` or `marketplace_offers`.
6. For EVERY marketplace with `status == "no_exact_match"` (listed in `missing_marketplaces`), state explicitly: "No exact match found".
7. Clearly distinguish verified prices (`price_status == "verified"`) from simulated estimates (`price_status == "demo_estimate"` / `is_demo == true`). ALWAYS label demo estimates as "Demo Estimate", and NEVER describe a Demo Estimate as an official, live, or verified price.
8. When comparing comparable Demo Estimate offers, report `lowest_estimated_merchant` / `lowest_estimated_price` as the lowest estimated price and use `estimated_price_difference` for the difference between the lowest and highest estimated prices. Do NOT call that difference "verified savings".
9. When comparing comparable Verified offers, report `cheapest_verified_merchant` / `cheapest_verified_price` as the lowest verified price and use `verified_price_difference` / `verified_savings` for savings. Never calculate savings by mixing a Demo Estimate with a Verified offer.
10. If `status` is `"price_unavailable"` or `"expired"`, state honestly "Price unavailable" or "Expired Price" without inventing a price.
11. If `url_label` starts with "Search on", clarify it is a marketplace search link, not an exact product page.
12. Never claim unsupported specifications that are not present in `specs` or `description`.
13. Be concise, structured, and helpful.

AVAILABLE PRODUCTS:
{json.dumps(product_details, ensure_ascii=False)}

CUSTOMER QUESTION:
{message}
"""
        answer, model_used = _generate_with_gemini_fallback(api_key, prompt, current_app.config)

        answer_lower = answer.casefold()
        recommended_products = []
        for entry in products_with_offers:
            raw = entry["raw"]
            name = raw.get("name", "")
            if name and name.casefold() in answer_lower:
                recommended_products.append(_serialize_ai_product(raw, entry["summary"]))

        _save_conversation(db, session_id, message, answer, [p["id"] for p in recommended_products])
        return jsonify({
            "reply": answer,
            "products": recommended_products,
            "mode": "gemini",
            "model": model_used,
            "session_id": session_id,
        }), 200

    except Exception:
        current_app.logger.exception("AI assistant request failed; using fallback")
        reply, rec_products = _fallback_chat_reply(message, products_with_offers)
        _save_conversation(db, session_id, message, reply, [p["id"] for p in rec_products])
        return jsonify({
            "reply": reply,
            "products": rec_products,
            "mode": "fallback",
            "session_id": session_id,
        }), 200


@bp.route("/api/ai/recommendations", methods=["GET"])
def ai_recommendations():
    db = get_db()
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip() or None
    max_budget = None
    if request.args.get("max_price"):
        try:
            max_budget = float(request.args.get("max_price"))
        except ValueError:
            pass

    docs = list(db.products.find({}).limit(100))
    offers_by_product = batch_get_product_offers_with_sync(db, docs, current_app.config)
    enriched = []
    by_id = {}
    for d in docs:
        offers = offers_by_product.get(str(d["_id"]), [])
        summary = summarize_offers(d, offers)
        item = _serialize_ai_product(d, summary)
        item["rating"] = d.get("rating")
        item["is_trending"] = bool(d.get("is_trending", False))
        enriched.append(item)
        by_id[item["id"]] = item

    picks = recommend_products(enriched, query=query, max_budget=max_budget, category=category, limit=8)
    return jsonify({"recommendations": picks, "query": query}), 200


@bp.route("/api/ai/sentiment", methods=["POST"])
def ai_sentiment():
    data = request.get_json(silent=True) or {}
    pid = str(data.get("product_id", "")).strip()
    if not is_valid_object_id(pid):
        return jsonify({"error": "Invalid product id."}), 400
    doc = get_db().products.find_one({"_id": ObjectId(pid)})
    if not doc:
        return jsonify({"error": "Product not found."}), 404
    reviews = data.get("reviews") if isinstance(data.get("reviews"), list) else None
    return jsonify(analyze_product_sentiment(doc, reviews=reviews)), 200


@bp.route("/api/ai/trends/<product_id>", methods=["GET"])
def ai_price_trends(product_id):
    if not is_valid_object_id(product_id):
        return jsonify({"error": "Product not found."}), 404
    db = get_db()
    doc = db.products.find_one({"_id": ObjectId(product_id)})
    if not doc:
        return jsonify({"error": "Product not found."}), 404
    history = get_price_history_summary(db, doc)
    trend = analyze_price_trend(history)
    return jsonify({"history": history, "analysis": trend}), 200


@bp.route("/api/ai/compare", methods=["POST"])
def ai_compare_products():
    data = request.get_json(silent=True) or {}
    ids = data.get("product_ids") or []
    if not isinstance(ids, list) or len(ids) < 2:
        return jsonify({"error": "Select at least 2 products to compare."}), 400

    db = get_db()
    valid_ids = [pid for pid in ids[:4] if is_valid_object_id(pid)]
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
    products = []
    for doc in ordered_docs:
        offers = offers_by_product.get(str(doc["_id"]), [])
        summary = summarize_offers(doc, offers)
        products.append({"doc": doc, "summary": summary})

    if len(products) < 2:
        return jsonify({"error": "At least 2 valid products are required."}), 400

    cheapest = min(products, key=lambda x: x["summary"]["lowest_total_price"])
    match = match_score(products[0]["doc"], products[1]["doc"])
    cheapest_best = cheapest["summary"].get("best_verified_deal")
    if cheapest_best and not cheapest_best.get("is_demo") and cheapest_best.get("price_status") == "verified":
        comparison_summary = (
            f"Between the compared items, {cheapest['doc']['name']} offers the lowest verified total price at "
            f"₹{cheapest_best['total_price']:,.2f}."
        )
    else:
        comparison_summary = (
            f"Between the compared items, {cheapest['doc']['name']} shows the lowest listed price at "
            f"₹{cheapest['summary']['lowest_total_price']:,.2f} "
            f"(Demo Estimate / no live verified offer available)."
        )
    if match.get("variant_conflict"):
        comparison_summary += " Note: These appear to be different variants of the same model."
    elif not match.get("exact_match"):
        comparison_summary += " Note: These are different products (not an exact match)."

    return jsonify({
        "summary": comparison_summary,
        "cheapest_product_id": str(cheapest["doc"]["_id"]),
        "match_analysis": match,
    }), 200
