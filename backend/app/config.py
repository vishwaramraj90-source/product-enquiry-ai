
import os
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

    # Email Notification (Gmail SMTP)
    MAIL_SERVER = os.getenv(
        "MAIL_SERVER",
        "smtp.gmail.com"
    )

    MAIL_PORT = _int_env("MAIL_PORT", 587)

    MAIL_USE_TLS = (
        os.getenv("MAIL_USE_TLS", "True").lower() == "true"
    )

    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")

    # Frontend CORS
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173"
        ).split(",")
    ]

    # Image uploads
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
