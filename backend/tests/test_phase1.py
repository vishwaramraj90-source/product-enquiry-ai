import hashlib
import importlib
import io
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import app.config as config_mod
from app.db import get_db
from app.email_service import send_password_reset_email
from app.platforms import get_platform_statuses
from app.security import reset_rate_limits
from app.wishlist_alerts import check_price_alerts

from .conftest import PNG_BYTES


def _create_product(client, headers, **overrides):
    data = {
        "name": "Phase 1 Test Product",
        "brand": "TestBrand",
        "description": "Quality wireless audio gadget",
        "category": "Electronics",
        "price": "1999",
        "mrp": "2999",
        "rating": "4.5",
        "stock": "10",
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


def _register_user(client, monkeypatch, email="resetuser@example.com", name="Reset User"):
    monkeypatch.setattr("app.users.send_welcome_email", lambda u: True)
    res = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "phone": "9876543210", "password": "oldpassword123"},
    )
    assert res.status_code == 201, res.get_json()
    return res.get_json()


def _extract_token_from_url(url):
    parsed = urlparse(url)
    return parse_qs(parsed.query)["token"][0]


# ---------- 1. Gemini default model config & fallback handling ----------


def test_gemini_config_empty_env_uses_default_model(monkeypatch):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setenv("GEMINI_MODEL", "   ")
    monkeypatch.setenv("GEMINI_API_KEY", "  test-key  ")
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "gemini-flash-latest, gemini-3.5-flash-lite")

    reloaded = importlib.reload(config_mod)
    try:
        assert reloaded.Config.GEMINI_MODEL == reloaded.DEFAULT_GEMINI_MODEL
        assert reloaded.Config.GEMINI_API_KEY == "test-key"
        assert reloaded.Config.GEMINI_FALLBACK_MODELS == [
            "gemini-flash-latest",
            "gemini-3.5-flash-lite",
        ]
    finally:
        importlib.reload(config_mod)


