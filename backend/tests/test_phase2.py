import io
import math
from datetime import datetime, timezone

import requests

from app.comparison import match_product_offers, summarize_offers
from app.db import get_db
from app.platforms import ADAPTERS, clear_adapter_caches, get_platform_statuses, sync_offers_for_product
from app.platforms.amazon import AmazonAdapter, _sign_paapi_headers
from app.platforms.base import DEMO_SOURCE_LABEL, OFFICIAL_API_SOURCE_LABEL
from app.platforms.flipkart import FlipkartAdapter
from app.platforms.meesho import MeeshoAdapter
from app.platforms.myntra import MyntraAdapter

from .conftest import PNG_BYTES


def _create_product(client, headers, **overrides):
    data = {
        "name": "Phase 2 Test Headphones",
        "brand": "AudioBrand",
        "model_number": "AB-100",
        "description": "Wireless headphones with balanced sound",
        "category": "Electronics",
        "price": "2000",
        "mrp": "3000",
        "rating": "4.6",
        "stock": "10",
        "variants": '["Black", "Silver"]',
        "image": (io.BytesIO(PNG_BYTES), "item.png"),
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


def _register_user(client, monkeypatch, email="alerts-p2@example.com", name="Alert Shopper"):
    monkeypatch.setattr("app.users.send_welcome_email", lambda u: True)
    res = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "phone": "9876543210", "password": "password123"},
    )
    assert res.status_code == 201, res.get_json()
    return res.get_json()


class _FakeResponse:
    def __init__(self, status_code=200, json_data=None):
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._json = json_data or {}

    def json(self):
        return self._json


# ---------- 1. Demo Estimate labeling & secret safety ----------


def test_adapters_label_demo_estimate_and_never_expose_secrets(app, client):
    clear_adapter_caches()
    with app.app_context():
        db = get_db()
        app.config["AMAZON_PAAPI_KEY"] = "AMZ-SECRET-KEY-999"
        app.config["AMAZON_PAAPI_SECRET"] = "AMZ-SUPER-SECRET-888"
        app.config["AMAZON_PARTNER_TAG"] = ""  # Incomplete credentials -> Demo Estimate
        app.config["FLIPKART_AFFILIATE_ID"] = ""
        app.config["FLIPKART_AFFILIATE_TOKEN"] = ""
        app.config["MEESHO_PARTNER_API_KEY"] = "MEESHO-KEY-777"
        app.config["MEESHO_PARTNER_API_URL"] = ""  # Key without endpoint -> partner_endpoint_required
        app.config["MYNTRA_PARTNER_API_KEY"] = ""
        app.config["MYNTRA_PARTNER_API_URL"] = ""

        statuses = {s["slug"]: s for s in get_platform_statuses(db, app.config)}
        assert statuses["amazon"]["mode"] == "demo_adapter"
        assert statuses["amazon"]["source_label"] == DEMO_SOURCE_LABEL
        assert statuses["amazon"]["api_status"] == "credentials_missing"
        assert statuses["amazon"]["missing_credentials"] == ["AMAZON_PARTNER_TAG"]

        assert statuses["meesho"]["mode"] == "demo_adapter"
        assert statuses["meesho"]["source_label"] == DEMO_SOURCE_LABEL
        assert statuses["meesho"]["credentials_configured"] is True
        assert statuses["meesho"]["has_live_endpoint"] is False
        assert statuses["meesho"]["api_status"] == "partner_endpoint_required"

    resp = client.get("/api/platforms")
    assert resp.status_code == 200
    raw_text = resp.get_data(as_text=True)
    assert "AMZ-SECRET-KEY-999" not in raw_text
    assert "AMZ-SUPER-SECRET-888" not in raw_text
    assert "MEESHO-KEY-777" not in raw_text


# ---------- 2. Official Partner API hooks (Amazon, Flipkart, Meesho, Myntra) ----------


