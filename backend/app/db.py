from pymongo import ASCENDING, MongoClient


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
    db.products.create_index([("name", ASCENDING)])
    db.products.create_index([("category", ASCENDING)])
