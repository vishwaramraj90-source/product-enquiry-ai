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


def test_cloudinary_upload_used_when_configured(app, client, auth_headers, product_form, monkeypatch):
    app.config["CLOUDINARY_CLOUD_NAME"] = "demo"
    app.config["CLOUDINARY_API_KEY"] = "key123"
    app.config["CLOUDINARY_API_SECRET"] = "secret456"

    uploaded_urls = []
    destroyed_ids = []

    class FakeResp:
        ok = True
        status_code = 200

        def __init__(self, data):
            self._data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    def fake_post(url, data=None, files=None, timeout=None):
        if url.endswith("/image/upload"):
            secure = "https://res.cloudinary.com/demo/image/upload/v1/product.png"
            uploaded_urls.append(secure)
            return FakeResp({"secure_url": secure, "public_id": "product-enquiry-ai/abc"})
        if url.endswith("/image/destroy"):
            destroyed_ids.append(data["public_id"])
            return FakeResp({"result": "ok"})
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr("app.uploads.requests.post", fake_post)

    res = _create(client, auth_headers, product_form)
    assert res.status_code == 201
    product = res.get_json()["product"]
    assert product["image_url"] == "https://res.cloudinary.com/demo/image/upload/v1/product.png"
    assert len(uploaded_urls) == 1

    # Editing text fields preserves the Cloudinary URL
    edit_res = client.put(
        f"/api/admin/products/{product['id']}",
        data={"price": "1999"},
        headers=auth_headers,
        content_type="multipart/form-data",
    )
    assert edit_res.status_code == 200
    assert edit_res.get_json()["product"]["image_url"] == product["image_url"]

    # Deleting removes the Cloudinary asset
    del_res = client.delete(f"/api/admin/products/{product['id']}", headers=auth_headers)
    assert del_res.status_code == 200
    assert destroyed_ids == ["product-enquiry-ai/abc"]


def test_create_and_edit_product_with_image_url(client, auth_headers, product_form):
    data = dict(product_form, image_url="https://res.cloudinary.com/demo/image/upload/v1/mouse.png")
    res = client.post("/api/admin/products", data=data, headers=auth_headers, content_type="multipart/form-data")
    assert res.status_code == 201
    product = res.get_json()["product"]
    assert product["image_url"] == "https://res.cloudinary.com/demo/image/upload/v1/mouse.png"

    edit = client.put(
        f"/api/admin/products/{product['id']}",
        data={"image_url": "https://res.cloudinary.com/demo/image/upload/v2/mouse.png"},
        headers=auth_headers,
        content_type="multipart/form-data",
    )
    assert edit.status_code == 200
    assert edit.get_json()["product"]["image_url"] == "https://res.cloudinary.com/demo/image/upload/v2/mouse.png"


def test_cloudinary_replace_removes_old_asset_and_skips_shared_asset(
    app, client, auth_headers, product_form, monkeypatch
):
    app.config["CLOUDINARY_CLOUD_NAME"] = "demo"
    app.config["CLOUDINARY_API_KEY"] = "key123"
    app.config["CLOUDINARY_API_SECRET"] = "secret456"

    counter = {"n": 0}
    destroyed = []

    class FakeResp:
        ok = True
        status_code = 200

        def __init__(self, data):
            self._data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    def fake_post(url, data=None, files=None, timeout=None):
        if url.endswith("/image/upload"):
            counter["n"] += 1
            idx = counter["n"]
            return FakeResp({
                "secure_url": f"https://res.cloudinary.com/demo/image/upload/v{idx}/img{idx}.png",
                "public_id": f"product-enquiry-ai/img{idx}",
            })
        if url.endswith("/image/destroy"):
            destroyed.append(data["public_id"])
            return FakeResp({"result": "ok"})
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr("app.uploads.requests.post", fake_post)

    p1 = _create(client, auth_headers, product_form).get_json()["product"]

    # Replace image on p1 -> img1 should be destroyed, img2 should be stored
    rep = client.put(
        f"/api/admin/products/{p1['id']}",
        data=_image("replacement.webp", WEBP_BYTES),
        headers=auth_headers,
        content_type="multipart/form-data",
    )
    assert rep.status_code == 200
    assert rep.get_json()["product"]["image_url"] == "https://res.cloudinary.com/demo/image/upload/v2/img2.png"
    assert destroyed == ["product-enquiry-ai/img1"]

    # Simulate another product sharing img2 public_id; deleting p1 must NOT destroy img2
    from app.db import get_db
    with app.app_context():
        get_db().products.insert_one({
            "name": "Duplicate Ref",
            "category": "Electronics",
            "price": 100.0,
            "stock": 1,
            "image_url": "https://res.cloudinary.com/demo/image/upload/v2/img2.png",
            "cloudinary_public_id": "product-enquiry-ai/img2",
        })

    del_res = client.delete(f"/api/admin/products/{p1['id']}", headers=auth_headers)
    assert del_res.status_code == 200
    assert destroyed == ["product-enquiry-ai/img1"]


def test_missing_local_file_returns_none_image_url(app, client):
    from app.db import get_db
    with app.app_context():
        get_db().products.insert_one({
            "name": "Kettle",
            "description": "Electric kettle",
            "category": "Home & Kitchen",
            "price": 1499.0,
            "stock": 5,
            "image_url": None,
            "image_filename": "does-not-exist-on-disk.jpg",
        })

    products = client.get("/api/products").get_json()["products"]
    assert len(products) == 1
    assert products[0]["image_url"] is None


def test_sync_script_dry_run_and_preserves_existing_urls(app, upload_dir, monkeypatch):
    from app.db import get_db
    from scripts.sync_product_images import sync_images
    import os

    app.config["CLOUDINARY_CLOUD_NAME"] = "demo"
    app.config["CLOUDINARY_API_KEY"] = "key123"
    app.config["CLOUDINARY_API_SECRET"] = "secret456"

    local_file = os.path.join(upload_dir, "local.png")
    with open(local_file, "wb") as fh:
        fh.write(PNG_BYTES)

    monkeypatch.setattr(
        "scripts.sync_product_images.upload_to_cloudinary",
        lambda fs, ext: ("https://res.cloudinary.com/demo/image/upload/v9/local.png", "product-enquiry-ai/local"),
    )

    with app.app_context():
        db = get_db()
        existing_url = "https://res.cloudinary.com/hjz7hkxj/image/upload/v1797080326/0b2fe0d961ee4b9e816199dfa227a9ac.png"
        db.products.insert_many([
            {"name": "Wireless Mouse", "image_url": existing_url, "image_filename": None},
            {"name": "Recoverable Item", "image_url": None, "image_filename": "local.png"},
            {"name": "Lost Item", "image_url": None, "image_filename": "missing.jpg"},
        ])

        # Dry run must not modify database
        dry = sync_images(db, upload_dir, apply=False)
        assert dry["preserved"] == 1
        assert dry["would_update"] == 1
        assert dry["missing_unrecovered"] == 1
        assert db.products.find_one({"name": "Recoverable Item"})["image_url"] is None

        # Apply must update only recoverable item and preserve Wireless Mouse
        applied = sync_images(db, upload_dir, apply=True)
        assert applied["preserved"] == 1
        assert applied["updated"] == 1
        assert applied["missing_unrecovered"] == 1
        assert db.products.find_one({"name": "Wireless Mouse"})["image_url"] == existing_url
        assert db.products.find_one({"name": "Recoverable Item"})["image_url"] == "https://res.cloudinary.com/demo/image/upload/v9/local.png"
        assert db.products.find_one({"name": "Lost Item"})["image_url"] is None