def test_amazon_paapi_sigv4_headers_and_live_offer_hook(monkeypatch):
    headers = _sign_paapi_headers(
        host="webservices.amazon.in",
        region="eu-west-1",
        access_key="AKIAFAKE",
        secret_key="SECRETFAKE",
        payload_bytes=b'{"Keywords":"test"}',
        now=datetime(2026, 12, 31, 8, 0, 0, tzinfo=timezone.utc),
    )
    assert headers["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=AKIAFAKE/20261231/eu-west-1/ProductAdvertisingAPI/aws4_request")
    assert headers["X-Amz-Date"] == "20261231T080000Z"
    assert headers["X-Amz-Target"] == "com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems"

    captured = {}

    def fake_request(method, url, headers=None, params=None, json=None, data=None, timeout=None):
        captured["method"] = method
        captured["url"] = url
        captured["timeout"] = timeout
        captured["has_sig"] = str((headers or {}).get("Authorization", "")).startswith("AWS4-HMAC-SHA256")
        return _FakeResponse(
            200,
            {
                "SearchResult": {
                    "Items": [
                        {
                            "DetailPageURL": "https://www.amazon.in/dp/B0TEST123",
                            "Offers": {
                                "Listings": [
                                    {
                                        "Price": {"Amount": 1849.5},
                                        "DeliveryInfo": {"IsFreeShippingEligible": True},
                                        "Availability": {"Type": "Now", "Message": "In stock"},
                                    }
                                ]
                            },
                        }
                    ]
                }
            },
        )

    monkeypatch.setattr("app.platforms.base.requests.request", fake_request)
    adapter = AmazonAdapter()
    cfg = {
        "AMAZON_PAAPI_KEY": "AKIAFAKE",
        "AMAZON_PAAPI_SECRET": "SECRETFAKE",
        "AMAZON_PARTNER_TAG": "pricepilot-21",
        "PLATFORM_API_TIMEOUT_SECONDS": 5,
        "PLATFORM_API_MAX_RETRIES": 1,
        "PLATFORM_CACHE_TTL_SECONDS": 300,
    }
    offer = adapter.get_offer({"_id": "p-amz-1", "name": "Test Item", "model_number": "AB-100", "price": 2000, "stock": 5}, cfg)
    assert captured == {
        "method": "POST",
        "url": "https://webservices.amazon.in/paapi5/searchitems",
        "timeout": 5,
        "has_sig": True,
    }
    assert offer["is_demo"] is False
    assert offer["source"] == "amazon_paapi"
    assert offer["source_label"] == OFFICIAL_API_SOURCE_LABEL
    assert offer["price"] == 1849.5
    assert offer["delivery_charge"] == 0.0
    assert offer["total_price"] == 1849.5
    assert offer["delivery_estimated"] is False
    assert offer["product_url"] == "https://www.amazon.in/dp/B0TEST123"


def test_flipkart_affiliate_live_offer_includes_shipping_charge(monkeypatch):
    captured = {}

    def fake_request(method, url, headers=None, params=None, json=None, data=None, timeout=None):
        captured["headers"] = headers
        captured["params"] = params
        return _FakeResponse(
            200,
            {
                "products": [
                    {
                        "productBaseInfoV1": {
                            "flipkartSpecialPrice": {"amount": 1499},
                            "inStock": True,
                            "productUrl": "https://www.flipkart.com/item-123",
                        },
                        "productShippingInfoV1": {
                            "shippingCharges": {"amount": 49},
                        },
                    }
                ]
            },
        )

    monkeypatch.setattr("app.platforms.base.requests.request", fake_request)
    adapter = FlipkartAdapter()
    cfg = {
        "FLIPKART_AFFILIATE_ID": "fk-id",
        "FLIPKART_AFFILIATE_TOKEN": "fk-token",
        "PLATFORM_API_TIMEOUT_SECONDS": 4,
    }
    offer = adapter.get_offer({"_id": "p-fk-1", "name": "Test Item", "price": 1700, "stock": 2}, cfg)
    assert captured["headers"]["Fk-Affiliate-Id"] == "fk-id"
    assert captured["headers"]["Fk-Affiliate-Token"] == "fk-token"
    assert offer["is_demo"] is False
    assert offer["source"] == "flipkart_affiliate_api"
    assert offer["source_label"] == OFFICIAL_API_SOURCE_LABEL
    assert offer["price"] == 1499.0
    assert offer["delivery_charge"] == 49.0
    assert offer["total_price"] == 1548.0
    assert offer["delivery_estimated"] is False


