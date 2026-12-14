
import json

from flask import Blueprint, current_app, jsonify, request
from google import genai

from .db import get_db
from .uploads import resolve_image_url

bp = Blueprint("ai_assistant", __name__)


@bp.route("/api/assistant/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = data.get("message", "")

    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Please enter a message."}), 400

    message = message.strip()

    if len(message) > 1000:
        return jsonify({"error": "Message must be under 1000 characters."}), 400

    api_key = current_app.config.get("GEMINI_API_KEY")

    if not api_key:
        return jsonify({"error": "AI assistant is not configured."}), 503

    try:
        products = list(
            get_db().products.find(
                {},
                {
                    "name": 1,
                    "description": 1,
                    "category": 1,
                    "price": 1,
                    "stock": 1,
                    "image_url": 1,
                    "image_filename": 1
                }
            ).limit(100)
        )

        product_details = []

        for product in products:
            product_details.append({
                "name": product.get("name", ""),
                "description": product.get("description", ""),
                "category": product.get("category", ""),
                "price": product.get("price", 0),
                "availability": (
                    "In stock"
                    if product.get("stock", 0) > 0
                    else "Out of stock"
                )
            })

        prompt = f"""
You are Product Enquiry AI, a professional and friendly shopping assistant.

Help customers:
- Discover products.
- Compare prices and features.
- Find products within their budget.
- Check product availability.
- Get suitable product recommendations.
- Understand how to submit an enquiry.

IMPORTANT RULES:
1. Use only the supplied product information.
2. Never invent products, prices or specifications.
3. Always show prices in Indian Rupees (₹).
4. Never use dollars or other currencies.
5. Never reveal exact stock quantities.
6. Clearly mention whether a product is in stock or out of stock.
7. Recommend products that match the customer's requirements.
8. If no suitable product exists, explain that politely.
9. Guide customers to use the Send Enquiry button to submit an enquiry.
10. Be friendly, professional and concise.

AVAILABLE PRODUCTS:
{json.dumps(product_details, ensure_ascii=False)}

CUSTOMER QUESTION:
{message}

Provide a helpful answer using only the available products.
"""

        client = genai.Client(api_key=api_key)

        response = client.models.generate_content(
            model=current_app.config.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            contents=prompt
        )

        answer = response.text

        if not answer:
            return jsonify({
                "error": "I couldn't generate a response. Please try again."
            }), 502

        # Match recommended products against real database records.
        answer_lower = answer.casefold()

        recommended_products = []

        for product in products:
            name = product.get("name", "")

            if name and name.casefold() in answer_lower:
                recommended_products.append({
                    "id": str(product["_id"]),
                    "name": name,
                    "description": product.get("description", ""),
                    "category": product.get("category", ""),
                    "price": product.get("price", 0),
                    "image_url": resolve_image_url(product),
                    "availability": (
                        "In stock"
                        if product.get("stock", 0) > 0
                        else "Out of stock"
                    )
                })

        return jsonify({
            "reply": answer,
            "products": recommended_products
        }), 200

    except Exception:
        current_app.logger.exception("AI assistant request failed")

        return jsonify({
            "error": "The AI assistant is temporarily unavailable. Please try again."
        }), 502
