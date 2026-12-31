
import os
from email.utils import parseaddr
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
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_FALLBACK_MODELS = ("gemini-flash-latest",)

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


def _first_env(*names, default=""):
    for name in names:
        val = os.getenv(name)
        if val is not None and val.strip() != "":
            return val
    return default


def _port_env(*names, default=587):
    raw = _first_env(*names, default=str(default)).strip()
    try:
        return int(raw)
    except ValueError:
        return raw


def _bool_env(*names, default=False):
    for name in names:
        val = os.getenv(name)
        if val is not None and val.strip() != "":
            return val.strip().lower() == "true"
    return default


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
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL
    GEMINI_FALLBACK_MODELS = [
        m.strip()
        for m in os.getenv(
            "GEMINI_FALLBACK_MODELS",
            ",".join(DEFAULT_GEMINI_FALLBACK_MODELS),
        ).split(",")
        if m.strip()
    ]

    # Cloudinary image storage
    CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip() or _cld_url_cloud
    CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY", "").strip() or _cld_url_key
    CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "").strip() or _cld_url_secret
    CLOUDINARY_FOLDER = os.getenv("CLOUDINARY_FOLDER", "product-enquiry-ai").strip()

    # Email Notification (Gmail SMTP / Resend HTTPS API)
    EMAIL_PROVIDER = _first_env("EMAIL_PROVIDER", default="auto").strip().lower()

    MAIL_SERVER = _first_env(
        "MAIL_SERVER",
        "SMTP_HOST",
        default="smtp.gmail.com",
    ).strip()

    MAIL_PORT = _port_env("MAIL_PORT", "SMTP_PORT", default=587)

    MAIL_USE_TLS = _bool_env(
        "MAIL_USE_TLS",
        "SMTP_USE_TLS",
        default=(MAIL_PORT != 465),
    )
    MAIL_USE_SSL = _bool_env(
        "MAIL_USE_SSL",
        "SMTP_USE_SSL",
        default=(MAIL_PORT == 465),
    )
    MAIL_TIMEOUT = _int_env("MAIL_TIMEOUT", 10)

    MAIL_USERNAME = _first_env("MAIL_USERNAME", "SMTP_USERNAME").strip()
    MAIL_PASSWORD = _first_env("MAIL_PASSWORD", "SMTP_PASSWORD")
    MAIL_FROM = _first_env("MAIL_FROM", "MAIL_DEFAULT_SENDER").strip()
    ADMIN_EMAIL = _first_env("ADMIN_EMAIL").strip()

    RESEND_API_KEY = _first_env("RESEND_API_KEY").strip()
    _explicit_resend_from = _first_env("RESEND_FROM").strip()
    RESEND_FROM = _explicit_resend_from or (
        MAIL_FROM
        if MAIL_FROM
        and parseaddr(MAIL_FROM)[1].split("@")[-1].lower()
        not in {"gmail.com", "googlemail.com", "yahoo.com", "outlook.com", "hotmail.com", "live.com", "icloud.com"}
        else "PricePilot AI <onboarding@resend.dev>"
    )
    IS_RENDER = bool(os.getenv("RENDER") or os.getenv("RENDER_SERVICE_ID"))

    # Shopping Platform Partner / Affiliate API Credentials (never scraped)
    AMAZON_PAAPI_KEY = os.getenv("AMAZON_PAAPI_KEY", "").strip()
    AMAZON_PAAPI_SECRET = os.getenv("AMAZON_PAAPI_SECRET", "").strip()
    AMAZON_PARTNER_TAG = os.getenv("AMAZON_PARTNER_TAG", "").strip()
    AMAZON_PAAPI_HOST = os.getenv("AMAZON_PAAPI_HOST", "webservices.amazon.in").strip()
    AMAZON_PAAPI_REGION = os.getenv("AMAZON_PAAPI_REGION", "eu-west-1").strip()
    FLIPKART_AFFILIATE_ID = os.getenv("FLIPKART_AFFILIATE_ID", "").strip()
    FLIPKART_AFFILIATE_TOKEN = os.getenv("FLIPKART_AFFILIATE_TOKEN", "").strip()
    MEESHO_PARTNER_API_KEY = os.getenv("MEESHO_PARTNER_API_KEY", "").strip()
    MEESHO_PARTNER_API_URL = os.getenv("MEESHO_PARTNER_API_URL", "").strip()
    MYNTRA_PARTNER_API_KEY = os.getenv("MYNTRA_PARTNER_API_KEY", "").strip()
    MYNTRA_PARTNER_API_URL = os.getenv("MYNTRA_PARTNER_API_URL", "").strip()
    PLATFORM_API_TIMEOUT_SECONDS = max(1, _int_env("PLATFORM_API_TIMEOUT_SECONDS", 6))
    PLATFORM_API_MAX_RETRIES = max(0, _int_env("PLATFORM_API_MAX_RETRIES", 2))
    PLATFORM_CACHE_TTL_SECONDS = max(10, _int_env("PLATFORM_CACHE_TTL_SECONDS", 300))
    PLATFORM_PRICE_MAX_AGE_HOURS = max(1, _int_env("PLATFORM_PRICE_MAX_AGE_HOURS", 24))

    # Security & Rate Limiting
    RATE_LIMIT_ENABLED = _bool_env("RATE_LIMIT_ENABLED", default=True)
    PASSWORD_RESET_EXPIRES_MINUTES = _int_env("PASSWORD_RESET_EXPIRES_MINUTES", 30)
    PRICE_ALERT_INTERVAL_SECONDS = _int_env("PRICE_ALERT_INTERVAL_SECONDS", 300)
    ENABLE_BACKGROUND_SCHEDULER = _bool_env("ENABLE_BACKGROUND_SCHEDULER", default=False)

    # Frontend CORS
    CORS_ORIGINS = [
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173"
        ).split(",")
        if origin.strip()
    ]

    FRONTEND_URL = (
        os.getenv("FRONTEND_URL", "").strip().rstrip("/")
        or (CORS_ORIGINS[0] if CORS_ORIGINS else "http://localhost:5173")
    )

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


