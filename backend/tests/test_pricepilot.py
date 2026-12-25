import io

from app.ai_modules import (
    analyze_price_trend,
    analyze_product_sentiment,
    match_score,
    recommend_products,
)
from app.comparison import match_product_offers, summarize_offers
from app.platforms import get_platform_statuses
from app.security import reset_rate_limits
from .conftest import PNG_BYTES


def _create_product(client, headers, **overrides):
    data = {
        "name": "Sony WH-1000XM5 Headphones",
        "brand": "Sony",
        "model_number": "WH1000XM5",
        "description": "Wireless ergonomic noise-cancelling headphones with long battery life.",
        "category": "Electronics",
        "price": "24999",
        "mrp": "29990",
        "rating": "4.7",
        "stock": "15",
        "is_trending": "true",
        "specs": '{"Bluetooth": "5.2", "Battery": "30h"}',
        "variants": '["Black", "Silver"]',
        "image": (io.BytesIO(PNG_BYTES), "headphones.png"),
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


def _register_user(client, monkeypatch, email="shopper@example.com", name="Arun Shopper"):
    monkeypatch.setattr("app.users.send_welcome_email", lambda u: True)
    res = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "phone": "9876543210", "password": "password123"},
    )
    assert res.status_code == 201, res.get_json()
    return res.get_json()


def test_user_registration_login_profile_and_logout(client, monkeypatch):
    reg = _register_user(client, monkeypatch)
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert reg["user"]["role"] == "user"
    assert reg["welcome_email_sent"] is True

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={"name": "Dup", "email": "shopper@example.com", "password": "password123"},
    )
    assert dup.status_code == 409

    # Profile update & me
    upd = client.patch("/api/auth/profile", json={"name": "Arun K", "email_alerts": False}, headers=headers)
    assert upd.status_code == 200
    assert upd.get_json()["user"]["name"] == "Arun K"
    assert upd.get_json()["user"]["email_alerts"] is False

    # Password change & re-login
    chg = client.post(
        "/api/auth/change-password",
        json={"current_password": "password123", "new_password": "newpassword123"},
        headers=headers,
    )
    assert chg.status_code == 200

    # Logout revokes token
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401

    login_res = client.post(
        "/api/auth/login",
        json={"email": "shopper@example.com", "password": "newpassword123"},
    )
    assert login_res.status_code == 200
    assert login_res.get_json()["access_token"]


def test_variant_matching_and_comparison_calculations():
    product = {"_id": "p1", "name": "Phone", "brand": "BrandX", "model_number": "X100", "price": 15000, "mrp": 18000}
    offers = [
        {"merchant_slug": "amazon", "merchant_name": "Amazon", "price": 15200, "delivery_charge": 0, "total_price": 15200, "availability": "In stock", "variant_key": "128GB", "is_demo": False},
        {"merchant_slug": "flipkart", "merchant_name": "Flipkart", "price": 14800, "delivery_charge": 50, "total_price": 14850, "availability": "In stock", "variant_key": "128GB", "is_demo": False},
        {"merchant_slug": "meesho", "merchant_name": "Meesho", "price": 17900, "delivery_charge": 0, "total_price": 17900, "availability": "In stock", "variant_key": "256GB", "is_demo": False},
    ]

    matched_128 = match_product_offers(product, offers, variant_key="128GB")
    assert len(matched_128) == 2
    assert all(o["variant_key"] == "128GB" for o in matched_128)

    summary = summarize_offers(product, offers, variant_key="128GB")
    assert summary["best_verified_deal"]["merchant_slug"] == "flipkart"
    assert summary["lowest_total_price"] == 14850.0
    assert summary["verified_savings"] == 350.0


def test_product_search_suggestions_compare_and_price_history(client, auth_headers):
    p1 = _create_product(client, auth_headers, name="Boat Rockerz 450", brand="boAt", price="1499", mrp="2990")
    p2 = _create_product(client, auth_headers, name="JBL Tune 510BT", brand="JBL", price="2799", mrp="4499")

    # Search, brand filter, sort, pagination
    search_res = client.get("/api/products?brand=boAt&sort=lowest_price&page=1&limit=5")
    assert search_res.status_code == 200
    body = search_res.get_json()
    assert body["total"] == 1
    assert body["products"][0]["name"] == "Boat Rockerz 450"

    # Suggestions
    sugg = client.get("/api/products/suggestions?q=JBL").get_json()["suggestions"]
    assert len(sugg) == 1
    assert sugg[0]["id"] == p2["id"]

    # Categories & Deals
    cats = client.get("/api/categories").get_json()["categories"]
    assert any(c["name"] == "Electronics" and c["product_count"] == 2 for c in cats)
    deals = client.get("/api/deals?type=best").get_json()["deals"]
    assert len(deals) == 2

    # Multi-product comparison
    cmp_res = client.get(f"/api/compare?ids={p1['id']},{p2['id']}")
    assert cmp_res.status_code == 200
    assert len(cmp_res.get_json()["items"]) == 2

    # Price history never fabricates past records beyond actual snapshots
    hist = client.get(f"/api/products/{p1['id']}/price-history").get_json()
    assert hist["current_price"] == 1499.0
    assert len(hist["records"]) == 1

    # Admin updates merchant offer -> records snapshot
    offer_res = client.post(
        f"/api/admin/products/{p1['id']}/offers",
        json={
            "merchant_slug": "flipkart",
            "price": 1299,
            "delivery_charge": 0,
            "availability": "In stock",
            "variant_key": "Standard",
            "product_url": "https://www.flipkart.com/boat-450",
        },
        headers=auth_headers,
    )
    assert offer_res.status_code == 200
    hist2 = client.get(f"/api/products/{p1['id']}/price-history").get_json()
    assert len(hist2["records"]) == 2
    assert hist2["min_recorded_price"] == 1299.0


