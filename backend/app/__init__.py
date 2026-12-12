
from flask import Flask, jsonify
from flask_cors import CORS

from .auth import bp as auth_bp
from .config import Config, validate_config
from .db import init_db
from .products import bp as products_bp
from .enquiries import bp as enquiries_bp
from .ai_assistant import bp as ai_bp


def create_app(config_class=Config, mongo_client=None):
    """Application factory: builds and configures the Flask app."""
    app = Flask(__name__)

    app.config.from_object(config_class)
    validate_config(app.config)

    # Request body limit
    app.config["MAX_CONTENT_LENGTH"] = (
        app.config["MAX_UPLOAD_MB"] * 1024 * 1024 + 64 * 1024
    )

    # Enable CORS
    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["CORS_ORIGINS"]
            }
        },
    )

    CORS(
        app,
        resources={
            r"/uploads/*": {
                "origins": app.config["CORS_ORIGINS"]
            }
        },
    )

    # Initialize MongoDB
    init_db(app, client=mongo_client)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(enquiries_bp)
    app.register_blueprint(ai_bp)

    # Health check
    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "ok",
            "service": "product-enquiry-ai"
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