def test_ai_assistant_falls_back_to_backup_model_on_primary_failure(app, client, auth_headers, monkeypatch):
    _create_product(client, auth_headers, name="Echo Buds Pro", price="3499")
    tried_models = []

    class FakeModels:
        def generate_content(self, model, contents):
            tried_models.append(model)
            if model == "bad-primary-model":
                raise RuntimeError("404 model not found")
            return SimpleNamespace(text="Try Echo Buds Pro at ₹3,499.")

    class FakeGenAIClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr("app.ai_assistant.genai.Client", FakeGenAIClient)
    app.config["GEMINI_API_KEY"] = "fake-key"
    app.config["GEMINI_MODEL"] = "bad-primary-model"
    app.config["GEMINI_FALLBACK_MODELS"] = ["gemini-flash-latest"]

    res = client.post("/api/assistant/chat", json={"message": "Suggest earbuds"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["mode"] == "gemini"
    assert body["model"] == "gemini-flash-latest"
    assert tried_models == ["bad-primary-model", "gemini-flash-latest"]
    assert body["products"][0]["name"] == "Echo Buds Pro"


def test_ai_assistant_empty_response_falls_back_gracefully(app, client, auth_headers, monkeypatch):
    _create_product(client, auth_headers, name="Smart Lamp", price="1299", category="Home & Kitchen")

    class FakeModels:
        def generate_content(self, model, contents):
            return SimpleNamespace(text="   ")

    class FakeGenAIClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr("app.ai_assistant.genai.Client", FakeGenAIClient)
    app.config["GEMINI_API_KEY"] = "fake-key"
    app.config["GEMINI_MODEL"] = "empty-model"
    app.config["GEMINI_FALLBACK_MODELS"] = []

    res = client.post("/api/assistant/chat", json={"message": "lamp"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["mode"] == "fallback"
    assert "offline AI summary" in body["reply"]
    assert any(p["name"] == "Smart Lamp" for p in body["products"])


def test_ai_assistant_missing_key_uses_deterministic_fallback_when_enabled(app, client, auth_headers):
    _create_product(client, auth_headers, name="Wireless Keyboard", price="1599")
    app.config["GEMINI_API_KEY"] = ""
    app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = True
    try:
        res = client.post("/api/assistant/chat", json={"message": "keyboard"})
        assert res.status_code == 200
        body = res.get_json()
        assert body["mode"] == "fallback"
        assert any(p["name"] == "Wireless Keyboard" for p in body["products"])
    finally:
        app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = False


def test_admin_integrations_displays_default_model_when_blank(app, client, auth_headers):
    app.config["GEMINI_API_KEY"] = "fake-key"
    app.config["GEMINI_MODEL"] = "   "
    res = client.get("/api/admin/integrations", headers=auth_headers)
    assert res.status_code == 200
    services = res.get_json()["services"]
    gemini = next(s for s in services if "Gemini" in s["name"])
    assert config_mod.DEFAULT_GEMINI_MODEL in gemini["details"]


# ---------- 2. Batched MongoDB queries (no N+1) ----------


def test_catalog_and_user_endpoints_batch_mongodb_queries(app, client, auth_headers, monkeypatch):
    reg = _register_user(client, monkeypatch, email="batch@example.com")
    user_headers = {"Authorization": f"Bearer {reg['access_token']}"}

    products = [
        _create_product(client, auth_headers, name=f"Gadget {i}", price=str(1000 + i * 100))
        for i in range(6)
    ]
    for p in products:
        assert client.post("/api/wishlist", json={"product_id": p["id"]}, headers=user_headers).status_code == 201
        assert client.post(
            "/api/alerts",
            json={"product_id": p["id"], "target_price": 500},
            headers=user_headers,
        ).status_code == 201
        assert client.post(f"/api/user/recently-viewed/{p['id']}", headers=user_headers).status_code == 200

    with app.app_context():
        db = get_db()
        counts = {"offers_find": 0, "products_find": 0, "products_find_one": 0, "count_docs": 0}

        orig_offers_find = db.product_offers.find
        orig_offers_distinct = db.product_offers.distinct
        orig_products_find = db.products.find
        orig_products_find_one = db.products.find_one
        orig_products_count = db.products.count_documents
        orig_offers_count = db.product_offers.count_documents
        in_distinct = {"active": False}

        def spy_offers_distinct(*args, **kwargs):
            in_distinct["active"] = True
            try:
                return orig_offers_distinct(*args, **kwargs)
            finally:
                in_distinct["active"] = False

        def spy_offers_find(*args, **kwargs):
            if not in_distinct["active"]:
                counts["offers_find"] += 1
            return orig_offers_find(*args, **kwargs)

        def spy_products_find(*args, **kwargs):
            counts["products_find"] += 1
            return orig_products_find(*args, **kwargs)

        def spy_products_find_one(*args, **kwargs):
            counts["products_find_one"] += 1
            return orig_products_find_one(*args, **kwargs)

        def spy_products_count(*args, **kwargs):
            counts["count_docs"] += 1
            return orig_products_count(*args, **kwargs)

        def spy_offers_count(*args, **kwargs):
            counts["count_docs"] += 1
            return orig_offers_count(*args, **kwargs)

        monkeypatch.setattr(db.product_offers, "find", spy_offers_find)
        monkeypatch.setattr(db.product_offers, "distinct", spy_offers_distinct)
        monkeypatch.setattr(db.products, "find", spy_products_find)
        monkeypatch.setattr(db.products, "find_one", spy_products_find_one)
        monkeypatch.setattr(db.products, "count_documents", spy_products_count)
        monkeypatch.setattr(db.product_offers, "count_documents", spy_offers_count)

        def reset():
            for k in counts:
                counts[k] = 0

        # GET /api/products: 1 batched product_offers.find, NOT 6
        reset()
        assert client.get("/api/products").status_code == 200
        assert counts["offers_find"] == 1

        # GET /api/deals: 1 batched product_offers.find
        reset()
        assert client.get("/api/deals").status_code == 200
        assert counts["offers_find"] == 1

        # GET /api/compare: 1 products.find + 1 product_offers.find (no find_one loop)
        reset()
        ids = ",".join(p["id"] for p in products[:4])
        assert client.get(f"/api/compare?ids={ids}").status_code == 200
        assert counts["products_find_one"] == 0
        assert counts["products_find"] == 1
        assert counts["offers_find"] == 1

        # GET /api/ai/recommendations: 1 batched product_offers.find
        reset()
        assert client.get("/api/ai/recommendations").status_code == 200
        assert counts["offers_find"] == 1

        # POST /api/ai/compare: batched products + offers
        reset()
        assert client.post("/api/ai/compare", json={"product_ids": [p["id"] for p in products[:4]]}).status_code == 200
        assert counts["products_find_one"] == 0
        assert counts["offers_find"] == 1

        # POST /api/assistant/chat (fallback): 1 batched product_offers.find
        reset()
        app.config["GEMINI_API_KEY"] = ""
        app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = True
        try:
            assert client.post("/api/assistant/chat", json={"message": "gadget"}).status_code == 200
            assert counts["offers_find"] == 1
        finally:
            app.config["ALLOW_AI_FALLBACK_IN_TESTS"] = False

        # GET /api/wishlist: 1 products.find + 1 offers.find (no per-item find_one)
        reset()
        wl = client.get("/api/wishlist", headers=user_headers)
        assert wl.status_code == 200
        assert len(wl.get_json()["items"]) == 6
        assert counts["products_find_one"] == 0
        assert counts["products_find"] == 1
        assert counts["offers_find"] == 1

        # GET /api/alerts: 1 products.find + 1 offers.find
        reset()
        al = client.get("/api/alerts", headers=user_headers)
        assert al.status_code == 200
        assert len(al.get_json()["alerts"]) == 6
        assert counts["products_find_one"] == 0
        assert counts["products_find"] == 1
        assert counts["offers_find"] == 1

        # GET /api/user/dashboard & recently-viewed: batched products.find
        reset()
        dash = client.get("/api/user/dashboard", headers=user_headers)
        assert dash.status_code == 200
        assert len(dash.get_json()["recently_viewed"]) == 6
        assert counts["products_find_one"] == 0
        assert counts["products_find"] == 1

        reset()
        rv = client.get("/api/user/recently-viewed", headers=user_headers)
        assert rv.status_code == 200
        assert len(rv.get_json()["items"]) == 6
        assert counts["products_find_one"] == 0
        assert counts["products_find"] == 1

        # GET /api/admin/categories: uses aggregation, zero per-category count_documents
        reset()
        cats = client.get("/api/admin/categories", headers=auth_headers)
        assert cats.status_code == 200
        assert counts["count_docs"] == 0

        # get_platform_statuses: uses aggregation, zero per-merchant count_documents
        reset()
        statuses = get_platform_statuses(db, app.config)
        assert len(statuses) == 4
        assert counts["count_docs"] == 0

        # POST /api/admin/price-snapshots/run: 1 batched offers.find + batched alert check
        reset()
        snap = client.post("/api/admin/price-snapshots/run", headers=auth_headers)
        assert snap.status_code == 200
        assert snap.get_json()["snapshots_created"] == 6
        assert counts["products_find_one"] == 0
        assert counts["offers_find"] == 2  # 1 for snapshots + 1 for check_price_alerts

        # check_price_alerts directly: 0 find_one, 1 products.find, 1 offers.find
        reset()
        assert check_price_alerts(db) == 0
        assert counts["products_find_one"] == 0
        assert counts["products_find"] == 1
        assert counts["offers_find"] == 1


# ---------- 3. Custom admin category validation ----------


def test_custom_admin_category_validation_and_product_creation(client, auth_headers):
    # Symbol-only category rejected
    assert client.post("/api/admin/categories", json={"name": "---"}, headers=auth_headers).status_code == 400
    assert client.post("/api/admin/categories", json={"name": "!@#"}, headers=auth_headers).status_code == 400

    # Case-insensitive duplicate against default category rejected
    assert client.post("/api/admin/categories", json={"name": "electronics"}, headers=auth_headers).status_code == 409

    # Create valid custom category
    add = client.post("/api/admin/categories", json={"name": "Gaming   Gear"}, headers=auth_headers)
    assert add.status_code == 201
    assert add.get_json()["category"]["name"] == "Gaming Gear"

    # Case-insensitive duplicate against custom category rejected
    assert client.post("/api/admin/categories", json={"name": "gaming gear"}, headers=auth_headers).status_code == 409

    # Product creation accepts custom category (including case-insensitive canonical match)
    prod = _create_product(client, auth_headers, name="Mechanical Keyboard", category="gaming gear")
    assert prod["category"] == "Gaming Gear"

    # Product update accepts custom category
    upd = client.put(
        f"/api/admin/products/{prod['id']}",
        data={"category": "Gaming Gear", "price": "4999"},
        headers=auth_headers,
        content_type="multipart/form-data",
    )
    assert upd.status_code == 200
    assert upd.get_json()["product"]["category"] == "Gaming Gear"

    # Invalid unknown category is still rejected
    bad = client.post(
        "/api/admin/products",
        data={
            "name": "Bad Cat Item",
            "category": "Cars",
            "price": "500",
            "stock": "2",
            "image": (io.BytesIO(PNG_BYTES), "x.png"),
        },
        headers=auth_headers,
        content_type="multipart/form-data",
    )
    assert bad.status_code == 400
    assert "category" in bad.get_json()["errors"]


# ---------- 4. Rate limiting on admin login and customer enquiry endpoints ----------


def test_rate_limiting_on_admin_login_and_enquiries(app, client, auth_headers, monkeypatch):
    prod = _create_product(client, auth_headers)
    monkeypatch.setattr("app.enquiries.send_new_enquiry_notification", lambda doc: True)
    monkeypatch.setattr("app.enquiries.send_customer_enquiry_confirmation", lambda doc: True)
    monkeypatch.setattr("app.enquiries.send_customer_message_notification_to_admin", lambda doc, msg: True)

    reset_rate_limits()
    app.config["ENFORCE_RATE_LIMIT_IN_TESTS"] = True
    try:
        # Admin login: limit=10 / 60s
        for _ in range(10):
            r = client.post("/api/admin/login", json={"username": "admin", "password": "wrong"})
            assert r.status_code == 401
        blocked_login = client.post("/api/admin/login", json={"username": "admin", "password": "wrong"})
        assert blocked_login.status_code == 429
        assert "Retry-After" in blocked_login.headers

        # Customer enquiry creation: limit=10 / 60s
        customer_token = None
        enquiry_id = None
        for i in range(10):
            r = client.post(
                "/api/enquiries",
                json={
                    "product_id": prod["id"],
                    "customer_name": "Rate Test",
                    "email": "ratetest@example.com",
                    "phone": "9876543210",
                    "message": f"Enquiry message number {i}",
                },
            )
            assert r.status_code == 201
            if i == 0:
                customer_token = r.get_json()["customer_token"]
                enquiry_id = r.get_json()["enquiry"]["id"]
        blocked_enq = client.post(
            "/api/enquiries",
            json={
                "product_id": prod["id"],
                "customer_name": "Rate Test",
                "email": "ratetest@example.com",
                "phone": "9876543210",
                "message": "One too many",
            },
        )
        assert blocked_enq.status_code == 429
        assert "Retry-After" in blocked_enq.headers

        # Customer follow-up message: limit=20 / 60s
        cust_headers = {"Authorization": f"Bearer {customer_token}"}
        for i in range(20):
            r = client.post(
                f"/api/customer/enquiries/{enquiry_id}/messages",
                json={"message": f"Follow up {i}"},
                headers=cust_headers,
            )
            assert r.status_code == 201
        blocked_msg = client.post(
            f"/api/customer/enquiries/{enquiry_id}/messages",
            json={"message": "Follow up overflow"},
            headers=cust_headers,
        )
        assert blocked_msg.status_code == 429
        assert "Retry-After" in blocked_msg.headers
    finally:
        app.config["ENFORCE_RATE_LIMIT_IN_TESTS"] = False
        reset_rate_limits()


# ---------- 5. Secure forgot-password & reset-password ----------


def test_forgot_and_reset_password_full_secure_flow(app, client, monkeypatch):
    reg = _register_user(client, monkeypatch, email="secure@example.com")
    old_token = reg["access_token"]
    old_headers = {"Authorization": f"Bearer {old_token}"}
    user_id = reg["user"]["user_id"]

    sent = []

    def fake_send_reset(user, reset_url, expires_minutes=30):
        sent.append({"email": user["email"], "url": reset_url, "expires": expires_minutes})
        return True

    monkeypatch.setattr("app.users.send_password_reset_email", fake_send_reset)

    # Invalid email format rejected
    assert client.post("/api/auth/forgot-password", json={"email": "not-an-email"}).status_code == 400

    # Non-existent email returns identical generic 200 and sends NO email
    unknown_res = client.post("/api/auth/forgot-password", json={"email": "ghost@example.com"})
    assert unknown_res.status_code == 200
    assert sent == []

    # Valid email returns identical message and never exposes token/url in body
    forgot_res = client.post("/api/auth/forgot-password", json={"email": "SECURE@example.com"})
    assert forgot_res.status_code == 200
    assert forgot_res.get_json() == unknown_res.get_json()
    assert len(sent) == 1
    raw_token_1 = _extract_token_from_url(sent[0]["url"])
    assert raw_token_1 not in forgot_res.get_data(as_text=True)

    # Only SHA-256 hash stored in DB (never raw token)
    with app.app_context():
        db = get_db()
        stored = db.password_resets.find_one({"user_id": user_id, "used": False})
        assert stored is not None
        assert stored["token_hash"] == hashlib.sha256(raw_token_1.encode("utf-8")).hexdigest()
        assert stored["token_hash"] != raw_token_1

    # Requesting a second reset invalidates the first token
    forgot_res_2 = client.post("/api/auth/forgot-password", json={"email": "secure@example.com"})
    assert forgot_res_2.status_code == 200
    assert len(sent) == 2
    raw_token_2 = _extract_token_from_url(sent[1]["url"])

    reuse_first = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token_1, "new_password": "brandnewpassword123"},
    )
    assert reuse_first.status_code == 400

    # Weak password rejected WITHOUT consuming valid token
    weak = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token_2, "new_password": "short"},
    )
    assert weak.status_code == 400

    # Valid reset succeeds
    ok = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token_2, "new_password": "brandnewpassword123"},
    )
    assert ok.status_code == 200

    # Same token cannot be replayed
    replay = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token_2, "new_password": "anotherpassword123"},
    )
    assert replay.status_code == 400

    # Old JWT issued BEFORE password reset is rejected
    with app.app_context():
        # Force timestamp clearly before reset if test executes inside the same second
        get_db().users.update_one(
            {"user_id": user_id},
            {"$set": {"password_reset_at_ts": int(datetime.now(timezone.utc).timestamp()) + 10}},
        )
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401

    # Normalize timestamp back so new login works immediately
    with app.app_context():
        get_db().users.update_one(
            {"user_id": user_id},
            {"$set": {"password_reset_at_ts": int(datetime.now(timezone.utc).timestamp()) - 1}},
        )

    # Old password fails, new password works
    assert client.post(
        "/api/auth/login",
        json={"email": "secure@example.com", "password": "oldpassword123"},
    ).status_code == 401
    new_login = client.post(
        "/api/auth/login",
        json={"email": "secure@example.com", "password": "brandnewpassword123"},
    )
    assert new_login.status_code == 200
    new_headers = {"Authorization": f"Bearer {new_login.get_json()['access_token']}"}
    assert client.get("/api/auth/me", headers=new_headers).status_code == 200