def test_wishlist_price_alerts_and_no_duplicate_notifications(client, auth_headers, monkeypatch):
    p = _create_product(client, auth_headers, name="Smart Watch Pro", price="2999")
    reg = _register_user(client, monkeypatch, email="alerts@example.com")
    user_headers = {"Authorization": f"Bearer {reg['access_token']}"}

    # Wishlist add / list / remove
    assert client.post("/api/wishlist", json={"product_id": p["id"]}, headers=user_headers).status_code == 201
    wl = client.get("/api/wishlist", headers=user_headers).get_json()["items"]
    assert len(wl) == 1
    assert client.delete(f"/api/wishlist/{p['id']}", headers=user_headers).status_code == 200

    # Create alert above lowest price vs below lowest price
    alert_res = client.post(
        "/api/alerts",
        json={"product_id": p["id"], "target_price": 2500},
        headers=user_headers,
    )
    assert alert_res.status_code == 201
    alert = alert_res.get_json()["alert"]
    assert alert["status"] == "active"

    sent_emails = []
    monkeypatch.setattr(
        "app.wishlist_alerts.send_price_alert_email",
        lambda *args, **kwargs: sent_emails.append(args[0]) or True,
    )

    # Admin updates Flipkart offer below target price (₹2400) -> triggers alert & email once
    up = client.post(
        f"/api/admin/products/{p['id']}/offers",
        json={"merchant_slug": "flipkart", "price": 2400, "delivery_charge": 0, "availability": "In stock"},
        headers=auth_headers,
    )
    assert up.status_code == 200
    assert up.get_json()["alerts_triggered"] == 1
    assert sent_emails == ["alerts@example.com"]

    # Running snapshot check again must NOT send duplicate notification/email
    snap = client.post("/api/admin/price-snapshots/run", headers=auth_headers)
    assert snap.status_code == 200
    assert snap.get_json()["alerts_triggered"] == 0
    assert len(sent_emails) == 1

    # User sees triggered alert and notification in Notification Centre
    user_alerts = client.get("/api/alerts", headers=user_headers).get_json()["alerts"]
    assert user_alerts[0]["status"] == "triggered"
    user_notifs = client.get("/api/customer/notifications", headers=user_headers).get_json()["notifications"]
    assert any(n["notification_type"] == "target_price_reached" for n in user_notifs)


def test_ai_modules_and_endpoints(client, auth_headers):
    p1 = _create_product(client, auth_headers, name="Budget Buds", brand="boAt", price="1299")
    p2 = _create_product(client, auth_headers, name="Flagship Cans", brand="Sony", price="19999")

    # Unit tests for modular AI helpers
    recs = recommend_products(
        [
            {"id": p1["id"], "name": "Budget Buds", "category": "Electronics", "price": 1299, "stock": 5, "rating": 4.5},
            {"id": p2["id"], "name": "Flagship Cans", "category": "Electronics", "price": 19999, "stock": 5, "rating": 4.9},
        ],
        query="Best headphones under 2000",
    )
    assert [r["id"] for r in recs] == [p1["id"]]

    m = match_score(
        {"name": "Phone X", "brand": "A", "model_number": "PX1", "category": "Electronics", "variants": ["128GB"]},
        {"name": "Phone X", "brand": "A", "model_number": "PX1", "category": "Electronics", "variants": ["256GB"]},
    )
    assert m["same_model"] is True
    assert m["variant_conflict"] is True

    sent = analyze_product_sentiment({"name": "Budget Buds", "description": "Ergonomic wireless design", "rating": 4.4, "review_count": 20})
    assert sent["sentiment"] == "Positive"

    trend = analyze_price_trend({
        "current_price": 1199,
        "previous_price": 1499,
        "min_recorded_price": 1199,
        "max_recorded_price": 1499,
        "records": [{"price": 1499}, {"price": 1199}],
    })
    assert trend["trend"] == "falling"
    assert trend["is_at_lowest"] is True

    # Endpoint checks
    assert client.get("/api/ai/recommendations?max_price=2000").status_code == 200
    assert client.post("/api/ai/sentiment", json={"product_id": p1["id"]}).status_code == 200
    assert client.get(f"/api/ai/trends/{p1['id']}").status_code == 200
    cmp_ai = client.post("/api/ai/compare", json={"product_ids": [p1["id"], p2["id"]]})
    assert cmp_ai.status_code == 200
    assert cmp_ai.get_json()["cheapest_product_id"] == p1["id"]


