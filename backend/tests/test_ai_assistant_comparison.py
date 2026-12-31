from datetime import datetime, timedelta, timezone
import io
import json
import re
from types import SimpleNamespace

from app.ai_assistant import _build_marketplace_comparison_context
from app.db import get_db

from .conftest import PNG_BYTES


def _create_product(client, headers, **overrides):
    data = {
        "name": "Wireless Mouse",
        "brand": "Logitech",
        "model_number": "WM-100",
        "description": "Ergonomic 2.4GHz wireless mouse for everyday work",
        "category": "Electronics",
        "price": "899",
        "stock": "10",
        "image": (io.BytesIO(PNG_BYTES), "mouse.png"),
    }
    data.update(overrides)
    res = client.post(
        "/api/admin/products",
        data=data,
        headers=headers,
        content_type="multipart/form-data",
    )
    assert res.status_code == 201, res.get_json()
    return res.get_json()["product"]


def _extract_products_json_from_prompt(prompt_text):
    marker = "AVAILABLE PRODUCTS:\n"
    end_marker = "\n\nCUSTOMER QUESTION:"
    start = prompt_text.index(marker) + len(marker)
    end = prompt_text.index(end_marker, start)
    return json.loads(prompt_text[start:end].strip())


def test_wireless_mouse_demo_estimates_match_comparison_api_in_gemini_and_fallback(
    app, client, auth_headers, monkeypatch
):
    mouse = _create_product(client, auth_headers)
    now = datetime.now(timezone.utc)

    with app.app_context():
        db = get_db()
        db.product_offers.delete_many({"product_id": mouse["id"]})
        db.product_offers.insert_many([
            {
                "product_id": mouse["id"],
                "merchant_slug": "flipkart",
                "merchant_name": "Flipkart",
                "price": 872.03,
                "delivery_charge": 0.0,
                "total_price": 872.03,
                "availability": "In stock",
                "product_url": "https://www.flipkart.com/search?q=WM-100",
                "variant_key": "Standard",
                "is_demo": True,
                "source": "demo_adapter",
                "source_label": "Demo Estimate",
                "last_updated": now,
            },
            {
                "product_id": mouse["id"],
                "merchant_slug": "amazon",
                "merchant_name": "Amazon",
                "price": 913.38,
                "delivery_charge": 0.0,
                "total_price": 913.38,
                "availability": "In stock",
                "product_url": "https://www.amazon.in/s?k=WM-100",
                "variant_key": "Standard",
                "is_demo": True,
                "source": "demo_adapter",
                "source_label": "Demo Estimate",
                "last_updated": now,
            },
        ])

    compare_body = client.get(f"/api/products/{mouse['id']}/compare").get_json()
    compare_cov = {c["merchant_slug"]: c for c in compare_body["marketplace_coverage"]}
    assert compare_cov["flipkart"]["offer"]["total_price"] == 872.03
    assert compare_cov["amazon"]["offer"]["total_price"] == 913.38
    assert compare_cov["meesho"]["status"] == "no_exact_match"
    assert compare_cov["myntra"]["status"] == "no_exact_match"

    # 1. Verify Gemini prompt receives ALL marketplace offers, demo tags, missing platforms, and ₹41.35 diff
    captured = {}

    class FakeModels:
        def generate_content(self, model, contents):
            captured["prompt"] = contents
            return SimpleNamespace(
                text=(
                    "For Wireless Mouse:\n"
                    "- Flipkart: ₹872.03 (Demo Estimate)\n"
                    "- Amazon: ₹913.38 (Demo Estimate)\n"
                    "- Meesho: No exact match found\n"
                    "- Myntra: No exact match found\n"
                    "Lowest estimated price is Flipkart at ₹872.03 (₹41.35 lower than Amazon; demo estimates are not verified live prices)."
                )
            )

    class FakeGenAIClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr("app.ai_assistant.genai.Client", FakeGenAIClient)
    app.config["GEMINI_API_KEY"] = "fake-key"

    gemini_res = client.post("/api/assistant/chat", json={"message": "Compare Wireless Mouse prices"})
    assert gemini_res.status_code == 200
    gemini_body = gemini_res.get_json()
    assert gemini_body["mode"] == "gemini"

    prompt_products = _extract_products_json_from_prompt(captured["prompt"])
    assert len(prompt_products) == 1
    pm = prompt_products[0]
    assert pm["cheapest_verified_price"] is None
    assert pm["verified_savings"] == 0.0
    assert pm["lowest_estimated_merchant"] == "Flipkart"
    assert pm["lowest_estimated_price"] == 872.03
    assert pm["highest_estimated_merchant"] == "Amazon"
    assert pm["highest_estimated_price"] == 913.38
    assert pm["estimated_price_difference"] == 41.35
    assert set(pm["missing_marketplaces"]) == {"Meesho", "Myntra"}

    prompt_cov = {c["merchant_slug"]: c for c in pm["marketplace_coverage"]}
    assert prompt_cov["flipkart"]["total_price"] == 872.03
    assert prompt_cov["flipkart"]["status"] == "demo_estimate"
    assert prompt_cov["flipkart"]["status_label"] == "Demo Estimate"
    assert prompt_cov["amazon"]["total_price"] == 913.38
    assert prompt_cov["amazon"]["status"] == "demo_estimate"
    assert prompt_cov["amazon"]["status_label"] == "Demo Estimate"
    assert prompt_cov["meesho"]["status"] == "no_exact_match"
    assert prompt_cov["meesho"]["status_label"] == "No exact match found"
    assert prompt_cov["meesho"]["total_price"] is None
    assert prompt_cov["myntra"]["status"] == "no_exact_match"
    assert prompt_cov["myntra"]["status_label"] == "No exact match found"
    assert prompt_cov["myntra"]["total_price"] is None

    # Prompt instructions must explicitly forbid omitting demo offers or calling them verified
    assert "INCLUDING Demo Estimate offers" in captured["prompt"]
    assert "NEVER describe a Demo Estimate as an official, live, or verified price" in captured["prompt"]

    # Serialized recommended product matches comparison API coverage
    rec_prod = gemini_body["products"][0]
    assert rec_prod["estimated_price_difference"] == 41.35
    assert rec_prod["verified_savings"] == 0.0
    rec_cov = {c["merchant_slug"]: c for c in rec_prod["marketplace_coverage"]}
    assert rec_cov["amazon"]["total_price"] == 913.38
    assert rec_cov["flipkart"]["total_price"] == 872.03
    assert rec_cov["meesho"]["status_label"] == "No exact match found"
    assert rec_cov["myntra"]["status_label"] == "No exact match found"

    # 2. Verify deterministic fallback reply matches exact Wireless Mouse comparison
    app.config["GEMINI_API_KEY"] = ""
    app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = True
    try:
        fb_res = client.post("/api/assistant/chat", json={"message": "Wireless Mouse price comparison"})
        assert fb_res.status_code == 200
        fb_body = fb_res.get_json()
        reply = fb_body["reply"]
        assert "Flipkart: ₹872.03 (Demo Estimate)" in reply
        assert "Amazon: ₹913.38 (Demo Estimate)" in reply
        assert "Meesho: No exact match found" in reply
        assert "Myntra: No exact match found" in reply
        assert "Lowest estimated price: Flipkart at ₹872.03 (Demo Estimate)" in reply
        assert "₹41.35 lower than Amazon at ₹913.38 (Demo Estimate)" in reply
        assert "not official or verified live prices" in reply
        assert "no offer listed" not in reply.lower()
    finally:
        app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = False


