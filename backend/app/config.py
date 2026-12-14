
import os
from urllib.parse import urlparse
from dotenv import load_dotenv

# Get the backend directory
BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)

# Always load backend/.env
load_dotenv(
    os.path.join(BASE_DIR, ".env"),
    override=True
)

DEV_SECRET_PLACEHOLDER = "dev-only-change-me"

# Product categories
PRODUCT_CATEGORIES = [
    "Electronics",
    "Fashion",
    "Home & Kitchen",
    "Beauty",
    "Sports",
    "Books",
    "Other",
]


def _int_env(name, default):
    return int(os.getenv(name, str(default)))


def _parse_cloudinary_url(raw_url):
    """Extract (cloud_name, api_key, api_secret) from a CLOUDINARY_URL string."""
    if not raw_url:
        return "", "", ""
    parsed = urlparse(raw_url.strip())
    if parsed.scheme != "cloudinary":
        return "", "", ""
    return (
        (parsed.hostname or "").strip(),
        (parsed.username or "").strip(),
        (parsed.password or "").strip(),
    )


_cld_url_cloud, _cld_url_key, _cld_url_secret = _parse_cloudinary_url(
    os.getenv("CLOUDINARY_URL", "")
)


class Config:
    """Application configuration."""

    APP_ENV = os.getenv("FLASK_ENV", "development")
    TESTING = False

    SECRET_KEY = os.getenv(
        "SECRET_KEY",
        DEV_SECRET_PLACEHOLDER
    )

    JWT_SECRET_KEY = os.getenv(
        "JWT_SECRET_KEY",
        DEV_SECRET_PLACEHOLDER
    )

    JWT_ALGORITHM = "HS256"
    JWT_EXPIRES_HOURS = _int_env("JWT_EXPIRES_HOURS", 8)

    # MongoDB configuration
    MONGO_URI = os.getenv("MONGO_URI", "")
    MONGO_DB_NAME = os.getenv(
        "MONGO_DB_NAME",
        "product_enquiry_ai"
    )

    # Admin credentials
    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "")
    ADMIN_PASSWORD_HASH = os.getenv(
        "ADMIN_PASSWORD_HASH",
        ""
    )

    # Gemini AI
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()

    # Cloudinary image storage
    CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip() or _cld_url_cloud
    CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY", "").strip() or _cld_url_key
    CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "").strip() or _cld_url_secret
    CLOUDINARY_FOLDER = os.getenv("CLOUDINARY_FOLDER", "product-enquiry-ai").strip()

    # Email Notification (Gmail SMTP)
    MAIL_SERVER = os.getenv(
        "MAIL_SERVER",
        "smtp.gmail.com"
    ).strip()

    MAIL_PORT = _int_env("MAIL_PORT", 587)

    MAIL_USE_TLS = (
        os.getenv("MAIL_USE_TLS", "True").lower() == "true"
    )
    MAIL_USE_SSL = (
        os.getenv("MAIL_USE_SSL", "False").lower() == "true"
    )
    MAIL_TIMEOUT = _int_env("MAIL_TIMEOUT", 10)

    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "").strip()
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_FROM = os.getenv("MAIL_FROM", "").strip()
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").strip()

    # Frontend CORS
    CORS_ORIGINS = [
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173"
        ).split(",")
        if origin.strip()
    ]

    # Image uploads (local fallback when Cloudinary is not configured)
    UPLOAD_FOLDER = os.getenv(
        "UPLOAD_FOLDER",
        os.path.join(BASE_DIR, "uploads")
    )

    MAX_UPLOAD_MB = _int_env("MAX_UPLOAD_MB", 5)

    # Dashboard settings
    LOW_STOCK_THRESHOLD = _int_env(
        "LOW_STOCK_THRESHOLD",
        5
    )

    PRODUCT_CATEGORIES = PRODUCT_CATEGORIES


def validate_email_config(config):
    """Validate SMTP/email configuration without exposing credential values."""
    problems = []

    if not str(config.get("MAIL_SERVER") or "").strip():
        problems.append("MAIL_SERVER is missing")

    try:
        port = int(config.get("MAIL_PORT") or 0)
        if not (1 <= port <= 65535):
            problems.append("MAIL_PORT must be between 1 and 65535")
    except (TypeError, ValueError):
        problems.append("MAIL_PORT must be a valid integer")
        port = 0

    if not isinstance(config.get("MAIL_USE_TLS"), bool):
        problems.append("MAIL_USE_TLS must be a boolean")

    if not str(config.get("MAIL_USERNAME") or "").strip():
        problems.append("MAIL_USERNAME is missing")

    if not str(config.get("MAIL_PASSWORD") or "").strip():
        problems.append("MAIL_PASSWORD is missing")

    admin_email = str(config.get("ADMIN_EMAIL") or "").strip()
    if not admin_email or "@" not in admin_email:
        problems.append("ADMIN_EMAIL is missing or invalid")

    return (len(problems) == 0), problems


def validate_config(config):
    """Validate application configuration."""

    if config["APP_ENV"] == "development" or config["TESTING"]:
        return

    problems = []

    if config["SECRET_KEY"] == DEV_SECRET_PLACEHOLDER:
        problems.append("SECRET_KEY must be set")

    if config["JWT_SECRET_KEY"] == DEV_SECRET_PLACEHOLDER:
        problems.append("JWT_SECRET_KEY must be set")

    if (
        not config["ADMIN_USERNAME"]
        or not config["ADMIN_PASSWORD_HASH"]
    ):
        problems.append(
            "ADMIN_USERNAME and ADMIN_PASSWORD_HASH must be set"
        )

    if problems:
        raise RuntimeError(
            "Unsafe configuration: " + "; ".join(problems)
        )