def test_reset_password_rejects_expired_token_and_suspended_user(app, client, auth_headers, monkeypatch):
    reg = _register_user(client, monkeypatch, email="expire@example.com")
    user_id = reg["user"]["user_id"]
    sent = []
    monkeypatch.setattr(
        "app.users.send_password_reset_email",
        lambda u, url, expires_minutes=30: sent.append(url) or True,
    )

    client.post("/api/auth/forgot-password", json={"email": "expire@example.com"})
    token = _extract_token_from_url(sent[0])

    # Expire token directly in MongoDB
    with app.app_context():
        get_db().password_resets.update_one(
            {"user_id": user_id},
            {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(minutes=1)}},
        )
    exp_res = client.post(
        "/api/auth/reset-password",
        json={"token": token, "new_password": "newvalidpassword123"},
    )
    assert exp_res.status_code == 400

    # Suspended user gets generic 200 and sends NO email
    client.patch(f"/api/admin/users/{user_id}", json={"status": "suspended"}, headers=auth_headers)
    susp_res = client.post("/api/auth/forgot-password", json={"email": "expire@example.com"})
    assert susp_res.status_code == 200
    assert len(sent) == 1


def test_password_reset_rate_limits_and_email_template(app, client, monkeypatch):
    reset_rate_limits()
    app.config["ENFORCE_RATE_LIMIT_IN_TESTS"] = True
    try:
        for _ in range(5):
            r = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
            assert r.status_code == 200
        assert client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"}).status_code == 429

        for _ in range(10):
            r = client.post(
                "/api/auth/reset-password",
                json={"token": "x" * 32, "new_password": "validpassword123"},
            )
            assert r.status_code == 400
        assert client.post(
            "/api/auth/reset-password",
            json={"token": "x" * 32, "new_password": "validpassword123"},
        ).status_code == 429
    finally:
        app.config["ENFORCE_RATE_LIMIT_IN_TESTS"] = False
        reset_rate_limits()

    # Verify email helper formats HTML safely & sends via Resend
    captured = {}

    class FakeResp:
        ok = True
        status_code = 200

        def json(self):
            return {"id": "reset_1"}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["json"] = json
        return FakeResp()

    monkeypatch.setattr("app.email_service.requests.post", fake_post)
    with app.app_context():
        app.config["EMAIL_PROVIDER"] = "resend"
        app.config["RESEND_API_KEY"] = "re_test_key"
        app.config["ADMIN_EMAIL"] = "admin@example.com"
        ok = send_password_reset_email(
            {"name": "<script>Arun</script>", "email": "arun@example.com"},
            "https://example.com/reset-password?token=abc&x=1",
            expires_minutes=30,
        )
        assert ok is True
        assert "&lt;script&gt;Arun&lt;/script&gt;" in captured["json"]["html"]
        assert "30 minutes" in captured["json"]["text"]
        assert "token=abc" in captured["json"]["text"]
        assert re.search(r"reset-password\?token=abc&amp;x=1", captured["json"]["html"])