def _is_valid_email_addr(value):
    _, addr = parseaddr(str(value or "").strip())
    return bool(addr and "@" in addr and "." in addr.split("@", 1)[1])


def validate_smtp_config(config):
    """Validate SMTP configuration without exposing credential values."""
    problems = []

    server = str(config.get("MAIL_SERVER") or "").strip()
    if not server:
        problems.append("MAIL_SERVER / SMTP_HOST is missing")

    raw_port = config.get("MAIL_PORT")
    port = None
    if isinstance(raw_port, bool):
        problems.append("MAIL_PORT / SMTP_PORT must be a valid integer")
    else:
        try:
            port = int(str(raw_port).strip())
        except (TypeError, ValueError):
            problems.append("MAIL_PORT / SMTP_PORT must be a valid integer")

    if port is not None and not (1 <= port <= 65535):
        problems.append("MAIL_PORT / SMTP_PORT must be between 1 and 65535")

    if not isinstance(config.get("MAIL_USE_TLS"), bool):
        problems.append("MAIL_USE_TLS must be a boolean")

    username = str(config.get("MAIL_USERNAME") or "").strip()
    if not username:
        problems.append("MAIL_USERNAME / SMTP_USERNAME is missing")

    password = str(config.get("MAIL_PASSWORD") or "").strip()
    if not password:
        problems.append("MAIL_PASSWORD / SMTP_PASSWORD is missing")

    sender = str(config.get("MAIL_FROM") or username).strip()
    if sender and not _is_valid_email_addr(sender):
        problems.append("Sender address (MAIL_FROM / MAIL_DEFAULT_SENDER) is invalid")

    admin_email = str(config.get("ADMIN_EMAIL") or "").strip()
    if not _is_valid_email_addr(admin_email):
        problems.append("ADMIN_EMAIL is missing or invalid")

    return (len(problems) == 0), problems


def get_email_warnings(config):
    """Return non-blocking configuration warnings (e.g. non-16-char Gmail password)."""
    warnings = []
    server = str(config.get("MAIL_SERVER") or "").strip().lower()
    password = str(config.get("MAIL_PASSWORD") or "").strip()
    if "gmail.com" in server and password:
        condensed = password.replace(" ", "")
        if len(condensed) != 16 or not condensed.isalnum():
            warnings.append(
                "MAIL_PASSWORD / SMTP_PASSWORD does not look like a 16-character Gmail App Password."
            )
    return warnings


def select_effective_email_provider(config):
    """Select the primary email provider ('resend' or 'smtp') for the current environment."""
    configured_mode = str(config.get("EMAIL_PROVIDER") or "auto").strip().lower()
    if configured_mode in ("resend", "smtp"):
        return configured_mode

    has_resend = bool(str(config.get("RESEND_API_KEY") or "").strip())
    smtp_ok, _ = validate_smtp_config(config)
    is_render = bool(config.get("IS_RENDER"))

    if has_resend and (is_render or not smtp_ok):
        return "resend"
    if smtp_ok:
        return "smtp"
    if has_resend:
        return "resend"
    return "smtp"


def validate_email_config(config):
    """Validate email delivery configuration (SMTP and/or Resend API)."""
    provider = str(config.get("EMAIL_PROVIDER") or "auto").strip().lower()
    has_resend = bool(str(config.get("RESEND_API_KEY") or "").strip())
    smtp_ok, smtp_problems = validate_smtp_config(config)

    if provider == "resend":
        problems = []
        if not has_resend:
            problems.append("RESEND_API_KEY is missing")
        admin_email = str(config.get("ADMIN_EMAIL") or "").strip()
        if not _is_valid_email_addr(admin_email):
            problems.append("ADMIN_EMAIL is missing or invalid")
        resend_from = str(config.get("RESEND_FROM") or config.get("MAIL_FROM") or "").strip()
        if resend_from and not _is_valid_email_addr(resend_from):
            problems.append("RESEND_FROM / MAIL_DEFAULT_SENDER is invalid")
        return (len(problems) == 0), problems

    if smtp_ok:
        return True, []

    if provider == "auto" and has_resend:
        admin_email = str(config.get("ADMIN_EMAIL") or "").strip()
        if _is_valid_email_addr(admin_email):
            return True, []

    return False, smtp_problems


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