def test_meesho_and_myntra_partner_hooks_only_call_when_endpoint_configured(monkeypatch):
    calls = []

    def fake_request(method, url, headers=None, params=None, json=None, data=None, timeout=None):
        calls.append(url)
        return _FakeResponse(
            200,
            {
                "offers": [
                    {
                        "price": 799,
                        "delivery_charge": 25,
                        "availability": "In stock",
                        "product_url": f"{url}/item",
                        "variant_key": "M",
                    }
                ]
            },
        )

    monkeypatch.setattr("app.platforms.base.requests.request", fake_request)

    meesho = MeeshoAdapter()
    # Key without URL must NOT make any HTTP call
    demo_meesho = meesho.get_offer(
        {"_id": "p-m-1", "name": "Kurti", "price": 900, "stock": 3},
        {"MEESHO_PARTNER_API_KEY": "key-only"},
    )
    assert calls == []
    assert demo_meesho["is_demo"] is True
    assert demo_meesho["fallback_reason"] == "partner_endpoint_required"
    assert demo_meesho["source_label"] == DEMO_SOURCE_LABEL

    # With endpoint URL, calls partner API
    live_meesho = meesho.get_offer(
        {"_id": "p-m-2", "name": "Kurti", "price": 900, "stock": 3},
        {"MEESHO_PARTNER_API_KEY": "key-1", "MEESHO_PARTNER_API_URL": "https://partner.meesho.example/offers"},
    )
    assert calls == ["https://partner.meesho.example/offers"]
    assert live_meesho["is_demo"] is False
    assert live_meesho["total_price"] == 824.0
    assert live_meesho["variant_key"] == "M"

    myntra = MyntraAdapter()
    live_myntra = myntra.get_offer(
        {"_id": "p-my-1", "name": "Sneakers", "price": 1200, "stock": 4},
        {"MYNTRA_PARTNER_API_KEY": "key-2", "MYNTRA_PARTNER_API_URL": "https://partner.myntra.example/offers"},
    )
    assert calls[-1] == "https://partner.myntra.example/offers"
    assert live_myntra["is_demo"] is False
    assert live_myntra["source"] == "myntra_partner_api"
    assert live_myntra["total_price"] == 824.0


# ---------- 3. Timeout, Retry, Error Handling & Caching ----------


def test_adapter_retries_transient_errors_and_caches_responses(monkeypatch):
    monkeypatch.setattr("app.platforms.base.time.sleep", lambda *_: None)
    attempts = {"count": 0}

    def fake_request(method, url, headers=None, params=None, json=None, data=None, timeout=None):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise requests.Timeout("timed out")
        if attempts["count"] == 2:
            return _FakeResponse(503, {"error": "busy"})
        return _FakeResponse(
            200,
            {
                "products": [
                    {
                        "productBaseInfoV1": {
                            "flipkartSpecialPrice": {"amount": 999},
                            "inStock": True,
                            "productUrl": "https://www.flipkart.com/retry-ok",
                        },
                        "productShippingInfoV1": {"shippingCharges": {"amount": 0}},
                    }
                ]
            },
        )

    monkeypatch.setattr("app.platforms.base.requests.request", fake_request)
    adapter = FlipkartAdapter()
    cfg = {
        "FLIPKART_AFFILIATE_ID": "fk-id",
        "FLIPKART_AFFILIATE_TOKEN": "fk-token",
        "PLATFORM_API_TIMEOUT_SECONDS": 3,
        "PLATFORM_API_MAX_RETRIES": 2,
        "PLATFORM_CACHE_TTL_SECONDS": 300,
    }
    product = {"_id": "p-cache-1", "name": "Cable", "price": 1000, "stock": 5}

    first = adapter.get_offer(product, cfg)
    second = adapter.get_offer(product, cfg)
    assert attempts["count"] == 3  # timeout -> 503 -> 200
    assert first["is_demo"] is False
    assert first["price"] == 999.0
    assert second["price"] == 999.0  # served from cache

    adapter.clear_cache()
    adapter.get_offer(product, cfg)
    assert attempts["count"] == 4


