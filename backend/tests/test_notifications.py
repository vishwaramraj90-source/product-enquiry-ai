import io

from app.db import get_db
from app.notifications import ADMIN_RECIPIENT, create_notification
from .conftest import PNG_BYTES


def _create_product(client, headers):
    res = client.post(
        "/api/admin/products",
        data={
            "name": "Wireless Mouse",
            "description": "Ergonomic wireless mouse",
            "category": "Electronics",
            "price": "899",
            "stock": "10",
            "image": (io.BytesIO(PNG_BYTES), "mouse.png"),
        },
        headers=headers,
        content_type="multipart/form-data",
    )
    assert res.status_code == 201
    return res.get_json()["product"]["id"]


def _silence_all_emails(monkeypatch, ok=True):
    for fn in (
        "app.enquiries.send_new_enquiry_notification",
        "app.enquiries.send_customer_enquiry_confirmation",
        "app.enquiries.send_admin_reply_email",
        "app.enquiries.send_customer_status_update_email",
        "app.enquiries.send_customer_message_notification_to_admin",
    ):
        monkeypatch.setattr(fn, lambda *args, **kwargs: ok)


def test_enquiry_creates_persistent_admin_and_customer_notifications(
    client, auth_headers, monkeypatch
):
    _silence_all_emails(monkeypatch, ok=True)
    pid = _create_product(client, auth_headers)

    res = client.post(
        "/api/enquiries",
        json={
            "product_id": pid,
            "customer_name": "Arun Kumar",
            "email": "arun@example.com",
            "phone": "9876543210",
            "message": "Does this mouse support Bluetooth?",
        },
    )
    assert res.status_code == 201
    body = res.get_json()
    customer_token = body["customer_token"]
    enquiry_id = body["enquiry"]["id"]
    assert customer_token

    # Admin sees notification after refresh / login
    admin_notifs = client.get("/api/admin/notifications", headers=auth_headers)
    assert admin_notifs.status_code == 200
    admin_data = admin_notifs.get_json()
    assert admin_data["unread_count"] == 1
    item = admin_data["notifications"][0]
    assert item["customer_name"] == "Arun Kumar"
    assert item["customer_email"] == "arun@example.com"
    assert item["product_name"] == "Wireless Mouse"
    assert item["enquiry_message"] == "Does this mouse support Bluetooth?"
    assert item["related_enquiry_id"] == enquiry_id
    assert item["is_read"] is False

    # Customer sees their own submission notification
    cust_headers = {"Authorization": f"Bearer {customer_token}"}
    cust_notifs = client.get("/api/customer/notifications", headers=cust_headers)
    assert cust_notifs.status_code == 200
    assert cust_notifs.get_json()["unread_count"] == 1
    assert cust_notifs.get_json()["notifications"][0]["notification_type"] == "enquiry_submitted"


def test_notification_security_and_customer_isolation(client, auth_headers, monkeypatch):
    _silence_all_emails(monkeypatch, ok=True)
    pid = _create_product(client, auth_headers)

    res_a = client.post(
        "/api/enquiries",
        json={
            "product_id": pid,
            "customer_name": "Alice",
            "email": "alice@example.com",
            "phone": "9876543210",
            "message": "Alice enquiry",
        },
    )
    res_b = client.post(
        "/api/enquiries",
        json={
            "product_id": pid,
            "customer_name": "Bob",
            "email": "bob@example.com",
            "phone": "9876543211",
            "message": "Bob enquiry",
        },
    )

    token_a = res_a.get_json()["customer_token"]
    token_b = res_b.get_json()["customer_token"]
    enquiry_b_id = res_b.get_json()["enquiry"]["id"]

    # Unauthenticated access rejected
    assert client.get("/api/admin/notifications").status_code == 401
    assert client.get("/api/customer/notifications").status_code == 401

    # Customer token cannot access admin endpoints
    assert (
        client.get("/api/admin/notifications", headers={"Authorization": f"Bearer {token_a}"}).status_code
        == 403
    )

    # Customer A only sees Alice's notifications and cannot touch Bob's
    bob_notifs = client.get(
        "/api/customer/notifications", headers={"Authorization": f"Bearer {token_b}"}
    ).get_json()["notifications"]
    bob_notif_id = bob_notifs[0]["notification_id"]

    alice_headers = {"Authorization": f"Bearer {token_a}"}
    alice_notifs = client.get("/api/customer/notifications", headers=alice_headers).get_json()["notifications"]
    assert len(alice_notifs) == 1
    assert "Bob" not in alice_notifs[0]["message"]

    assert client.patch(f"/api/customer/notifications/{bob_notif_id}/read", headers=alice_headers).status_code == 404
    assert client.delete(f"/api/customer/notifications/{bob_notif_id}", headers=alice_headers).status_code == 404
    assert (
        client.post(
            f"/api/customer/enquiries/{enquiry_b_id}/messages",
            json={"message": "Sneaky message"},
            headers=alice_headers,
        ).status_code
        == 404
    )


