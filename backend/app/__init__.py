
import logging

from flask import Flask, jsonify
from flask_cors import CORS

from .auth import bp as auth_bp
from .config import Config, validate_config, validate_email_config
from .db import init_db
from .products import bp as products_bp
from .enquiries import bp as enquiries_bp
from .ai_assistant import bp as ai_bp
from .notifications import bp as notifications_bp
from .users import bp as users_bp
from .comparison import bp as comparison_bp
from .wishlist_alerts import bp as wishlist_alerts_bp, start_price_alert_scheduler
from .admin_extra import bp as admin_extra_bp


def create_app(config_class=Config, mongo_client=None):
    """Application factory: builds and configures the Flask app."""
    app = Flask(__name__)

    app.config.from_object(config_class)
    validate_config(app.config)

    if not app.config.get("TESTING"):
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        )
        email_ok, email_problems = validate_email_config(app.config)
        if not email_ok:
            app.logger.warning(
                "Email notifications are not fully configured: %s",
                "; ".join(email_problems),
            )

    # Request body limit
    app.config["MAX_CONTENT_LENGTH"] = (
        app.config["MAX_UPLOAD_MB"] * 1024 * 1024 + 64 * 1024
    )

    # Enable CORS
    cors_origins = app.config["CORS_ORIGINS"]
    CORS(
        app,
        resources={
            r"/api/*": {"origins": cors_origins},
            r"/uploads/*": {"origins": cors_origins},
        },
    )

    # Initialize MongoDB
    init_db(app, client=mongo_client)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(enquiries_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(comparison_bp)
    app.register_blueprint(wishlist_alerts_bp)
    app.register_blueprint(admin_extra_bp)

    # Optional scheduled price alert monitor
    start_price_alert_scheduler(app)

    # Security response headers
    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        return response

    # Root & health checks
    @app.route("/", methods=["GET"])
    def root_status():
        return jsonify({
            "status": "ok",
            "service": "pricepilot-ai",
            "health": "/api/health",
        }), 200

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "ok",
            "service": "pricepilot-ai"
        }), 200

    # Error handlers
    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"error": "Not found."}), 404

    @app.errorhandler(405)
    def method_not_allowed(_):
        return jsonify({"error": "Method not allowed."}), 405

    @app.errorhandler(413)
    def too_large(_):
        mb = app.config["MAX_UPLOAD_MB"]
        return jsonify({
            "error": f"Request too large. Images must be {mb} MB or smaller."
        }), 413

    @app.errorhandler(500)
    def server_error(_):
        return jsonify({
            "error": "Internal server error."
        }), 500

    return app
