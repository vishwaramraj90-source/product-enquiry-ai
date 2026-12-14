import os
import shutil
import tempfile

import mongomock
import pytest

from app import create_app
from app.config import Config
from werkzeug.security import generate_password_hash

TEST_USERNAME = "admin"
TEST_PASSWORD = "correct-horse-battery"


class TestConfig(Config):
    TESTING = True
    APP_ENV = "testing"
    JWT_SECRET_KEY = "test-secret-key-for-pytest-only"
    SECRET_KEY = "test-flask-secret"
    MONGO_DB_NAME = "test_product_enquiry_ai"
    ADMIN_USERNAME = TEST_USERNAME
    ADMIN_PASSWORD_HASH = generate_password_hash(TEST_PASSWORD)
    LOW_STOCK_THRESHOLD = 5
    MAX_UPLOAD_MB = 1
    CLOUDINARY_CLOUD_NAME = ""
    CLOUDINARY_API_KEY = ""
    CLOUDINARY_API_SECRET = ""
    MAIL_USERNAME = ""
    MAIL_PASSWORD = ""
    ADMIN_EMAIL = ""
    GEMINI_API_KEY = ""


@pytest.fixture
def upload_dir():
    path = tempfile.mkdtemp(prefix="pea-uploads-")
    yield path
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def app(upload_dir):
    class Cfg(TestConfig):
        UPLOAD_FOLDER = upload_dir

    return create_app(Cfg, mongo_client=mongomock.MongoClient())


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def admin_token(client):
    res = client.post("/api/admin/login", json={"username": TEST_USERNAME, "password": TEST_PASSWORD})
    assert res.status_code == 200, res.get_json()
    return res.get_json()["access_token"]


@pytest.fixture
def auth_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP_BYTES = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 64


@pytest.fixture
def product_form():
    return {"name": "Wireless Headphones", "description": "Over-ear", "category": "Electronics",
            "price": "2499", "stock": "12"}