def test_sync_preserves_existing_live_offer_when_api_falls_back(app, client, auth_headers, monkeypatch):
    monkeypatch.setattr("app.platforms.base.time.sleep", lambda *_: None)
    prod = _create_product(client, auth_headers, name="Live Sync Item", price="1500")
    clear_adapter_caches()

    def fake_fail(*args, **kwargs):
        raise requests.ConnectionError("network down")

    monkeypatch.setattr("app.platforms.base.requests.request", fake_fail)

    with app.app_context():
        db = get_db()
        app.config["FLIPKART_AFFILIATE_ID"] = "fk-id"
        app.config["FLIPKART_AFFILIATE_TOKEN"] = "fk-token"
        app.config["PLATFORM_API_MAX_RETRIES"] = 0

        # Seed a previously stored live API offer
        db.product_offers.update_one(
            {"product_id": prod["id"], "merchant_slug": "flipkart", "variant_key": "Standard"},
            {
                "$set": {
                    "merchant_name": "Flipkart",
                    "price": 1350.0,
                    "delivery_charge": 0.0,
                    "total_price": 1350.0,
                    "availability": "In stock",
                    "product_url": "https://www.flipkart.com/live",
                    "is_demo": False,
                    "source": "flipkart_affiliate_api",
                    "source_label": OFFICIAL_API_SOURCE_LABEL,
                    "last_updated": datetime.now(timezone.utc),
                }
            },
            upsert=True,
        )

        raw_doc = db.products.find_one({"_id": db.products.find_one({"name": "Live Sync Item"})["_id"]})
        sync_offers_for_product(db, raw_doc, app.config, only_missing=False, platform_slug="flipkart")
        stored = db.product_offers.find_one({"product_id": prod["id"], "merchant_slug": "flipkart"})
        assert stored["is_demo"] is False
        assert stored["price"] == 1350.0


# ---------- 4. Accurate variant, delivery charge & total price comparison ----------


