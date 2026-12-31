import io
import pytest

from app.config import DEV_SECRET_PLACEHOLDER, validate_config
from app.platforms.amazon import AmazonAdapter

from .conftest import PNG_BYTES


def _create_product(client, headers, name="QA Product"):
    res = client.post(
        "/api/admin/products",
        data={
            "name": name,
            "category": "Electronics",
            "price": "1999",
            "stock": "10",
            "image": (io.BytesIO(PNG_BYTES), "qa.png"),
        },
        headers=headers,
        content_type="multipart/form-data",
    )
    assert res.status_code == 201
    return res.get_json()["product"]


def _register_user(client, monkeypatch, email):
    monkeypatch.setattr("app.users.send_welcome_email", lambda u: True)
    res = client.post(
        "/api/auth/register",
        json={"name": "QA User", "email": email, "password": "password123"},
    )
    assert res.status_code == 201
    return res.get_json()


def test_security_headers_are_set_on_responses(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in (res.headers.get("Permissions-Policy") or "")


def test_cors_allows_configured_origin_and_blocks_unknown(app, client):
    allowed_origin = app.config["CORS_ORIGINS"][0]
    ok = client.get("/api/health", headers={"Origin": allowed_origin})
    assert ok.headers.get("Access-Control-Allow-Origin") == allowed_origin

    blocked = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert blocked.headers.get("Access-Control-Allow-Origin") is None


def test_offer_url_validation_rejects_unsafe_schemes(client, auth_headers):
    prod = _create_product(client, auth_headers)

    for bad_url in ["javascript:alert(1)", "data:text/html,<h1>x</h1>", "ftp://example.com/item"]:
        res = client.post(
            f"/api/admin/products/{prod['id']}/offers",
            json={
                "merchant_slug": "amazon",
                "price": 1800,
                "delivery_charge": 0,
                "availability": "In stock",
                "product_url": bad_url,
            },
            headers=auth_headers,
        )
        assert res.status_code == 400
        assert "http://" in res.get_json()["error"]

    adapter = AmazonAdapter()
    normalized = adapter._normalize_offer(
        {"price": 999, "delivery_charge": 0, "product_url": "javascript:alert(1)"},
        {"_id": "p-qa", "name": "Test Item"},
        is_demo=False,
        source="amazon_paapi",
    )
    assert normalized["product_url"].startswith("https://www.amazon.in/s?k=")


def test_sensitive_fields_never_leaked_and_route_protection_enforced(client, auth_headers, monkeypatch):
    u1 = _register_user(client, monkeypatch, "qa1@example.com")
    u2 = _register_user(client, monkeypatch, "qa2@example.com")
    u1_headers = {"Authorization": f"Bearer {u1['access_token']}"}
    u2_headers = {"Authorization": f"Bearer {u2['access_token']}"}

    # Shopper token cannot access admin endpoints
    for path in [
        "/api/admin/analytics",
        "/api/admin/users",
        "/api/admin/platforms",
        "/api/admin/categories",
        "/api/admin/integrations",
        "/api/admin/settings",
        "/api/admin/enquiries",
    ]:
        assert client.get(path).status_code == 401
        assert client.get(path, headers=u1_headers).status_code == 403

    # Password hashes and reset timestamps never leak
    me_body = client.get("/api/auth/me", headers=u1_headers).get_data(as_text=True)
    users_body = client.get("/api/admin/users", headers=auth_headers).get_data(as_text=True)
    assert "password_hash" not in me_body
    assert "password_reset_at_ts" not in me_body
    assert "password_hash" not in users_body
    assert "password_reset_at_ts" not in users_body

    # Cross-user alert isolation
    prod = _create_product(client, auth_headers, name="Isolated Item")
    created = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "target_price": 1000},
        headers=u1_headers,
    )
    assert created.status_code == 201
    alert_id = created.get_json()["alert"]["alert_id"]

    assert client.patch(
        f"/api/alerts/{alert_id}",
        json={"target_price": 1200},
        headers=u2_headers,
    ).status_code == 404
    assert client.delete(f"/api/alerts/{alert_id}", headers=u2_headers).status_code == 404


def test_validate_config_rejects_placeholders_in_production():
    with pytest.raises(RuntimeError, match="Unsafe configuration"):
        validate_config({
            "APP_ENV": "production",
            "TESTING": False,
            "SECRET_KEY": DEV_SECRET_PLACEHOLDER,
            "JWT_SECRET_KEY": DEV_SECRET_PLACEHOLDER,
            "ADMIN_USERNAME": "",
            "ADMIN_PASSWORD_HASH": "",
        })
