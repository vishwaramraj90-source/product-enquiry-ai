import io
from datetime import datetime, timezone

from app.db import get_db
from app.wishlist_alerts import DUPLICATE_ALERT_MESSAGE

from .conftest import PNG_BYTES


def _create_product(client, headers, name="Wireless Mouse", price="899", variants='["Standard"]'):
    res = client.post(
        "/api/admin/products",
        data={
            "name": name,
            "brand": "Logi",
            "category": "Electronics",
            "price": price,
            "stock": "10",
            "variants": variants,
            "image": (io.BytesIO(PNG_BYTES), "mouse.png"),
        },
        headers=headers,
        content_type="multipart/form-data",
    )
    assert res.status_code == 201, res.get_json()
    return res.get_json()["product"]


def _register_user(client, monkeypatch, email="alerts-dup@example.com"):
    monkeypatch.setattr("app.users.send_welcome_email", lambda u: True)
    res = client.post(
        "/api/auth/register",
        json={"name": "Alert Tester", "email": email, "password": "password123"},
    )
    assert res.status_code == 201, res.get_json()
    return res.get_json()


def test_duplicate_active_alert_prevented_across_case_and_standard_variant(app, client, auth_headers, monkeypatch):
    prod = _create_product(client, auth_headers, name="Wireless Mouse", price="899", variants='["Standard"]')
    # Ensure offer is above ₹800 target so alert stays active
    client.post(
        f"/api/admin/products/{prod['id']}/offers",
        json={"merchant_slug": "amazon", "price": 872.03, "delivery_charge": 0, "availability": "In stock", "variant_key": "Standard"},
        headers=auth_headers,
    )

    u1 = _register_user(client, monkeypatch, email="u1-dup@example.com")
    u2 = _register_user(client, monkeypatch, email="u2-dup@example.com")
    u1_headers = {"Authorization": f"Bearer {u1['access_token']}"}
    u2_headers = {"Authorization": f"Bearer {u2['access_token']}"}

    # First active alert succeeds
    first = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "variant_key": "Standard", "target_price": 800},
        headers=u1_headers,
    )
    assert first.status_code == 201
    first_alert = first.get_json()["alert"]
    assert first_alert["status"] == "active"

    # Exact duplicate rejected with 409
    dup_exact = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "variant_key": "Standard", "target_price": 800},
        headers=u1_headers,
    )
    assert dup_exact.status_code == 409
    assert dup_exact.get_json()["duplicate"] is True
    assert dup_exact.get_json()["error"] == DUPLICATE_ALERT_MESSAGE
    assert dup_exact.get_json()["alert"]["alert_id"] == first_alert["alert_id"]

    # Case/whitespace variant duplicate rejected
    dup_case = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "variant_key": "  standard ", "target_price": 800.0},
        headers=u1_headers,
    )
    assert dup_case.status_code == 409

    # Omitted variant on single-Standard product matches "Standard" and is rejected
    dup_omitted = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "target_price": 800},
        headers=u1_headers,
    )
    assert dup_omitted.status_code == 409

    # Different target price for same user & product is ALLOWED
    diff_target = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "variant_key": "Standard", "target_price": 750},
        headers=u1_headers,
    )
    assert diff_target.status_code == 201

    # Same product, variant & target for a DIFFERENT user is ALLOWED
    other_user = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "variant_key": "Standard", "target_price": 800},
        headers=u2_headers,
    )
    assert other_user.status_code == 201

    # Only 2 alerts exist for u1 (800 and 750)
    listed = client.get("/api/alerts", headers=u1_headers).get_json()["alerts"]
    assert len(listed) == 2


def test_patch_prevents_updating_or_resuming_into_duplicate_active_alert(client, auth_headers, monkeypatch):
    prod = _create_product(client, auth_headers, name="Mechanical Keyboard", price="2500", variants='["Black", "White"]')
    u = _register_user(client, monkeypatch, email="patch-dup@example.com")
    headers = {"Authorization": f"Bearer {u['access_token']}"}

    a1 = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "variant_key": "Black", "target_price": 2000},
        headers=headers,
    ).get_json()["alert"]
    a2 = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "variant_key": "Black", "target_price": 1800},
        headers=headers,
    ).get_json()["alert"]

    # Updating a2's target_price to match active a1 must return 409
    conflict = client.patch(
        f"/api/alerts/{a2['alert_id']}",
        json={"target_price": 2000},
        headers=headers,
    )
    assert conflict.status_code == 409
    assert conflict.get_json()["duplicate"] is True

    # Pause a1 -> now creating a new active alert at 2000 is allowed
    paused = client.patch(f"/api/alerts/{a1['alert_id']}", json={"status": "paused"}, headers=headers)
    assert paused.status_code == 200
    a3 = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "variant_key": "Black", "target_price": 2000},
        headers=headers,
    )
    assert a3.status_code == 201

    # Trying to resume paused a1 while a3 is active must return 409
    resume_conflict = client.patch(f"/api/alerts/{a1['alert_id']}", json={"status": "active"}, headers=headers)
    assert resume_conflict.status_code == 409
    assert resume_conflict.get_json()["duplicate"] is True


def test_pre_existing_duplicate_alerts_in_mongodb_are_preserved_and_readable(app, client, auth_headers, monkeypatch):
    prod = _create_product(client, auth_headers, name="Legacy Mouse", price="899", variants='["Standard"]')
    u = _register_user(client, monkeypatch, email="legacy-dup@example.com")
    headers = {"Authorization": f"Bearer {u['access_token']}"}
    uid = u["user"]["user_id"]
    now = datetime.now(timezone.utc)

    # Simulate two pre-existing duplicate active alerts already stored in MongoDB Atlas
    with app.app_context():
        db = get_db()
        db.price_alerts.insert_many([
            {
                "alert_id": "legacy-alert-1",
                "user_id": uid,
                "user_email": "legacy-dup@example.com",
                "user_name": "Alert Tester",
                "product_id": prod["id"],
                "product_name": prod["name"],
                "variant_key": "Standard",
                "target_price": 800.0,
                "status": "active",
                "created_at": now,
                "updated_at": now,
            },
            {
                "alert_id": "legacy-alert-2",
                "user_id": uid,
                "user_email": "legacy-dup@example.com",
                "user_name": "Alert Tester",
                "product_id": prod["id"],
                "product_name": prod["name"],
                "variant_key": "Standard",
                "target_price": 800.0,
                "status": "active",
                "created_at": now,
                "updated_at": now,
            },
        ])

    # GET /api/alerts must preserve and return both existing alerts without deleting anything
    listed = client.get("/api/alerts", headers=headers)
    assert listed.status_code == 200
    ids = {a["alert_id"] for a in listed.get_json()["alerts"]}
    assert ids == {"legacy-alert-1", "legacy-alert-2"}

    # Creating a third duplicate is blocked with 409
    blocked = client.post(
        "/api/alerts",
        json={"product_id": prod["id"], "variant_key": "Standard", "target_price": 800},
        headers=headers,
    )
    assert blocked.status_code == 409

    # Still exactly 2 records in DB (none auto-deleted)
    with app.app_context():
        assert get_db().price_alerts.count_documents({"user_id": uid}) == 2