def test_comparison_recomputes_total_price_and_isolates_variants():
    product = {"_id": "p-cmp", "name": "Smartphone", "price": 20000, "mrp": 24000}
    offers = [
        # Lower base price BUT high delivery charge, plus stale stored total_price
        {
            "product_id": "p-cmp",
            "matched_title": "Smartphone",
            "merchant_slug": "amazon",
            "merchant_name": "Amazon",
            "price": 19500,
            "delivery_charge": 400,
            "total_price": 19500,  # intentionally stale
            "availability": "In stock",
            "variant_key": "128GB",
            "is_demo": False,
            "source": "amazon_paapi",
        },
        # Demo estimate must NEVER override a verified offer or inflate savings
        {
            "product_id": "p-cmp",
            "merchant_slug": "flipkart",
            "merchant_name": "Flipkart",
            "price": 19700,
            "delivery_charge": 0,
            "total_price": 19700,
            "availability": "In stock",
            "variant_key": "128GB",
            "is_demo": True,
            "source": "demo_adapter",
        },
        # Different variant must never mix into 128GB summary
        {
            "product_id": "p-cmp",
            "merchant_slug": "meesho",
            "merchant_name": "Meesho",
            "price": 18000,
            "delivery_charge": 0,
            "total_price": 18000,
            "availability": "In stock",
            "variant_key": "64GB",
            "is_demo": True,
            "source": "demo_adapter",
        },
    ]

    matched = match_product_offers(product, offers, variant_key="128GB")
    assert len(matched) == 2
    assert matched[0]["merchant_slug"] == "amazon"  # verified always ranked above demo estimate

    summary = summarize_offers(product, offers, variant_key="128GB")
    assert summary["cheapest_verified_offer"]["merchant_slug"] == "amazon"
    assert summary["best_verified_deal"]["merchant_slug"] == "amazon"
    assert summary["lowest_total_price"] == 19900.0
    assert summary["verified_savings"] == 4100.0  # MRP 24000 - verified 19900 (never demo)
    assert summary["savings_basis"] == "verified_vs_mrp"
    assert summary["data_status"] == "mixed"
    assert summary["best_deal_label"] == OFFICIAL_API_SOURCE_LABEL
    assert summary["available_variants"] == ["128GB", "64GB"]
    amazon_serialized = next(o for o in summary["offers"] if o["merchant_slug"] == "amazon")
    assert amazon_serialized["total_price"] == 19900.0
    assert amazon_serialized["source_label"] == OFFICIAL_API_SOURCE_LABEL
    flipkart_serialized = next(o for o in summary["offers"] if o["merchant_slug"] == "flipkart")
    assert flipkart_serialized["source_label"] == DEMO_SOURCE_LABEL

    # Requesting a non-existent variant returns 0 offers (never leaks another variant)
    empty = summarize_offers(product, offers, variant_key="512GB")
    assert empty["offer_count"] == 0
    assert empty["data_status"] == "unavailable"


# ---------- 5. Platform category management ----------


def test_platform_category_management_and_custom_category_attachment(app, client, auth_headers):
    # Create custom category attached to Amazon and Myntra only
    add_cat = client.post(
        "/api/admin/categories",
        json={"name": "Smart Home", "platforms": ["amazon", "myntra"]},
        headers=auth_headers,
    )
    assert add_cat.status_code == 201
    assert set(add_cat.get_json()["category"]["platforms"]) == {"amazon", "myntra"}

    # Reject unknown category name in platform PATCH
    bad = client.patch(
        "/api/admin/platforms/amazon",
        json={"categories": ["Electronics", "NonExistentCategory"]},
        headers=auth_headers,
    )
    assert bad.status_code == 400

    # Restrict Amazon explicitly to Electronics + Smart Home (sets categories_customized=True)
    upd = client.patch(
        "/api/admin/platforms/amazon",
        json={"categories": ["electronics", "smart home"]},
        headers=auth_headers,
    )
    assert upd.status_code == 200
    platforms = {p["slug"]: p for p in upd.get_json()["platforms"]}
    assert platforms["amazon"]["categories"] == ["Electronics", "Smart Home"]
    assert platforms["amazon"]["categories_customized"] is True

    # Creating a Fashion product must NOT auto-sync an Amazon offer because Amazon was customized
    fashion = _create_product(client, auth_headers, name="Linen Shirt", category="Fashion", price="1299")
    with app.app_context():
        db = get_db()
        assert db.product_offers.find_one({"product_id": fashion["id"], "merchant_slug": "amazon"}) is None
        assert db.product_offers.find_one({"product_id": fashion["id"], "merchant_slug": "flipkart"}) is not None

    # Platform-scoped sync only syncs the requested platform and returns counts
    smart_prod = _create_product(client, auth_headers, name="Smart Plug", category="Smart Home", price="999")
    sync_res = client.post("/api/admin/platforms/amazon/sync", headers=auth_headers)
    assert sync_res.status_code == 200
    sync_body = sync_res.get_json()
    assert sync_body["synced_count"] >= 1
    assert sync_body["demo_count"] >= 1
    with app.app_context():
        assert get_db().product_offers.find_one({"product_id": smart_prod["id"], "merchant_slug": "amazon"}) is not None


