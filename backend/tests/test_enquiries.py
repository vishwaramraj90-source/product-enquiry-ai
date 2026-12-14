
import io

from .conftest import PNG_BYTES


def _create_product(client, headers):
    data = {
        "name": "Wireless Mouse",
        "description": "Ergonomic wireless mouse",
        "category": "Electronics",
        "price": "899",
        "stock": "10",
        "image": (io.BytesIO(PNG_BYTES), "mouse.png"),
    }

    response = client.post(
        "/api/admin/products",
        data=data,
        headers=headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 201
    return response.get_json()["product"]["id"]


def _enquiry_data(product_id):
    return {
        "product_id": product_id,
        "customer_name": "Test Customer",
        "email": "testcustomer@gmail.com",
        "phone": "9876543210",
        "message": "I am interested in this product.",
    }


def _silence_email(monkeypatch, admin_ok=True, customer_ok=True):
    monkeypatch.setattr(
        "app.enquiries.send_new_enquiry_notification",
        lambda doc: admin_ok,
    )
    monkeypatch.setattr(
        "app.enquiries.send_customer_enquiry_confirmation",
        lambda doc: customer_ok,
    )


def test_customer_can_submit_valid_enquiry(client, auth_headers, monkeypatch):
    _silence_email(monkeypatch)
    product_id = _create_product(client, auth_headers)

    response = client.post(
        "/api/enquiries",
        json=_enquiry_data(product_id),
    )

    assert response.status_code == 201

    result = response.get_json()
    assert result["message"] == "Your enquiry has been submitted successfully."
    assert result["enquiry"]["customer_name"] == "Test Customer"
    assert result["enquiry"]["product_name"] == "Wireless Mouse"
    assert result["enquiry"]["status"] == "New"


def test_duplicate_enquiry_is_rejected(client, auth_headers, monkeypatch):
    _silence_email(monkeypatch)
    product_id = _create_product(client, auth_headers)
    data = _enquiry_data(product_id)

    first = client.post("/api/enquiries", json=data)
    second = client.post("/api/enquiries", json=data)

    assert first.status_code == 201
    assert second.status_code == 409
    assert "already submitted" in second.get_json()["error"].lower()


def test_different_enquiry_is_accepted(client, auth_headers, monkeypatch):
    _silence_email(monkeypatch)
    product_id = _create_product(client, auth_headers)
    data = _enquiry_data(product_id)

    first = client.post("/api/enquiries", json=data)

    data["message"] = "Can you provide warranty details?"

    second = client.post("/api/enquiries", json=data)

    assert first.status_code == 201
    assert second.status_code == 201


def test_invalid_email_is_rejected(client, auth_headers):
    product_id = _create_product(client, auth_headers)
    data = _enquiry_data(product_id)
    data["email"] = "invalid-email"

    response = client.post("/api/enquiries", json=data)

    assert response.status_code == 400
    assert "valid email" in response.get_json()["error"].lower()


def test_missing_message_is_rejected(client, auth_headers):
    product_id = _create_product(client, auth_headers)
    data = _enquiry_data(product_id)
    data["message"] = ""

    response = client.post("/api/enquiries", json=data)

    assert response.status_code == 400


def test_invalid_product_id_is_rejected(client):
    data = _enquiry_data("invalid-id")

    response = client.post("/api/enquiries", json=data)

    assert response.status_code == 400


def test_nonexistent_product_is_rejected(client):
    data = _enquiry_data("507f1f77bcf86cd799439011")

    response = client.post("/api/enquiries", json=data)

    assert response.status_code == 404


def test_admin_can_view_enquiries(client, auth_headers, monkeypatch):
    _silence_email(monkeypatch)
    product_id = _create_product(client, auth_headers)

    client.post(
        "/api/enquiries",
        json=_enquiry_data(product_id),
    )

    response = client.get(
        "/api/admin/enquiries",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert len(response.get_json()["enquiries"]) == 1


def test_admin_enquiry_list_requires_login(client):
    response = client.get("/api/admin/enquiries")

    assert response.status_code == 401


def test_admin_can_update_enquiry_status(client, auth_headers, monkeypatch):
    _silence_email(monkeypatch)
    product_id = _create_product(client, auth_headers)

    submitted = client.post(
        "/api/enquiries",
        json=_enquiry_data(product_id),
    )

    enquiry_id = submitted.get_json()["enquiry"]["id"]

    response = client.patch(
        f"/api/admin/enquiries/{enquiry_id}",
        json={"status": "In Progress"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.get_json()["enquiry"]["status"] == "In Progress"


def test_invalid_enquiry_status_is_rejected(client, auth_headers, monkeypatch):
    _silence_email(monkeypatch)
    product_id = _create_product(client, auth_headers)

    submitted = client.post(
        "/api/enquiries",
        json=_enquiry_data(product_id),
    )

    enquiry_id = submitted.get_json()["enquiry"]["id"]

    response = client.patch(
        f"/api/admin/enquiries/{enquiry_id}",
        json={"status": "Invalid"},
        headers=auth_headers,
    )

    assert response.status_code == 400


def test_email_notification_sent_once_for_new_enquiry(
    client, auth_headers, monkeypatch
):
    calls = []
    customer_calls = []

    monkeypatch.setattr(
        "app.enquiries.send_new_enquiry_notification",
        lambda doc: calls.append(doc.copy()) or True,
    )
    monkeypatch.setattr(
        "app.enquiries.send_customer_enquiry_confirmation",
        lambda doc: customer_calls.append(doc.copy()) or True,
    )

    product_id = _create_product(client, auth_headers)
    data = _enquiry_data(product_id)

    first = client.post("/api/enquiries", json=data)
    second = client.post("/api/enquiries", json=data)

    assert first.status_code == 201
    assert first.get_json()["email_sent"] is True
    assert second.status_code == 409
    assert len(calls) == 1
    assert len(customer_calls) == 1


def test_enquiry_is_saved_and_warns_when_email_fails(
    client, auth_headers, monkeypatch
):
    _silence_email(monkeypatch, admin_ok=False, customer_ok=False)
    product_id = _create_product(client, auth_headers)

    response = client.post("/api/enquiries", json=_enquiry_data(product_id))
    assert response.status_code == 201
    body = response.get_json()
    assert body["email_sent"] is False
    assert body["admin_email_sent"] is False
    assert "could not be sent" in body["message"].lower()

    admin_list = client.get("/api/admin/enquiries", headers=auth_headers).get_json()["enquiries"]
    assert len(admin_list) == 1
    assert admin_list[0]["email_status"]["admin_notified"] is False


def test_admin_can_get_and_delete_enquiry(client, auth_headers, monkeypatch):
    _silence_email(monkeypatch)
    product_id = _create_product(client, auth_headers)
    created = client.post("/api/enquiries", json=_enquiry_data(product_id)).get_json()["enquiry"]

    detail = client.get(f"/api/admin/enquiries/{created['id']}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.get_json()["enquiry"]["email"] == "testcustomer@gmail.com"

    deleted = client.delete(f"/api/admin/enquiries/{created['id']}", headers=auth_headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/admin/enquiries/{created['id']}", headers=auth_headers).status_code == 404