def test_verified_offers_with_delivery_charges_report_verified_difference(
    app, client, auth_headers
):
    item = _create_product(
        client,
        auth_headers,
        name="USB-C Hub",
        brand="Anker",
        model_number="ANK-HUB7",
        price="1300",
    )
    now = datetime.now(timezone.utc)

    with app.app_context():
        db = get_db()
        db.product_offers.delete_many({"product_id": item["id"]})
        db.product_offers.insert_many([
            {
                "product_id": item["id"],
                "merchant_slug": "amazon",
                "merchant_name": "Amazon",
                "brand": "Anker",
                "model_number": "ANK-HUB7",
                "price": 1200.0,
                "delivery_charge": 0.0,
                "total_price": 1200.0,
                "availability": "In stock",
                "product_url": "https://www.amazon.in/dp/B0ANKHUB7",
                "variant_key": "Standard",
                "is_demo": False,
                "source": "amazon_paapi",
                "last_updated": now,
            },
            {
                "product_id": item["id"],
                "merchant_slug": "flipkart",
                "merchant_name": "Flipkart",
                "brand": "Anker",
                "model_number": "ANK-HUB7",
                "price": 1150.0,
                "delivery_charge": 90.0,
                "total_price": 1240.0,
                "availability": "In stock",
                "product_url": "https://www.flipkart.com/anker-hub/p/itm999",
                "variant_key": "Standard",
                "is_demo": False,
                "source": "flipkart_affiliate_api",
                "last_updated": now,
            },
        ])

    app.config["GEMINI_API_KEY"] = ""
    app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = True
    try:
        res = client.post("/api/assistant/chat", json={"message": "USB-C Hub"})
        assert res.status_code == 200
        body = res.get_json()
        reply = body["reply"]
        assert "Amazon: ₹1,200.00 (Official API)" in reply
        assert "Flipkart: ₹1,240.00 (₹1,150.00 + ₹90.00 delivery) (Official API)" in reply
        assert "Meesho: No exact match found" in reply
        assert "Myntra: No exact match found" in reply
        assert "Lowest verified price: Amazon at ₹1,200.00 (₹40.00 lower than Flipkart at ₹1,240.00, verified offers)." in reply
        assert body["products"][0]["verified_price_difference"] == 40.0
        assert body["products"][0]["verified_savings"] == 40.0
    finally:
        app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = False