def test_admin_mark_read_mark_all_and_delete_notifications(client, auth_headers, monkeypatch):
    _silence_all_emails(monkeypatch, ok=True)
    pid = _create_product(client, auth_headers)

    for idx in range(2):
        client.post(
            "/api/enquiries",
            json={
                "product_id": pid,
                "customer_name": f"User {idx}",
                "email": f"user{idx}@example.com",
                "phone": f"987654321{idx}",
                "message": f"Question {idx}",
            },
        )

    listing = client.get("/api/admin/notifications", headers=auth_headers).get_json()
    assert listing["unread_count"] == 2
    first_id = listing["notifications"][0]["notification_id"]
    second_id = listing["notifications"][1]["notification_id"]

    mark_one = client.patch(f"/api/admin/notifications/{first_id}/read", headers=auth_headers)
    assert mark_one.status_code == 200
    assert mark_one.get_json()["unread_count"] == 1

    mark_all = client.patch("/api/admin/notifications/read-all", headers=auth_headers)
    assert mark_all.status_code == 200
    assert mark_all.get_json()["unread_count"] == 0

    delete_one = client.delete(f"/api/admin/notifications/{second_id}", headers=auth_headers)
    assert delete_one.status_code == 200
    remaining = client.get("/api/admin/notifications", headers=auth_headers).get_json()["notifications"]
    assert len(remaining) == 1


def test_admin_reply_status_update_and_customer_followup(client, auth_headers, monkeypatch):
    email_calls = []
    monkeypatch.setattr(
        "app.enquiries.send_new_enquiry_notification",
        lambda doc: email_calls.append(("admin_new", doc["customer_name"])) or True,
    )
    monkeypatch.setattr(
        "app.enquiries.send_customer_enquiry_confirmation",
        lambda doc: email_calls.append(("cust_confirm", doc["email"])) or True,
    )
    monkeypatch.setattr(
        "app.enquiries.send_admin_reply_email",
        lambda doc, msg: email_calls.append(("admin_reply", doc["email"], msg)) or True,
    )
    monkeypatch.setattr(
        "app.enquiries.send_customer_status_update_email",
        lambda doc: email_calls.append(("cust_status", doc["status"])) or True,
    )
    monkeypatch.setattr(
        "app.enquiries.send_customer_message_notification_to_admin",
        lambda doc, msg: email_calls.append(("cust_followup", msg)) or True,
    )

    pid = _create_product(client, auth_headers)
    created = client.post(
        "/api/enquiries",
        json={
            "product_id": pid,
            "customer_name": "Priya",
            "email": "priya@example.com",
            "phone": "9876543210",
            "message": "Is warranty included?",
        },
    ).get_json()

    eid = created["enquiry"]["id"]
    cust_headers = {"Authorization": f"Bearer {created['customer_token']}"}

    # Admin replies to enquiry
    reply_res = client.post(
        f"/api/admin/enquiries/{eid}/reply",
        json={"message": "Yes, 1 year warranty is included."},
        headers=auth_headers,
    )
    assert reply_res.status_code == 200
    assert reply_res.get_json()["email_sent"] is True
    assert reply_res.get_json()["enquiry"]["status"] == "In Progress"
    assert len(reply_res.get_json()["enquiry"]["replies"]) == 1

    # Admin updates status to Resolved
    res_update = client.patch(
        f"/api/admin/enquiries/{eid}",
        json={"status": "Resolved"},
        headers=auth_headers,
    )
    assert res_update.status_code == 200
    assert res_update.get_json()["email_sent"] is True

    # Customer checks notifications: submitted + admin_reply + enquiry_resolved
    cust_notifs = client.get("/api/customer/notifications", headers=cust_headers).get_json()["notifications"]
    types = [n["notification_type"] for n in cust_notifs]
    assert "enquiry_submitted" in types
    assert "admin_reply" in types
    assert "enquiry_resolved" in types

    # Customer sends follow-up message -> Admin gets notification
    followup = client.post(
        f"/api/customer/enquiries/{eid}/messages",
        json={"message": "Thanks, I will place an order today!"},
        headers=cust_headers,
    )
    assert followup.status_code == 201
    assert followup.get_json()["email_sent"] is True

    admin_notifs = client.get("/api/admin/notifications", headers=auth_headers).get_json()["notifications"]
    admin_types = [n["notification_type"] for n in admin_notifs]
    assert "customer_message" in admin_types
    assert ("admin_reply", "priya@example.com", "Yes, 1 year warranty is included.") in email_calls
    assert ("cust_status", "Resolved") in email_calls
    assert ("cust_followup", "Thanks, I will place an order today!") in email_calls


def test_duplicate_notification_dedupe_key_prevented(app):
    with app.app_context():
        db = get_db()
        first = create_notification(
            db,
            recipient=ADMIN_RECIPIENT,
            title="New enquiry",
            message="Test message",
            notification_type="enquiry_created",
            related_enquiry_id="abc123",
            dedupe_key="admin:enquiry_created:abc123",
        )
        second = create_notification(
            db,
            recipient=ADMIN_RECIPIENT,
            title="New enquiry",
            message="Test message",
            notification_type="enquiry_created",
            related_enquiry_id="abc123",
            dedupe_key="admin:enquiry_created:abc123",
        )
        assert first["notification_id"] == second["notification_id"]
        assert db.notifications.count_documents({"recipient": ADMIN_RECIPIENT}) == 1
