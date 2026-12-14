from types import SimpleNamespace
import importlib
import smtplib

import app.config as config_mod
from app.config import select_effective_email_provider, validate_email_config
from app.email_service import (
    _clean_smtp_password,
    get_last_email_error,
    get_last_email_provider,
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


def test_validate_email_config_catches_missing_and_invalid_fields():
    ok, problems = validate_email_config({
        "MAIL_SERVER": "",
        "MAIL_PORT": 0,
        "MAIL_USE_TLS": True,
        "MAIL_USERNAME": "",
        "MAIL_PASSWORD": "",
        "ADMIN_EMAIL": "bad-email",
    })
    assert ok is False
    assert len(problems) >= 5

    ok2, problems2 = validate_email_config({
        "MAIL_SERVER": "smtp.gmail.com",
        "MAIL_PORT": 587,
        "MAIL_USE_TLS": True,
        "MAIL_USERNAME": "store@example.com",
        "MAIL_PASSWORD": "secret",
        "ADMIN_EMAIL": "admin@example.com",
    })
    assert ok2 is True
    assert problems2 == []


def test_smtp_auth_error_records_safe_diagnostic_without_exposing_password(app, monkeypatch):
    class AuthFailSMTP:
        def __init__(self, host, port, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def ehlo(self):
            pass

        def starttls(self):
            pass

        def login(self, user, password):
            raise smtplib.SMTPAuthenticationError(535, b"Bad credentials")

    monkeypatch.setattr("app.email_service.smtplib.SMTP", AuthFailSMTP)

    enquiry = {
        "customer_name": "Arun",
        "product_name": "Wireless Mouse",
        "email": "arun@example.com",
        "phone": "9876543210",
        "message": "Interested",
    }

    with app.app_context():
        app.config["MAIL_SERVER"] = "smtp.gmail.com"
        app.config["MAIL_PORT"] = 587
        app.config["MAIL_USE_TLS"] = True
        app.config["MAIL_USERNAME"] = "store@example.com"
        app.config["MAIL_PASSWORD"] = "super-secret-app-password"
        app.config["ADMIN_EMAIL"] = "admin@example.com"

        assert send_new_enquiry_notification(enquiry) is False
        err = get_last_email_error()
        assert "authentication failed" in err.lower()
        assert "super-secret-app-password" not in err


def test_admin_email_status_endpoint_hides_secrets(app, client, auth_headers):
    app.config["MAIL_SERVER"] = "smtp.gmail.com"
    app.config["MAIL_PORT"] = 587
    app.config["MAIL_USE_TLS"] = True
    app.config["MAIL_USERNAME"] = "store@example.com"
    app.config["MAIL_PASSWORD"] = "super-secret-app-password"
    app.config["ADMIN_EMAIL"] = "admin@example.com"

    res = client.get("/api/admin/email-status", headers=auth_headers)
    assert res.status_code == 200
    body = res.get_json()
    assert body["configured"] is True
    assert body["has_mail_password"] is True
    assert "super-secret-app-password" not in res.get_data(as_text=True)


def test_config_supports_smtp_aliases_and_mail_default_sender(monkeypatch):
    for key in [
        "MAIL_SERVER", "MAIL_PORT", "MAIL_USERNAME", "MAIL_PASSWORD", "MAIL_FROM",
        "SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "MAIL_DEFAULT_SENDER",
    ]:
        monkeypatch.delenv(key, raising=False)

    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "465")
    monkeypatch.setenv("SMTP_USERNAME", "render@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "abcd efgh ijkl mnop")
    monkeypatch.setenv("MAIL_DEFAULT_SENDER", "Store <render@gmail.com>")

    # Reload config module without clobbering .env (patch load_dotenv to no-op for this test)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    reloaded = importlib.reload(config_mod)
    try:
        assert reloaded.Config.MAIL_SERVER == "smtp.gmail.com"
        assert reloaded.Config.MAIL_PORT == 465
        assert reloaded.Config.MAIL_USE_SSL is True
        assert reloaded.Config.MAIL_USERNAME == "render@gmail.com"
        assert reloaded.Config.MAIL_PASSWORD == "abcd efgh ijkl mnop"
        assert reloaded.Config.MAIL_FROM == "Store <render@gmail.com>"
    finally:
        importlib.reload(config_mod)


def test_resend_fallback_used_when_smtp_port_blocked(app, monkeypatch):
    class TimeoutSMTP:
        def __init__(self, host, port, timeout=None):
            raise TimeoutError("timed out")

    monkeypatch.setattr("app.email_service.smtplib.SMTP", TimeoutSMTP)

    sent_payloads = []

    class FakeResp:
        ok = True
        status_code = 200

    def fake_post(url, headers=None, json=None, timeout=None):
        sent_payloads.append((url, headers["Authorization"], json))
        return FakeResp()

    monkeypatch.setattr("app.email_service.requests.post", fake_post)

    enquiry = {
        "customer_name": "Arun",
        "product_name": "Wireless Mouse",
        "email": "arun@example.com",
        "phone": "9876543210",
        "message": "Interested",
    }

    with app.app_context():
        app.config["EMAIL_PROVIDER"] = "auto"
        app.config["MAIL_SERVER"] = "smtp.gmail.com"
        app.config["MAIL_PORT"] = 587
        app.config["MAIL_USE_TLS"] = True
        app.config["MAIL_USERNAME"] = "store@example.com"
        app.config["MAIL_PASSWORD"] = "abcdefghijklmnop"
        app.config["ADMIN_EMAIL"] = "admin@example.com"
        app.config["RESEND_API_KEY"] = "re_test_key"

        assert send_new_enquiry_notification(enquiry) is True
        assert get_last_email_provider() == "resend"
        assert send_customer_enquiry_confirmation(enquiry) is True
        assert get_last_email_provider() == "resend"

    assert len(sent_payloads) == 2
    assert sent_payloads[0][2]["to"] == ["admin@example.com"]
    assert sent_payloads[0][2]["reply_to"] == "arun@example.com"
    assert sent_payloads[1][2]["to"] == ["arun@example.com"]


def test_smtp_timeout_without_resend_records_clear_error(app, monkeypatch):
    class TimeoutSMTP:
        def __init__(self, host, port, timeout=None):
            raise TimeoutError("timed out")

    monkeypatch.setattr("app.email_service.smtplib.SMTP", TimeoutSMTP)

    enquiry = {
        "customer_name": "Arun",
        "product_name": "Wireless Mouse",
        "email": "arun@example.com",
        "phone": "9876543210",
        "message": "Interested",
    }

    with app.app_context():
        app.config["EMAIL_PROVIDER"] = "auto"
        app.config["MAIL_SERVER"] = "smtp.gmail.com"
        app.config["MAIL_PORT"] = 587
        app.config["MAIL_USE_TLS"] = True
        app.config["MAIL_USERNAME"] = "store@example.com"
        app.config["MAIL_PASSWORD"] = "abcdefghijklmnop"
        app.config["ADMIN_EMAIL"] = "admin@example.com"
        app.config["RESEND_API_KEY"] = ""

        assert send_new_enquiry_notification(enquiry) is False
        assert "timed out" in get_last_email_error().lower()


def test_render_auto_mode_prefers_resend_and_avoids_gmail_sender(monkeypatch):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("MAIL_DEFAULT_SENDER", "mygmail@gmail.com")
    monkeypatch.setenv("RESEND_API_KEY", "re_secret_123")
    monkeypatch.delenv("RESEND_FROM", raising=False)

    reloaded = importlib.reload(config_mod)
    try:
        assert reloaded.Config.IS_RENDER is True
        assert "onboarding@resend.dev" in reloaded.Config.RESEND_FROM
        assert select_effective_email_provider({
            "EMAIL_PROVIDER": "auto",
            "RESEND_API_KEY": "re_secret_123",
            "IS_RENDER": True,
        }) == "resend"
    finally:
        importlib.reload(config_mod)


def test_resend_retries_transient_503_with_idempotency_key(app, monkeypatch):
    monkeypatch.setattr("app.email_service.time.sleep", lambda *_: None)
    attempts = []

    class FakeResp:
        def __init__(self, status_code, body):
            self.status_code = status_code
            self.ok = 200 <= status_code < 300
            self._body = body

        def json(self):
            return self._body

    def fake_post(url, headers=None, json=None, timeout=None):
        attempts.append((headers.get("Idempotency-Key"), headers.get("Authorization")))
        if len(attempts) == 1:
            return FakeResp(503, {"message": "Temporary error"})
        return FakeResp(200, {"id": "email_1"})

    monkeypatch.setattr("app.email_service.requests.post", fake_post)

    with app.app_context():
        app.config["EMAIL_PROVIDER"] = "resend"
        app.config["RESEND_API_KEY"] = "re_test_key"
        app.config["ADMIN_EMAIL"] = "admin@example.com"

        ok = send_new_enquiry_notification({
            "id": "enq999",
            "customer_name": "Arun",
            "product_name": "Wireless Mouse",
            "email": "arun@example.com",
            "phone": "9876543210",
            "message": "Hello",
        })
        assert ok is True
        assert get_last_email_provider() == "resend"
        assert len(attempts) == 2
        assert attempts[0][0] == "admin-new-enq999"
        assert attempts[1][0] == "admin-new-enq999"


def test_admin_test_email_and_resend_enquiry_endpoints(app, client, auth_headers, monkeypatch):
    monkeypatch.setattr("app.email_service.time.sleep", lambda *_: None)

    class FakeResp:
        ok = True
        status_code = 200

        def json(self):
            return {"id": "msg_123"}

    monkeypatch.setattr("app.email_service.requests.post", lambda *a, **kw: FakeResp())

    app.config["EMAIL_PROVIDER"] = "resend"
    app.config["RESEND_API_KEY"] = "re_super_secret_token"
    app.config["ADMIN_EMAIL"] = "admin@example.com"

    test_res = client.post("/api/admin/email-status/test", headers=auth_headers)
    assert test_res.status_code == 200
    assert test_res.get_json()["provider"] == "resend"
    assert "re_super_secret_token" not in test_res.get_data(as_text=True)

    # Create a product & an enquiry that failed email initially
    import io
    from .conftest import PNG_BYTES
    prod = client.post(
        "/api/admin/products",
        data={
            "name": "Mouse",
            "description": "Wireless",
            "category": "Electronics",
            "price": "500",
            "stock": "5",
            "image": (io.BytesIO(PNG_BYTES), "mouse.png"),
        },
        headers=auth_headers,
        content_type="multipart/form-data",
    ).get_json()["product"]

    monkeypatch.setattr("app.enquiries.send_new_enquiry_notification", lambda *a, **kw: False)
    monkeypatch.setattr("app.enquiries.send_customer_enquiry_confirmation", lambda *a, **kw: False)
    enq = client.post(
        "/api/enquiries",
        json={
            "product_id": prod["id"],
            "customer_name": "Arun",
            "email": "arun@example.com",
            "phone": "9876543210",
            "message": "Need quote",
        },
    ).get_json()["enquiry"]

    # Retry succeeds and avoids duplicate retries afterwards
    monkeypatch.setattr("app.enquiries.send_new_enquiry_notification", lambda *a, **kw: True)
    monkeypatch.setattr("app.enquiries.send_customer_enquiry_confirmation", lambda *a, **kw: True)
    retry = client.post(f"/api/admin/enquiries/{enq['id']}/resend-email", headers=auth_headers)
    assert retry.status_code == 200
    assert retry.get_json()["email_sent"] is True

    second_retry = client.post(f"/api/admin/enquiries/{enq['id']}/resend-email", headers=auth_headers)
    assert second_retry.status_code == 409