def test_mixed_verified_and_demo_offers_never_mix_savings(app, client, auth_headers, monkeypatch):
    item = _create_product(
        client,
        auth_headers,
        name="Bluetooth Speaker",
        brand="JBL",
        model_number="JBL-GO4",
        price="3499",
    )
    now = datetime.now(timezone.utc)

    with app.app_context():
        db = get_db()
        db.product_offers.delete_many({"product_id": item["id"]})
        db.product_offers.insert_many([
            {
                "product_id": item["id"],
                "merchant_slug": "amazon",
                "merchant_name": "Amazon",
                "brand": "JBL",
                "model_number": "JBL-GO4",
                "price": 3299.0,
                "delivery_charge": 0.0,
                "total_price": 3299.0,
                "availability": "In stock",
                "product_url": "https://www.amazon.in/dp/B0JBLGO4",
                "variant_key": "Standard",
                "is_demo": False,
                "source": "amazon_paapi",
                "last_updated": now,
            },
            {
                "product_id": item["id"],
                "merchant_slug": "flipkart",
                "merchant_name": "Flipkart",
                "price": 3099.0,
                "delivery_charge": 0.0,
                "total_price": 3099.0,
                "availability": "In stock",
                "product_url": "https://www.flipkart.com/search?q=JBL-GO4",
                "variant_key": "Standard",
                "is_demo": True,
                "source": "demo_adapter",
                "last_updated": now,
            },
        ])

    captured = {}

    class FakeModels:
        def generate_content(self, model, contents):
            captured["prompt"] = contents
            return SimpleNamespace(text="Bluetooth Speaker compared across Amazon and Flipkart.")

    monkeypatch.setattr(
        "app.ai_assistant.genai.Client",
        lambda api_key: SimpleNamespace(models=FakeModels()),
    )
    app.config["GEMINI_API_KEY"] = "fake-key"

    res = client.post("/api/assistant/chat", json={"message": "Bluetooth Speaker"})
    assert res.status_code == 200
    pm = _extract_products_json_from_prompt(captured["prompt"])[0]
    assert pm["cheapest_verified_merchant"] == "Amazon"
    assert pm["cheapest_verified_price"] == 3299.0
    assert pm["lowest_estimated_merchant"] == "Flipkart"
    assert pm["lowest_estimated_price"] == 3099.0
    # Must NOT invent a savings diff between a Verified offer and a Demo Estimate
    assert pm["verified_price_difference"] is None
    assert pm["estimated_price_difference"] is None
    assert pm["verified_savings"] == 0.0
    assert pm["data_status"] == "mixed"


