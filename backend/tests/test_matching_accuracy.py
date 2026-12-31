import io
from datetime import datetime, timedelta, timezone

from app.ai_modules.matching import classify_product_url, evaluate_offer_match, match_score
from app.comparison import summarize_offers
from app.platforms.amazon import AmazonAdapter
from app.platforms.base import EXPIRED_PRICE_LABEL, PRICE_UNAVAILABLE_LABEL
from app.platforms.flipkart import FlipkartAdapter

from .conftest import PNG_BYTES


class _FakeResponse:
    def __init__(self, status_code=200, json_data=None):
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._json = json_data or {}

    def json(self):
        return self._json


def _create_product(client, headers, **overrides):
    data = {
        "name": "Sony WH-1000XM5 Headphones",
        "brand": "Sony",
        "model_number": "WH1000XM5",
        "description": "Wireless noise cancelling headphones",
        "category": "Electronics",
        "price": "24999",
        "mrp": "29990",
        "stock": "10",
        "variants": '["Black", "Silver"]',
        "specs": '{"Bluetooth": "5.2", "Battery": "30h", "Color": "Black"}',
        "image": (io.BytesIO(PNG_BYTES), "xm5.png"),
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


# ---------- 1. Exact Product Matching ----------


def test_exact_matching_across_brand_model_sku_variant_size_color_and_specs():
    base = {
        "_id": "prod-1",
        "name": "Apple iPhone 15 128GB",
        "brand": "Apple",
        "model_number": "A3090",
        "sku": "IPH15-128-BLK",
        "category": "Electronics",
        "default_variant": "128GB Black",
        "size": "128GB",
        "color": "Black",
        "specs": {"Storage": "128GB", "RAM": "6GB", "Color": "Black"},
    }

    exact = {
        "name": "Apple iPhone 15 128GB",
        "brand": "Apple",
        "model_number": "A3090",
        "sku": "IPH15-128-BLK",
        "category": "Electronics",
        "default_variant": "128GB Black",
        "size": "128GB",
        "color": "Black",
        "specs": {"Storage": "128GB", "RAM": "6GB", "Color": "Black"},
    }
    res = match_score(base, exact)
    assert res["exact_match"] is True
    assert res["confidence"] == "high"
    assert res["confidence_label"] == "Exact Match"
    assert res["conflicts"] == []

    # Different brand must never match
    diff_brand = {**exact, "brand": "Samsung"}
    assert match_score(base, diff_brand)["exact_match"] is False
    assert "brand_conflict" in match_score(base, diff_brand)["conflicts"]

    # Different model must never match
    diff_model = {**exact, "model_number": "A3092"}
    assert match_score(base, diff_model)["exact_match"] is False
    assert "model_conflict" in match_score(base, diff_model)["conflicts"]

    # Different SKU must never match
    diff_sku = {**exact, "sku": "IPH15-256-BLK"}
    assert match_score(base, diff_sku)["exact_match"] is False
    assert "sku_conflict" in match_score(base, diff_sku)["conflicts"]

    # Different color/size/specs must never match
    diff_color = {**exact, "color": "Blue", "specs": {**exact["specs"], "Color": "Blue"}}
    assert match_score(base, diff_color)["exact_match"] is False
    assert "color_conflict" in match_score(base, diff_color)["conflicts"]

    diff_size = {**exact, "size": "256GB", "specs": {**exact["specs"], "Storage": "256GB"}}
    assert match_score(base, diff_size)["exact_match"] is False
    assert "size_conflict" in match_score(base, diff_size)["conflicts"]

    diff_spec = {**exact, "specs": {**exact["specs"], "RAM": "8GB"}}
    assert match_score(base, diff_spec)["exact_match"] is False
    assert "spec_conflict:RAM" in match_score(base, diff_spec)["conflicts"]

    # Similar-looking but different product titles (iPhone 15 vs 16, Pro vs Lite)
    diff_version = {
        "name": "Apple iPhone 16 128GB",
        "brand": "Apple",
        "category": "Electronics",
    }
    prod_no_model = {"name": "Apple iPhone 15 128GB", "brand": "Apple", "category": "Electronics"}
    assert match_score(prod_no_model, diff_version)["exact_match"] is False
    assert "modifier_conflict" in match_score(
        {"name": "Galaxy Buds Pro", "brand": "Samsung"},
        {"name": "Galaxy Buds Lite", "brand": "Samsung"},
    )["conflicts"]
    assert "capacity_conflict" in match_score(
        {"name": "Phone X 128GB", "brand": "BrandX"},
        {"name": "Phone X 256GB", "brand": "BrandX"},
    )["conflicts"]


# ---------- 2. Real Product URL Classification ----------


def test_url_classification_distinguishes_exact_product_vs_search_urls():
    assert classify_product_url("https://www.amazon.in/dp/B09XS7JWHH", "amazon") == {
        "url_type": "exact_product",
        "is_search_url": False,
        "url_label": "View on Amazon",
    }
    assert classify_product_url("https://www.amazon.in/s?k=WH1000XM5", "amazon") == {
        "url_type": "search",
        "is_search_url": True,
        "url_label": "Search on Amazon",
    }
    assert classify_product_url("https://www.flipkart.com/sony-xm5/p/itm12345", "flipkart")["url_label"] == "View on Flipkart"
    assert classify_product_url("https://www.flipkart.com/search?q=sony", "flipkart")["url_label"] == "Search on Flipkart"
    assert classify_product_url("https://www.meesho.com/kurti/p/abc123", "meesho")["url_label"] == "View on Meesho"
    assert classify_product_url("https://www.meesho.com/search?q=kurti", "meesho")["url_label"] == "Search on Meesho"
    assert classify_product_url("https://www.myntra.com/shoes/nike/1234567/buy", "myntra")["url_label"] == "View on Myntra"
    assert classify_product_url("https://www.myntra.com/shoes?rawQuery=shoes", "myntra")["url_label"] == "Search on Myntra"
    assert classify_product_url("", "amazon")["url_type"] == "none"
    assert classify_product_url("javascript:alert(1)", "amazon")["url_type"] == "none"


# ---------- 3. Adapter Candidate Matching (Never Pick Wrong Product) ----------


def test_amazon_and_flipkart_adapters_skip_mismatches_and_pick_exact_match(monkeypatch):
    product = {
        "_id": "p-xm5",
        "name": "Sony WH-1000XM5 Headphones",
        "brand": "Sony",
        "model_number": "WH1000XM5",
        "category": "Electronics",
        "price": 24999,
        "stock": 5,
    }

    def fake_amz(method, url, headers=None, params=None, json=None, data=None, timeout=None):
        return _FakeResponse(
            200,
            {
                "SearchResult": {
                    "Items": [
                        # Wrong brand/model listed first by marketplace search
                        {
                            "ASIN": "B0WRONG",
                            "DetailPageURL": "https://www.amazon.in/dp/B0WRONG",
                            "ItemInfo": {
                                "Title": {"DisplayValue": "Sony WH-1000XM4 Headphones"},
                                "ByLineInfo": {"Brand": {"DisplayValue": "Sony"}},
                                "ManufactureInfo": {"Model": {"DisplayValue": "WH1000XM4"}},
                            },
                            "Offers": {"Listings": [{"Price": {"Amount": 19999}, "Availability": {"Type": "Now"}}]},
                        },
                        # Exact match listed second
                        {
                            "ASIN": "B0EXACTXM5",
                            "DetailPageURL": "https://www.amazon.in/dp/B0EXACTXM5",
                            "ItemInfo": {
                                "Title": {"DisplayValue": "Sony WH-1000XM5 Headphones"},
                                "ByLineInfo": {"Brand": {"DisplayValue": "Sony"}},
                                "ManufactureInfo": {"Model": {"DisplayValue": "WH1000XM5"}},
                            },
                            "Offers": {"Listings": [{"Price": {"Amount": 23999}, "DeliveryInfo": {"IsFreeShippingEligible": True}, "Availability": {"Type": "Now"}}]},
                        },
                    ]
                }
            },
        )

    monkeypatch.setattr("app.platforms.base.requests.request", fake_amz)
    amz_offer = AmazonAdapter().get_offer(
        product,
        {"AMAZON_PAAPI_KEY": "k", "AMAZON_PAAPI_SECRET": "s", "AMAZON_PARTNER_TAG": "t"},
    )
    assert amz_offer["is_demo"] is False
    assert amz_offer["price"] == 23999.0
    assert amz_offer["sku"] == "B0EXACTXM5"
    assert amz_offer["url_type"] == "exact_product"
    assert amz_offer["url_label"] == "View on Amazon"
    assert amz_offer["match_label"] == "Exact Match"

    # Flipkart returning ONLY a wrong brand falls back to Demo Estimate (never attaches wrong item as verified)
    def fake_fk(method, url, headers=None, params=None, json=None, data=None, timeout=None):
        return _FakeResponse(
            200,
            {
                "products": [
                    {
                        "productBaseInfoV1": {
                            "title": "Boat Rockerz 450 Headphones",
                            "productBrand": "boAt",
                            "productId": "FKWRONG",
                            "flipkartSpecialPrice": {"amount": 1299},
                            "inStock": True,
                            "productUrl": "https://www.flipkart.com/boat/p/wrong",
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr("app.platforms.base.requests.request", fake_fk)
    fk_offer = FlipkartAdapter().get_offer(
        product,
        {"FLIPKART_AFFILIATE_ID": "id", "FLIPKART_AFFILIATE_TOKEN": "tok"},
    )
    assert fk_offer["is_demo"] is True
    assert fk_offer["fallback_reason"] == "api_unavailable"
    assert fk_offer["is_search_url"] is True
    assert fk_offer["url_label"] == "Search on Flipkart"


# ---------- 4. Missing Marketplaces, Savings, Unavailable & Expired Prices ----------


def test_savings_only_from_comparable_verified_offers_and_coverage_reports_missing():
    product = {
        "_id": "prod-s1",
        "name": "Sony WH-1000XM5",
        "brand": "Sony",
        "model_number": "WH1000XM5",
        "price": 25000,
        "mrp": 29990,
    }
    now = datetime.now(timezone.utc)
    expired_ts = now - timedelta(hours=48)

    # Case A: ONLY Demo Estimates -> verified_savings MUST be 0.0, cheapest_verified_offer None
    demo_only = summarize_offers(
        product,
        [
            {"product_id": "prod-s1", "merchant_slug": "amazon", "merchant_name": "Amazon", "price": 24000, "delivery_charge": 0, "total_price": 24000, "availability": "In stock", "variant_key": "Standard", "is_demo": True, "source": "demo_adapter", "last_updated": now},
            {"product_id": "prod-s1", "merchant_slug": "flipkart", "merchant_name": "Flipkart", "price": 22000, "delivery_charge": 0, "total_price": 22000, "availability": "In stock", "variant_key": "Standard", "is_demo": True, "source": "demo_adapter", "last_updated": now},
        ],
    )
    assert demo_only["cheapest_verified_offer"] is None
    assert demo_only["verified_savings"] == 0.0
    assert demo_only["savings_basis"] == "none"
    cov_map = {c["merchant_slug"]: c for c in demo_only["marketplace_coverage"]}
    assert cov_map["meesho"]["status_label"] == "No exact match found."
    assert cov_map["myntra"]["status_label"] == "No exact match found."
    assert cov_map["meesho"]["search_label"] == "Search on Meesho"

    # Case B: Expired + Unavailable + Mismatched offers excluded from verified comparison
    mixed = summarize_offers(
        product,
        [
            # Fresh verified Amazon
            {"product_id": "prod-s1", "brand": "Sony", "model_number": "WH1000XM5", "merchant_slug": "amazon", "merchant_name": "Amazon", "price": 23500, "delivery_charge": 0, "availability": "In stock", "variant_key": "Standard", "is_demo": False, "source": "amazon_paapi", "product_url": "https://www.amazon.in/dp/B0XM5", "last_updated": now},
            # Fresh verified Flipkart (slightly higher with delivery)
            {"product_id": "prod-s1", "brand": "Sony", "model_number": "WH1000XM5", "merchant_slug": "flipkart", "merchant_name": "Flipkart", "price": 24000, "delivery_charge": 200, "availability": "In stock", "variant_key": "Standard", "is_demo": False, "source": "flipkart_affiliate_api", "product_url": "https://www.flipkart.com/xm5/p/itm1", "last_updated": now},
            # Expired live offer (48h old) must NOT drive savings or best verified offer
            {"product_id": "prod-s1", "brand": "Sony", "model_number": "WH1000XM5", "merchant_slug": "meesho", "merchant_name": "Meesho", "price": 19000, "delivery_charge": 0, "availability": "In stock", "variant_key": "Standard", "is_demo": False, "source": "meesho_partner_api", "last_updated": expired_ts},
            # Mismatched brand must be rejected entirely
            {"product_id": "prod-s1", "brand": "Bose", "model_number": "QC45", "merchant_slug": "myntra", "merchant_name": "Myntra", "price": 15000, "delivery_charge": 0, "availability": "In stock", "variant_key": "Standard", "is_demo": False, "source": "myntra_partner_api", "last_updated": now},
        ],
    )
    assert mixed["cheapest_verified_offer"]["merchant_slug"] == "amazon"
    assert mixed["cheapest_verified_offer"]["total_price"] == 23500.0
    assert mixed["verified_savings"] == 700.0  # 24200 - 23500 (excludes expired 19000 & mismatched 15000)
    assert mixed["savings_basis"] == "verified_offers"
    assert mixed["expired_offer_count"] == 1
    assert mixed["mismatched_offer_count"] == 1
    cov2 = {c["merchant_slug"]: c for c in mixed["marketplace_coverage"]}
    assert cov2["meesho"]["status"] == "expired"
    assert cov2["meesho"]["status_label"] == EXPIRED_PRICE_LABEL
    assert cov2["myntra"]["status"] == "no_exact_match"
    assert cov2["myntra"]["status_label"] == "No exact match found."


def test_unavailable_offer_endpoint_and_ai_assistant_honesty(app, client, auth_headers, monkeypatch):
    prod = _create_product(client, auth_headers)

    # Admin marks an offer as explicitly unavailable (never invents a price)
    res = client.post(
        f"/api/admin/products/{prod['id']}/offers",
        json={
            "merchant_slug": "meesho",
            "is_unavailable": True,
            "variant_key": "Black",
            "product_url": "https://www.meesho.com/search?q=WH1000XM5",
        },
        headers=auth_headers,
    )
    assert res.status_code == 200
    saved = res.get_json()["offer"]
    assert saved["is_unavailable"] is True
    assert saved["price"] is None
    assert saved["total_price"] is None
    assert saved["availability"] == PRICE_UNAVAILABLE_LABEL
    assert saved["source_label"] == PRICE_UNAVAILABLE_LABEL
    assert saved["url_label"] == "Search on Meesho"

    # AI fallback assistant clearly labels Demo Estimate instead of pretending it's verified
    app.config["GEMINI_API_KEY"] = ""
    app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = True
    try:
        ai_res = client.post("/api/assistant/chat", json={"message": "Sony headphones"})
        assert ai_res.status_code == 200
        body = ai_res.get_json()
        assert body["mode"] == "fallback"
        assert "Demo Estimate" in body["reply"] or "verified live price unavailable" in body["reply"]
    finally:
        app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = False

    # Existing auth & shopper dashboard remain intact
    monkeypatch.setattr("app.users.send_welcome_email", lambda u: True)
    reg = client.post(
        "/api/auth/register",
        json={"name": "Match Shopper", "email": "match@example.com", "password": "password123"},
    )
    assert reg.status_code == 201
    user_headers = {"Authorization": f"Bearer {reg.get_json()['access_token']}"}
    dash = client.get("/api/user/dashboard", headers=user_headers)
    assert dash.status_code == 200
    assert "summary" in dash.get_json()

    # Check evaluate_offer_match rejects conflicting variant directly
    eval_res = evaluate_offer_match(
        {"_id": prod["id"], "name": prod["name"], "brand": "Sony", "model_number": "WH1000XM5", "variants": ["Black", "Silver"]},
        {"product_id": prod["id"], "brand": "Sony", "model_number": "WH1000XM5", "variant_key": "Silver", "is_demo": False, "source": "amazon_paapi"},
        requested_variant="Black",
    )
    assert eval_res["exact_match"] is False
    assert "variant_conflict" in eval_res["conflicts"]
