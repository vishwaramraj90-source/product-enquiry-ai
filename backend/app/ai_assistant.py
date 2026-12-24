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
from .comparison import get_price_history_summary, get_product_offers_with_sync, summarize_offers
from .db import get_db
from .security import rate_limit
from .uploads import resolve_image_url
from .validation import is_valid_object_id

bp = Blueprint("ai_assistant", __name__)


def _serialize_ai_product(product, offer_summary=None):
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

    lines = ["Here are the best matching products from our verified catalog (offline AI summary):"]
    recommended = []
    by_id = {str(p["raw"]["_id"]): p for p in products_with_offers}
    for m in matched:
        entry = by_id.get(m["id"])
        if not entry:
            continue
        raw = entry["raw"]
        summary = entry["summary"]
        best = summary.get("best_verified_deal")
        merchant_note = f" (best offer ₹{best['total_price']:,.2f} at {best['merchant_name']})" if best else ""
        lines.append(
            f"• {raw['name']} — ₹{float(raw['price']):,.2f}{merchant_note} [{ 'In stock' if raw.get('stock', 0) > 0 else 'Out of stock' }]"
        )
        recommended.append(_serialize_ai_product(raw, summary))

    return "\n".join(lines), recommended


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
                "description": 1,
                "category": 1,
                "price": 1,
                "mrp": 1,
                "rating": 1,
                "stock": 1,
                "specs": 1,
                "is_trending": 1,
                "image_url": 1,
                "image_filename": 1,
            },
        ).limit(100)
    )

    products_with_offers = []
    product_details = []
    for product in products:
        offers = list(db.product_offers.find({"product_id": str(product["_id"])}))
        summary = summarize_offers(product, offers) if offers else {
            "lowest_total_price": float(product.get("price", 0)),
            "best_verified_deal": None,
            "offers": [],
        }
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
        products_with_offers.append({"raw": product, "summary": summary, "catalog": serialized_catalog})

        best = summary.get("best_verified_deal")
        product_details.append({
            "name": product.get("name", ""),
            "brand": product.get("brand", ""),
            "description": product.get("description", ""),
            "category": product.get("category", ""),
            "price": product.get("price", 0),
            "lowest_offer_price": summary["lowest_total_price"],
            "best_merchant": best["merchant_name"] if best else None,
            "offers_is_demo": bool(best and best.get("is_demo")),
            "specs": product.get("specs", {}),
            "availability": "In stock" if product.get("stock", 0) > 0 else "Out of stock",
        })

    api_key = current_app.config.get("GEMINI_API_KEY")
    if not api_key:
        if current_app.config.get("TESTING"):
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
1. Use ONLY the supplied product and offer information.
2. NEVER invent products, prices, discounts, specifications, or reviews.
3. Always show prices in Indian Rupees (₹).
4. Never reveal exact stock quantities.
5. Clearly state if an offer is marked as demo/sample catalog data when `offers_is_demo` is true.
6. If information is unavailable, explain that honestly.
7. Be concise, structured, and helpful.

AVAILABLE PRODUCTS:
{json.dumps(product_details, ensure_ascii=False)}

CUSTOMER QUESTION:
{message}
"""
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=current_app.config.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            contents=prompt,
        )
        answer = response.text
        if not answer:
            return jsonify({"error": "I couldn't generate a response. Please try again."}), 502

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
    enriched = []
    by_id = {}
    for d in docs:
        offers = get_product_offers_with_sync(db, d, current_app.config)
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
    products = []
    for pid in ids[:4]:
        if is_valid_object_id(pid):
            doc = db.products.find_one({"_id": ObjectId(pid)})
            if doc:
                offers = get_product_offers_with_sync(db, doc, current_app.config)
                summary = summarize_offers(doc, offers)
                products.append({"doc": doc, "summary": summary})

    if len(products) < 2:
        return jsonify({"error": "At least 2 valid products are required."}), 400

    cheapest = min(products, key=lambda x: x["summary"]["lowest_total_price"])
    match = match_score(products[0]["doc"], products[1]["doc"])
    comparison_summary = (
        f"Between the compared items, {cheapest['doc']['name']} offers the lowest verified total price at "
        f"₹{cheapest['summary']['lowest_total_price']:,.2f}."
    )
    if match["variant_conflict"]:
        comparison_summary += " Note: These appear to be different variants of the same model."

    return jsonify({
        "summary": comparison_summary,
        "cheapest_product_id": str(cheapest["doc"]["_id"]),
        "match_analysis": match,
    }), 200