def test_expired_unavailable_mismatched_and_missing_offers_stay_honest(app, client, auth_headers):
    item = _create_product(
        client,
        auth_headers,
        name="Studio Mic",
        brand="Shure",
        model_number="SM7B",
        price="35000",
    )
    now = datetime.now(timezone.utc)
    expired = now - timedelta(hours=48)

    with app.app_context():
        db = get_db()
        db.product_offers.delete_many({"product_id": item["id"]})
        db.product_offers.insert_many([
            {
                "product_id": item["id"],
                "merchant_slug": "amazon",
                "merchant_name": "Amazon",
                "brand": "Shure",
                "model_number": "SM7B",
                "price": 34000.0,
                "delivery_charge": 0.0,
                "total_price": 34000.0,
                "availability": "In stock",
                "variant_key": "Standard",
                "is_demo": False,
                "source": "amazon_paapi",
                "last_updated": expired,
            },
            {
                "product_id": item["id"],
                "merchant_slug": "flipkart",
                "merchant_name": "Flipkart",
                "price": None,
                "delivery_charge": None,
                "total_price": None,
                "availability": "Price unavailable",
                "is_unavailable": True,
                "variant_key": "Standard",
                "is_demo": False,
                "source": "unavailable",
                "last_updated": now,
            },
            {
                "product_id": item["id"],
                "merchant_slug": "meesho",
                "merchant_name": "Meesho",
                "brand": "DifferentBrand",
                "model_number": "FAKE-MIC",
                "price": 999.0,
                "delivery_charge": 0.0,
                "total_price": 999.0,
                "availability": "In stock",
                "variant_key": "Standard",
                "is_demo": False,
                "source": "meesho_partner_api",
                "last_updated": now,
            },
        ])

    app.config["GEMINI_API_KEY"] = ""
    app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = True
    try:
        res = client.post("/api/assistant/chat", json={"message": "Studio Mic"})
        assert res.status_code == 200
        reply = res.get_json()["reply"]
        assert "Amazon: ₹34,000.00 (Expired Price)" in reply
        assert "Flipkart: Price unavailable" in reply
        assert "Meesho: No exact match found" in reply
        assert "Myntra: No exact match found" in reply
        assert "999" not in reply  # Mismatched brand must never leak into reply
        assert "Verified live price unavailable" in reply
    finally:
        app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = False


def test_multivariant_and_tied_demo_offers_and_lazy_sync_parity(app, client, auth_headers):
    # Case 1: Multiple variants — assistant includes all variant offers & diffs only matching variants
    phone = _create_product(
        client,
        auth_headers,
        name="Compact Phone",
        brand="BrandZ",
        model_number="CZ1",
        price="20000",
        variants='["128GB", "256GB"]',
    )
    now = datetime.now(timezone.utc)
    with app.app_context():
        db = get_db()
        db.product_offers.delete_many({"product_id": phone["id"]})
        db.product_offers.insert_many([
            {
                "product_id": phone["id"],
                "merchant_slug": "flipkart",
                "merchant_name": "Flipkart",
                "price": 19500.0,
                "delivery_charge": 0.0,
                "total_price": 19500.0,
                "availability": "In stock",
                "variant_key": "128GB",
                "is_demo": True,
                "source": "demo_adapter",
                "last_updated": now,
            },
            {
                "product_id": phone["id"],
                "merchant_slug": "amazon",
                "merchant_name": "Amazon",
                "price": 19500.0,
                "delivery_charge": 0.0,
                "total_price": 19500.0,
                "availability": "In stock",
                "variant_key": "128GB",
                "is_demo": True,
                "source": "demo_adapter",
                "last_updated": now,
            },
            {
                "product_id": phone["id"],
                "merchant_slug": "amazon",
                "merchant_name": "Amazon",
                "price": 24500.0,
                "delivery_charge": 0.0,
                "total_price": 24500.0,
                "availability": "In stock",
                "variant_key": "256GB",
                "is_demo": True,
                "source": "demo_adapter",
                "last_updated": now,
            },
        ])

    # Case 2: Product with zero offers triggers lazy sync matching /compare
    unsynced = _create_product(
        client,
        auth_headers,
        name="Unsynced Tripod",
        brand="TripodCo",
        model_number="TP-1",
        price="1500",
    )
    with app.app_context():
        get_db().product_offers.delete_many({"product_id": unsynced["id"]})

    app.config["GEMINI_API_KEY"] = ""
    app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = True
    try:
        res_phone = client.post("/api/assistant/chat", json={"message": "Compact Phone"})
        assert res_phone.status_code == 200
        phone_body = res_phone.get_json()
        phone_prod = phone_body["products"][0]
        assert len(phone_prod["marketplace_offers"]) == 3
        assert phone_prod["estimated_price_difference"] == 0.0
        assert "tied at ₹19,500.00 (Demo Estimate)" in phone_body["reply"]
        assert "Amazon (256GB): ₹24,500.00 (Demo Estimate)" in phone_body["reply"]

        res_tripod = client.post("/api/assistant/chat", json={"message": "Unsynced Tripod"})
        assert res_tripod.status_code == 200
        tripod_prod = res_tripod.get_json()["products"][0]
        compare_tripod = client.get(f"/api/products/{unsynced['id']}/compare").get_json()
        assert len(tripod_prod["marketplace_offers"]) == len(compare_tripod["offers"]) > 0
        assert re.search(r"Demo Estimate", res_tripod.get_json()["reply"])
    finally:
        app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = False