# ---------- 6. Price-alert target recalculation when shoppers change products ----------


def test_price_alert_recalculates_when_product_variant_or_target_changes(app, client, auth_headers, monkeypatch):
    p1 = _create_product(client, auth_headers, name="Earbuds A", price="3000")
    p2 = _create_product(client, auth_headers, name="Headset B", price="5000")

    reg = _register_user(client, monkeypatch)
    user_headers = {"Authorization": f"Bearer {reg['access_token']}"}
    sent_emails = []
    monkeypatch.setattr(
        "app.wishlist_alerts.send_price_alert_email",
        lambda *args, **kwargs: sent_emails.append((args[2], args[3])) or True,
    )

    # Set admin-verified offers for deterministic alert prices
    client.post(
        f"/api/admin/products/{p1['id']}/offers",
        json={"merchant_slug": "flipkart", "price": 2400, "delivery_charge": 50, "availability": "In stock", "variant_key": "Standard"},
        headers=auth_headers,
    )
    client.post(
        f"/api/admin/products/{p2['id']}/offers",
        json={"merchant_slug": "amazon", "price": 4200, "delivery_charge": 100, "availability": "In stock", "variant_key": "Black"},
        headers=auth_headers,
    )
    client.post(
        f"/api/admin/products/{p2['id']}/offers",
        json={"merchant_slug": "flipkart", "price": 3500, "delivery_charge": 0, "availability": "In stock", "variant_key": "Silver"},
        headers=auth_headers,
    )

    # Reject non-finite target price
    assert client.post(
        "/api/alerts",
        json={"product_id": p1["id"], "target_price": float("nan")},
        headers=user_headers,
    ).status_code == 400

    # Create alert on p1 with target 2500 -> triggers immediately because total_price=2450 (2400+50)
    create_res = client.post(
        "/api/alerts",
        json={"product_id": p1["id"], "target_price": 2500},
        headers=user_headers,
    )
    assert create_res.status_code == 201
    alert = create_res.get_json()["alert"]
    assert alert["status"] == "triggered"
    assert alert["current_price"] == 2450.0
    assert alert["price_difference"] == -50.0
    assert alert["target_reached"] is True
    assert alert["current_merchant"] == "Flipkart"

    # Switch alert to p2 (Black variant total=4300) keeping target 2500:
    # must reset status to active, clear stale triggered fields, and recalculate difference!
    switch_res = client.patch(
        f"/api/alerts/{alert['alert_id']}",
        json={"product_id": p2["id"], "variant_key": "Black"},
        headers=user_headers,
    )
    assert switch_res.status_code == 200
    switched = switch_res.get_json()["alert"]
    assert switched["product_id"] == p2["id"]
    assert switched["product_name"] == "Headset B"
    assert switched["variant_key"] == "Black"
    assert switched["status"] == "active"
    assert switched["triggered_at"] is None
    assert switched["last_triggered_price"] is None
    assert switched["current_price"] == 4300.0
    assert switched["price_difference"] == 1800.0
    assert switched["target_reached"] is False

    # Switch variant to Silver (total=3500) AND raise target to 3600 -> triggers immediately for Headset B
    retrigger_res = client.patch(
        f"/api/alerts/{alert['alert_id']}",
        json={"variant_key": "Silver", "target_price": 3600},
        headers=user_headers,
    )
    assert retrigger_res.status_code == 200
    retriggered = retrigger_res.get_json()["alert"]
    assert retriggered["status"] == "triggered"
    assert retriggered["current_price"] == 3500.0
    assert retriggered["price_difference"] == -100.0
    assert retriggered["target_reached"] is True
    assert len(sent_emails) == 2
    assert sent_emails[0] == ("Earbuds A", 2450.0)
    assert sent_emails[1] == ("Headset B", 3500.0)