def test_platform_adapters_and_admin_extra_endpoints(app, client, auth_headers, monkeypatch):
    _create_product(client, auth_headers)
    _register_user(client, monkeypatch, email="u1@example.com")

    with app.app_context():
        from app.db import get_db
        statuses = get_platform_statuses(get_db(), app.config)
        assert {s["slug"] for s in statuses} == {"amazon", "flipkart", "meesho", "myntra"}
        assert all(s["mode"] == "demo_adapter" for s in statuses)

    analytics = client.get("/api/admin/analytics", headers=auth_headers)
    assert analytics.status_code == 200
    assert analytics.get_json()["overview"]["total_users"] == 1
    assert analytics.get_json()["overview"]["total_products"] == 1

    users = client.get("/api/admin/users", headers=auth_headers).get_json()["users"]
    assert len(users) == 1
    assert client.patch(
        f"/api/admin/users/{users[0]['user_id']}",
        json={"status": "suspended"},
        headers=auth_headers,
    ).status_code == 200

    assert client.patch("/api/admin/platforms/meesho", json={"is_enabled": False}, headers=auth_headers).status_code == 200
    assert client.post("/api/admin/platforms/amazon/sync", headers=auth_headers).status_code == 200
    assert client.get("/api/admin/integrations", headers=auth_headers).status_code == 200
    assert client.put("/api/admin/settings", json={"site_name": "PricePilot AI"}, headers=auth_headers).status_code == 200
    assert client.get("/api/admin/activity-logs", headers=auth_headers).status_code == 200


def test_rate_limiter_blocks_burst_when_enabled(app, client):
    reset_rate_limits()
    app.config["ENFORCE_RATE_LIMIT_IN_TESTS"] = True
    try:
        for _ in range(15):
            client.post("/api/auth/register", json={})
        blocked = client.post("/api/auth/register", json={})
        assert blocked.status_code == 429
    finally:
        app.config["ENFORCE_RATE_LIMIT_IN_TESTS"] = False
        reset_rate_limits()


def test_strict_platform_filtering_and_dynamic_platform_categories(app, client, auth_headers):
    elec = _create_product(client, auth_headers, name="Sony WH Headphones", category="Electronics", price="2499")
    fash = _create_product(client, auth_headers, name="Classic Denim Jacket", category="Fashion", price="1999")
    amzn_only = _create_product(client, auth_headers, name="Kindle Paperwhite", category="Books", price="13999")

    # Restrict Kindle strictly to Amazon in product_offers (simulate single-platform listing)
    with app.app_context():
        from app.db import get_db
        get_db().product_offers.delete_many({
            "product_id": amzn_only["id"],
            "merchant_slug": {"$ne": "amazon"},
        })

    # Amazon sees all 3 including Amazon-exclusive item, with Amazon offer attached
    amz = client.get("/api/products?platform=amazon").get_json()
    assert amz["total"] == 3
    amz_kindle = next(p for p in amz["products"] if p["id"] == amzn_only["id"])
    assert amz_kindle["platform_offer"]["merchant_slug"] == "amazon"
    assert "amazon.in" in amz_kindle["platform_offer"]["product_url"]

    # Flipkart NEVER shows Amazon-exclusive Kindle
    flp = client.get("/api/products?platform=flipkart").get_json()
    assert {p["id"] for p in flp["products"]} == {elec["id"], fash["id"]}
    assert all(p["platform_offer"]["merchant_slug"] == "flipkart" for p in flp["products"])

    # Myntra only shows Fashion product & dynamic categories reflect only Fashion
    myn = client.get("/api/products?platform=myntra").get_json()
    assert [p["id"] for p in myn["products"]] == [fash["id"]]
    assert myn["facets"]["categories"] == ["Fashion"]
    myn_cats = client.get("/api/categories?platform=myntra").get_json()["categories"]
    assert myn_cats == [{"name": "Fashion", "slug": "fashion", "product_count": 1}]

    # Requesting a non-matching category on Meesho returns strictly 0 items (never leaks other products)
    meesho_elec = client.get("/api/products?platform=meesho&category=Electronics").get_json()
    assert meesho_elec["total"] == 0
    assert meesho_elec["products"] == []

