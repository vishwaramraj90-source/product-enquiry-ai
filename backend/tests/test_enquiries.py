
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


def _silence_email(monkeypatch):
    monkeypatch.setattr(
        "app.enquiries.send_new_enquiry_notification",
        lambda doc: None,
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

    monkeypatch.setattr(
        "app.enquiries.send_new_enquiry_notification",
        lambda doc: calls.append(doc.copy()),
    )

    product_id = _create_product(client, auth_headers)
    data = _enquiry_data(product_id)

    first = client.post("/api/enquiries", json=data)
    second = client.post("/api/enquiries", json=data)

    assert first.status_code == 201
    assert second.status_code == 409
    assert len(calls) == 1
