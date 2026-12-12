import jwt


def test_login_with_valid_credentials_returns_token(client):
    res = client.post("/api/admin/login", json={"username": "admin", "password": "correct-horse-battery"})
    assert res.status_code == 200
    assert res.get_json()["access_token"]


def test_login_with_wrong_password_is_rejected(client):
    res = client.post("/api/admin/login", json={"username": "admin", "password": "wrong"})
    assert res.status_code == 401
    assert res.get_json()["error"] == "Invalid username or password."


def test_login_with_wrong_username_is_rejected(client):
    res = client.post("/api/admin/login", json={"username": "someone", "password": "correct-horse-battery"})
    assert res.status_code == 401


def test_login_with_missing_fields_is_rejected(client):
    assert client.post("/api/admin/login", json={}).status_code == 401


def test_admin_api_without_token_is_rejected(client):
    assert client.get("/api/admin/stats").status_code == 401
    assert client.get("/api/admin/products").status_code == 401


def test_admin_api_with_garbage_token_is_rejected(client):
    res = client.get("/api/admin/stats", headers={"Authorization": "Bearer not-a-real-token"})
    assert res.status_code == 401


def test_admin_api_with_wrong_signature_is_rejected(client, app):
    forged = jwt.encode({"sub": "admin", "role": "admin", "jti": "x", "exp": 9999999999}, "wrong-key", algorithm="HS256")
    res = client.get("/api/admin/stats", headers={"Authorization": f"Bearer {forged}"})
    assert res.status_code == 401


def test_customer_style_token_without_admin_role_is_rejected(client, app):
    token = jwt.encode({"sub": "customer", "role": "customer", "jti": "y", "exp": 9999999999},
                       app.config["JWT_SECRET_KEY"], algorithm="HS256")
    res = client.get("/api/admin/stats", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403


def test_valid_token_accesses_admin_api(client, auth_headers):
    res = client.get("/api/admin/me", headers=auth_headers)
    assert res.status_code == 200
    assert res.get_json()["role"] == "admin"


def test_logout_revokes_token(client, auth_headers):
    assert client.post("/api/admin/logout", headers=auth_headers).status_code == 200
    assert client.get("/api/admin/me", headers=auth_headers).status_code == 401


def test_public_products_endpoint_needs_no_login(client):
    assert client.get("/api/products").status_code == 200
