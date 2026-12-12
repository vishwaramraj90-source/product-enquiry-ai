import io
import os

from .conftest import JPG_BYTES, PNG_BYTES, WEBP_BYTES


def _image(name, data):
    return {"image": (io.BytesIO(data), name)}


def _create(client, headers, form, image=None):
    data = dict(form)
    data.update(image or _image("shoe.png", PNG_BYTES))
    return client.post("/api/admin/products", data=data, headers=headers, content_type="multipart/form-data")


def test_add_product_with_image(client, auth_headers, product_form, upload_dir):
    res = _create(client, auth_headers, product_form)
    assert res.status_code == 201
    product = res.get_json()["product"]
    assert product["name"] == "Wireless Headphones"
    assert product["price"] == 2499.0
    assert product["stock"] == 12
    assert product["image_url"].startswith("/uploads/")
    assert len(os.listdir(upload_dir)) == 1


def test_add_product_requires_login(client, product_form):
    data = dict(product_form)
    data.update(_image("shoe.png", PNG_BYTES))
    res = client.post("/api/admin/products", data=data, content_type="multipart/form-data")
    assert res.status_code == 401


def test_add_product_validation_errors(client, auth_headers, product_form):
    bad = dict(product_form, name="A", price="-5", stock="1.5", category="Cars")
    res = _create(client, auth_headers, bad)
    assert res.status_code == 400
    errors = res.get_json()["errors"]
    assert {"name", "price", "stock", "category"} <= set(errors)


def test_price_with_more_than_two_decimals_is_rejected(client, auth_headers, product_form):
    res = _create(client, auth_headers, dict(product_form, price="10.555"))
    assert res.status_code == 400
    assert "price" in res.get_json()["errors"]


def test_add_product_without_image_is_rejected(client, auth_headers, product_form):
    res = client.post("/api/admin/products", data=product_form, headers=auth_headers,
                      content_type="multipart/form-data")
    assert res.status_code == 400
    assert "image" in res.get_json()["errors"]


def test_upload_rejects_unsupported_extension(client, auth_headers, product_form):
    res = _create(client, auth_headers, product_form, _image("virus.exe", PNG_BYTES))
    assert res.status_code == 400
    assert "image" in res.get_json()["errors"]


def test_upload_rejects_disguised_file(client, auth_headers, product_form):
    res = _create(client, auth_headers, product_form, _image("fake.png", b"<script>alert(1)</script>"))
    assert res.status_code == 400
    assert "not a valid" in res.get_json()["errors"]["image"]


def test_upload_rejects_extension_content_mismatch(client, auth_headers, product_form):
    res = _create(client, auth_headers, product_form, _image("photo.png", JPG_BYTES))
    assert res.status_code == 400


def test_upload_rejects_oversized_image(client, auth_headers, product_form):
    big = b"\xff\xd8\xff" + b"0" * (2 * 1024 * 1024)
    res = _create(client, auth_headers, product_form, _image("big.jpg", big))
    assert res.status_code == 413


def test_webp_and_jpg_uploads_accepted(client, auth_headers, product_form):
    assert _create(client, auth_headers, product_form, _image("a.webp", WEBP_BYTES)).status_code == 201
    assert _create(client, auth_headers, product_form, _image("b.jpeg", JPG_BYTES)).status_code == 201


def test_uploaded_image_is_served(client, auth_headers, product_form):
    product = _create(client, auth_headers, product_form).get_json()["product"]
    res = client.get(product["image_url"])
    assert res.status_code == 200
    assert res.data == PNG_BYTES


def test_edit_product_fields_and_stock(client, auth_headers, product_form):
    pid = _create(client, auth_headers, product_form).get_json()["product"]["id"]
    res = client.put(f"/api/admin/products/{pid}", data={"price": "1999", "stock": "3", "category": "Fashion"},
                     headers=auth_headers, content_type="multipart/form-data")
    assert res.status_code == 200
    product = res.get_json()["product"]
    assert product["price"] == 1999.0
    assert product["stock"] == 3
    assert product["category"] == "Fashion"
    assert product["name"] == "Wireless Headphones"


def test_edit_replaces_image_and_deletes_old_file(client, auth_headers, product_form, upload_dir):
    pid = _create(client, auth_headers, product_form).get_json()["product"]["id"]
    res = client.put(f"/api/admin/products/{pid}", data=_image("new.webp", WEBP_BYTES),
                     headers=auth_headers, content_type="multipart/form-data")
    assert res.status_code == 200
    assert len(os.listdir(upload_dir)) == 1
    assert res.get_json()["product"]["image_url"].endswith(".webp")


def test_edit_with_nothing_to_update_is_rejected(client, auth_headers, product_form):
    pid = _create(client, auth_headers, product_form).get_json()["product"]["id"]
    res = client.put(f"/api/admin/products/{pid}", data={}, headers=auth_headers,
                     content_type="multipart/form-data")
    assert res.status_code == 400


def test_invalid_object_id_returns_404_not_500(client, auth_headers):
    assert client.get("/api/admin/products/not-an-id", headers=auth_headers).status_code == 404
    assert client.put("/api/admin/products/not-an-id", data={"stock": "1"}, headers=auth_headers,
                      content_type="multipart/form-data").status_code == 404
    assert client.delete("/api/admin/products/not-an-id", headers=auth_headers).status_code == 404


def test_delete_product_removes_record_and_image(client, auth_headers, product_form, upload_dir):
    pid = _create(client, auth_headers, product_form).get_json()["product"]["id"]
    assert client.delete(f"/api/admin/products/{pid}", headers=auth_headers).status_code == 200
    assert client.get(f"/api/products/{pid}").status_code == 404
    assert os.listdir(upload_dir) == []


def test_delete_requires_login(client, auth_headers, product_form):
    pid = _create(client, auth_headers, product_form).get_json()["product"]["id"]
    assert client.delete(f"/api/admin/products/{pid}").status_code == 401


def test_customer_listing_hides_stock_and_syncs_with_admin(client, auth_headers, product_form):
    pid = _create(client, auth_headers, product_form).get_json()["product"]["id"]
    public = client.get("/api/products").get_json()["products"]
    assert len(public) == 1
    assert "stock" not in public[0]
    assert public[0]["name"] == "Wireless Headphones"

    client.put(f"/api/admin/products/{pid}", data={"name": "Studio Headphones"},
               headers=auth_headers, content_type="multipart/form-data")
    assert client.get("/api/products").get_json()["products"][0]["name"] == "Studio Headphones"


def test_customer_search_and_category_filters(client, auth_headers, product_form):
    _create(client, auth_headers, product_form)
    _create(client, auth_headers, dict(product_form, name="Running Shoes", category="Sports"))
    assert len(client.get("/api/products?search=shoes").get_json()["products"]) == 1
    assert len(client.get("/api/products?category=Electronics").get_json()["products"]) == 1
    assert len(client.get("/api/products?search=zzz").get_json()["products"]) == 0


def test_dashboard_stats(client, auth_headers, product_form):
    _create(client, auth_headers, dict(product_form, stock="12"))
    _create(client, auth_headers, dict(product_form, name="Cable", stock="2"))
    stats = client.get("/api/admin/stats", headers=auth_headers).get_json()
    assert stats["total_products"] == 2
    assert stats["total_stock"] == 14
    assert stats["low_stock_count"] == 1
    assert stats["low_stock_products"][0]["name"] == "Cable"
