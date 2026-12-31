from pymongo import ASCENDING, DESCENDING, MongoClient


def init_db(app, client=None):
    """Attach the MongoDB database to the app. Pass `client` in tests to use an in-memory stub."""
    if client is None:
        if not app.config["MONGO_URI"]:
            raise RuntimeError("MONGO_URI is not set. Copy .env.example to backend/.env and fill it in.")
        client = MongoClient(app.config["MONGO_URI"], serverSelectionTimeoutMS=5000)

    db = client[app.config["MONGO_DB_NAME"]]
    _ensure_indexes(db)
    app.extensions["db"] = db
    return db


def get_db():
    from flask import current_app
    return current_app.extensions["db"]


def _ensure_indexes(db):
    # Revoked JWT ids are removed automatically after their token would have expired.
    db.revoked_tokens.create_index([("jti", ASCENDING)], unique=True)
    db.revoked_tokens.create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

    # Core products & enquiries
    db.products.create_index([("name", ASCENDING)])
    db.products.create_index([("category", ASCENDING)])
    db.products.create_index([("brand", ASCENDING)])
    db.products.create_index([("model_number", ASCENDING)])
    db.enquiries.create_index([("email", ASCENDING), ("created_at", DESCENDING)])

    # Persistent notifications
    db.notifications.create_index([("notification_id", ASCENDING)], unique=True)
    db.notifications.create_index([("recipient", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)])
    db.notifications.create_index([("dedupe_key", ASCENDING)], unique=True, sparse=True)

    # PricePilot AI collections
    db.users.create_index([("user_id", ASCENDING)], unique=True)
    db.users.create_index([("email", ASCENDING)], unique=True)
    db.password_resets.create_index([("token_hash", ASCENDING)], unique=True)
    db.password_resets.create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
    db.password_resets.create_index([("user_id", ASCENDING), ("used", ASCENDING)])
    db.categories.create_index([("slug", ASCENDING)], unique=True)
    db.merchants.create_index([("slug", ASCENDING)], unique=True)
    db.product_offers.create_index(
        [("product_id", ASCENDING), ("merchant_slug", ASCENDING), ("variant_key", ASCENDING)],
        unique=True,
    )
    db.product_offers.create_index([("product_id", ASCENDING), ("total_price", ASCENDING)])
    db.price_history.create_index([("product_id", ASCENDING), ("recorded_at", ASCENDING)])
    db.wishlists.create_index([("user_id", ASCENDING), ("product_id", ASCENDING)], unique=True)
    db.price_alerts.create_index([("user_id", ASCENDING), ("product_id", ASCENDING)])
    db.price_alerts.create_index([("user_id", ASCENDING), ("product_id", ASCENDING), ("status", ASCENDING)])
    db.price_alerts.create_index([("status", ASCENDING), ("product_id", ASCENDING)])
    db.recently_viewed.create_index([("user_id", ASCENDING), ("product_id", ASCENDING)], unique=True)
    db.recently_viewed.create_index([("user_id", ASCENDING), ("viewed_at", DESCENDING)])
    db.ai_conversations.create_index([("session_id", ASCENDING), ("created_at", ASCENDING)])
    db.admin_activity_logs.create_index([("created_at", DESCENDING)])
    db.system_settings.create_index([("key", ASCENDING)], unique=True)