def test_mismatched_demo_estimate_excluded_from_estimated_comparison(app, client, auth_headers):
    mouse = _create_product(client, auth_headers)
    now = datetime.now(timezone.utc)

    with app.app_context():
        db = get_db()
        db.product_offers.delete_many({"product_id": mouse["id"]})
        db.product_offers.insert_many([
            {
                "product_id": mouse["id"],
                "merchant_slug": "flipkart",
                "merchant_name": "Flipkart",
                "price": 872.03,
                "delivery_charge": 0.0,
                "total_price": 872.03,
                "availability": "In stock",
                "product_url": "https://www.flipkart.com/search?q=WM-100",
                "variant_key": "Standard",
                "is_demo": True,
                "source": "demo_adapter",
                "source_label": "Demo Estimate",
                "last_updated": now,
            },
            {
                "product_id": mouse["id"],
                "merchant_slug": "amazon",
                "merchant_name": "Amazon",
                "price": 913.38,
                "delivery_charge": 0.0,
                "total_price": 913.38,
                "availability": "In stock",
                "product_url": "https://www.amazon.in/s?k=WM-100",
                "variant_key": "Standard",
                "is_demo": True,
                "source": "demo_adapter",
                "source_label": "Demo Estimate",
                "last_updated": now,
            },
            {
                # Mismatched brand/model demo estimate at a much lower price must be excluded
                "product_id": mouse["id"],
                "merchant_slug": "meesho",
                "merchant_name": "Meesho",
                "brand": "OtherBrand",
                "model_number": "WRONG-999",
                "price": 199.00,
                "delivery_charge": 0.0,
                "total_price": 199.00,
                "availability": "In stock",
                "product_url": "https://www.meesho.com/search?q=WRONG-999",
                "variant_key": "Standard",
                "is_demo": True,
                "source": "demo_adapter",
                "source_label": "Demo Estimate",
                "last_updated": now,
            },
        ])

    app.config["GEMINI_API_KEY"] = ""
    app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = True
    try:
        res = client.post("/api/assistant/chat", json={"message": "Wireless Mouse"})
        assert res.status_code == 200
        body = res.get_json()
        reply = body["reply"]
        prod = body["products"][0]

        # Valid demo estimates are preserved and compared accurately (₹913.38 - ₹872.03 = ₹41.35)
        assert prod["lowest_total_price"] == 872.03
        assert prod["best_merchant"] == "Flipkart"
        assert prod["estimated_price_difference"] == 41.35
        assert prod["verified_savings"] == 0.0

        # Mismatched demo offer is excluded and reported as "No exact match found"
        assert "199" not in reply
        assert "Flipkart: ₹872.03 (Demo Estimate)" in reply
        assert "Amazon: ₹913.38 (Demo Estimate)" in reply
        assert "Meesho: No exact match found" in reply
        assert "Myntra: No exact match found" in reply
        assert "Lowest estimated price: Flipkart at ₹872.03 (Demo Estimate)" in reply
        assert "₹41.35 lower than Amazon at ₹913.38 (Demo Estimate)" in reply
    finally:
        app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = False


