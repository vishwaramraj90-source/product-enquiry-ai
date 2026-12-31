import hmac
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.security import check_password_hash

from .db import get_db
from .security import rate_limit

bp = Blueprint("auth", __name__, url_prefix="/api/admin")

ADMIN_SUBJECT = "admin"


def _error(message, status):
    return jsonify({"error": message}), status


def create_access_token(username):
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=current_app.config["JWT_EXPIRES_HOURS"])
    payload = {
        "sub": ADMIN_SUBJECT,
        "username": username,
        "role": "admin",
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": expires,
    }
    token = jwt.encode(payload, current_app.config["JWT_SECRET_KEY"], algorithm=current_app.config["JWT_ALGORITHM"])
    return token, payload


def _decode_token(token):
    return jwt.decode(
        token,
        current_app.config["JWT_SECRET_KEY"],
        algorithms=[current_app.config["JWT_ALGORITHM"]],
        options={"require": ["exp", "sub", "jti"]},
    )


def create_user_token(user):
    """Issue a JWT access token for a registered PricePilot AI shopper."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=current_app.config["JWT_EXPIRES_HOURS"])
    payload = {
        "sub": user["user_id"],
        "user_id": user["user_id"],
        "email": user["email"],
        "name": user["name"],
        "role": user.get("role", "user"),
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": expires,
    }
    token = jwt.encode(
        payload,
        current_app.config["JWT_SECRET_KEY"],
        algorithm=current_app.config["JWT_ALGORITHM"],
    )
    return token, payload


def user_required(view):
    """Protect user routes. Accepts valid authenticated shopper or admin tokens."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return _error("Authentication required.", 401)
        token = header[len("Bearer "):].strip()
        try:
            claims = _decode_token(token)
        except jwt.ExpiredSignatureError:
            return _error("Session expired. Please log in again.", 401)
        except jwt.InvalidTokenError:
            return _error("Invalid token.", 401)

        if claims.get("role") not in ("user", "admin"):
            return _error("User access required.", 403)
        if get_db().revoked_tokens.find_one({"jti": claims["jti"]}):
            return _error("Session has been logged out.", 401)

        if claims.get("role") == "user":
            user_doc = get_db().users.find_one({"user_id": claims.get("user_id")})
            if not user_doc or user_doc.get("status", "active") != "active":
                return _error("Account is inactive or unavailable.", 401)
            reset_after = user_doc.get("password_reset_at_ts")
            token_iat = claims.get("iat")
            if reset_after is not None and (token_iat is None or float(token_iat) < float(reset_after)):
                return _error("Session expired due to password reset. Please log in again.", 401)
            g.current_user = user_doc

        g.user_claims = claims
        return view(*args, **kwargs)

    return wrapper


def admin_required(view):
    """Protects an admin API. Checks signature, expiry, role, and whether the token was logged out."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return _error("Authentication required.", 401)
        token = header[len("Bearer "):].strip()
        try:
            claims = _decode_token(token)
        except jwt.ExpiredSignatureError:
            return _error("Session expired. Please log in again.", 401)
        except jwt.InvalidTokenError:
            return _error("Invalid token.", 401)

        if claims.get("role") != "admin" or claims.get("sub") != ADMIN_SUBJECT:
            return _error("Admin access required.", 403)
        if get_db().revoked_tokens.find_one({"jti": claims["jti"]}):
            return _error("Session has been logged out.", 401)

        g.admin_claims = claims
        return view(*args, **kwargs)

    return wrapper


@bp.route("/login", methods=["POST"])
@rate_limit("admin-login", limit=10, window_seconds=60)
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    configured_user = current_app.config["ADMIN_USERNAME"]
    configured_hash = current_app.config["ADMIN_PASSWORD_HASH"]

    # Same generic message for every failure, so attackers cannot tell which part was wrong.
    if not configured_user or not configured_hash or not username or not password:
        return _error("Invalid username or password.", 401)

    user_ok = hmac.compare_digest(username.encode(), configured_user.encode())
    pass_ok = check_password_hash(configured_hash, password)
    if not (user_ok and pass_ok):
        return _error("Invalid username or password.", 401)

    token, payload = create_access_token(username)
    return jsonify({
        "access_token": token,
        "token_type": "Bearer",
        "expires_at": payload["exp"].isoformat(),
        "username": username,
    }), 200


@bp.route("/logout", methods=["POST"])
@admin_required
def logout():
    claims = g.admin_claims
    get_db().revoked_tokens.update_one(
        {"jti": claims["jti"]},
        {"$set": {"jti": claims["jti"], "expires_at": datetime.fromtimestamp(claims["exp"], tz=timezone.utc)}},
        upsert=True,
    )
    return jsonify({"message": "Logged out."}), 200


@bp.route("/me", methods=["GET"])
@admin_required
def me():
    return jsonify({"username": g.admin_claims.get("username"), "role": "admin"}), 200
