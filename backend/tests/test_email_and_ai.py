from types import SimpleNamespace

from app.email_service import (
    _clean_smtp_password,
    send_customer_enquiry_confirmation,
    send_new_enquiry_notification,
)


def test_clean_smtp_password_strips_gmail_app_password_spaces():
    assert _clean_smtp_password("smtp.gmail.com", "abcd efgh ijkl mnop") == "abcdefghijklmnop"
    assert _clean_smtp_password("smtp.other.com", "my pass word 123") == "my pass word 123"


def test_email_returns_false_when_smtp_not_configured(app):
    enquiry = {
        "customer_name": "Arun",
        "product_name": "Wireless Mouse",
        "email": "arun@example.com",
        "phone": "9876543210",
        "message": "Interested",
    }
    with app.app_context():
        assert send_new_enquiry_notification(enquiry) is False
        assert send_customer_enquiry_confirmation(enquiry) is False


def test_email_uses_ssl_on_port_465_and_tls_on_587(app, monkeypatch):
    used = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            self.host = host
            self.port = port
            self.tls_started = False

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def ehlo(self):
            return None

        def starttls(self):
            self.tls_started = True

        def login(self, user, password):
            used.append(("login", self.port, self.tls_started, user, password))

        def send_message(self, msg):
            used.append(("send", msg["To"], msg["Reply-To"]))

    class FakeSSL(FakeSMTP):
        pass

    monkeypatch.setattr("app.email_service.smtplib.SMTP", FakeSMTP)
    monkeypatch.setattr("app.email_service.smtplib.SMTP_SSL", FakeSSL)

    enquiry = {
        "customer_name": "Arun",
        "product_name": "Wireless Mouse",
        "email": "arun@example.com",
        "phone": "9876543210",
        "message": "Interested",
    }

    with app.app_context():
        app.config["MAIL_SERVER"] = "smtp.gmail.com"
        app.config["MAIL_USERNAME"] = "store@example.com"
        app.config["MAIL_PASSWORD"] = "abcd efgh ijkl mnop"
        app.config["ADMIN_EMAIL"] = "admin@example.com"

        app.config["MAIL_PORT"] = 587
        app.config["MAIL_USE_TLS"] = True
        app.config["MAIL_USE_SSL"] = False
        assert send_new_enquiry_notification(enquiry) is True

        app.config["MAIL_PORT"] = 465
        app.config["MAIL_USE_TLS"] = False
        assert send_customer_enquiry_confirmation(enquiry) is True

    assert used[0] == ("login", 587, True, "store@example.com", "abcdefghijklmnop")
    assert used[1] == ("send", "admin@example.com", "arun@example.com")
    assert used[2] == ("login", 465, False, "store@example.com", "abcdefghijklmnop")
    assert used[3] == ("send", "arun@example.com", None)


def test_ai_assistant_returns_cloudinary_image_url(app, client, auth_headers, monkeypatch):
    create = client.post(
        "/api/admin/products",
        data={
            "name": "Wireless Mouse",
            "description": "Ergonomic wireless mouse",
            "category": "Electronics",
            "price": "899",
            "stock": "5",
            "image_url": "https://res.cloudinary.com/hjz7hkxj/image/upload/v1797080326/0b2fe0d961ee4b9e816199dfa227a9ac.png",
        },
        headers=auth_headers,
        content_type="multipart/form-data",
    )
    assert create.status_code == 201

    class FakeModels:
        def generate_content(self, model, contents):
            return SimpleNamespace(text="We recommend the Wireless Mouse at ₹899, currently in stock.")

    class FakeGenAIClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr("app.ai_assistant.genai.Client", FakeGenAIClient)
    app.config["GEMINI_API_KEY"] = "fake-key"

    res = client.post("/api/assistant/chat", json={"message": "Do you have a mouse?"})
    assert res.status_code == 200
    body = res.get_json()
    assert len(body["products"]) == 1
    assert (
        body["products"][0]["image_url"]
        == "https://res.cloudinary.com/hjz7hkxj/image/upload/v1797080326/0b2fe0d961ee4b9e816199dfa227a9ac.png"
    )