def test_build_marketplace_comparison_context_defensively_filters_mismatched_demo_offers():
    summary = {
        "offers": [
            {
                "merchant_slug": "flipkart",
                "merchant_name": "Flipkart",
                "variant_key": "Standard",
                "price": 872.03,
                "delivery_charge": 0.0,
                "total_price": 872.03,
                "availability": "In stock",
                "price_status": "demo_estimate",
                "source_label": "Demo Estimate",
                "is_demo": True,
                "is_verified": False,
                "exact_match": False,
                "match_confidence": "demo",
                "match_conflicts": [],
                "match_label": "Demo Estimate",
            },
            {
                "merchant_slug": "amazon",
                "merchant_name": "Amazon",
                "variant_key": "Standard",
                "price": 913.38,
                "delivery_charge": 0.0,
                "total_price": 913.38,
                "availability": "In stock",
                "price_status": "demo_estimate",
                "source_label": "Demo Estimate",
                "is_demo": True,
                "is_verified": False,
                "exact_match": False,
                "match_confidence": "demo",
                "match_conflicts": [],
                "match_label": "Demo Estimate",
            },
            {
                # Unfiltered dict with match_confidence == "mismatch" must be excluded
                "merchant_slug": "meesho",
                "merchant_name": "Meesho",
                "variant_key": "Standard",
                "price": 299.00,
                "delivery_charge": 0.0,
                "total_price": 299.00,
                "availability": "In stock",
                "price_status": "demo_estimate",
                "source_label": "Demo Estimate",
                "is_demo": True,
                "is_verified": False,
                "exact_match": False,
                "match_confidence": "mismatch",
                "match_conflicts": [],
                "match_label": "No exact match found.",
            },
            {
                # Unfiltered dict with non-empty match_conflicts must be excluded
                "merchant_slug": "myntra",
                "merchant_name": "Myntra",
                "variant_key": "Standard",
                "price": 199.00,
                "delivery_charge": 0.0,
                "total_price": 199.00,
                "availability": "In stock",
                "price_status": "demo_estimate",
                "source_label": "Demo Estimate",
                "is_demo": True,
                "is_verified": False,
                "exact_match": False,
                "match_confidence": "demo",
                "match_conflicts": ["brand_conflict"],
                "match_label": "Demo Estimate",
            },
            {
                # Verified offer with exact_match=False must still be excluded by verified_in_stock
                "merchant_slug": "other",
                "merchant_name": "OtherStore",
                "variant_key": "Standard",
                "price": 500.00,
                "delivery_charge": 0.0,
                "total_price": 500.00,
                "availability": "In stock",
                "price_status": "verified",
                "source_label": "Official API",
                "is_demo": False,
                "is_verified": False,
                "exact_match": False,
                "match_confidence": "low",
                "match_conflicts": [],
                "match_label": "Low Confidence",
            },
        ],
        "marketplace_coverage": [],
        "verified_savings": 0.0,
        "savings_basis": "none",
        "data_status": "demo_estimate",
    }

    ctx = _build_marketplace_comparison_context(summary)

    # Valid Wireless Mouse Demo Estimates are preserved despite exact_match=False
    assert ctx["lowest_estimated_offer"]["merchant_name"] == "Flipkart"
    assert ctx["lowest_estimated_offer"]["total_price"] == 872.03
    assert ctx["highest_estimated_offer"]["merchant_name"] == "Amazon"
    assert ctx["highest_estimated_offer"]["total_price"] == 913.38
    assert ctx["estimated_price_difference"] == 41.35

    # match_confidence and match_conflicts are carried through _serialize_compact_offer()
    by_slug = {o["merchant_slug"]: o for o in ctx["marketplace_offers"]}
    assert by_slug["flipkart"]["match_confidence"] == "demo"
    assert by_slug["flipkart"]["match_conflicts"] == []
    assert by_slug["meesho"]["match_confidence"] == "mismatch"
    assert by_slug["myntra"]["match_conflicts"] == ["brand_conflict"]

    # Verified offer validation remains strict (exact_match=False excluded)
    assert ctx["lowest_verified_offer"] is None
    assert ctx["verified_price_difference"] is None
