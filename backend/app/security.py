import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from functools import wraps
from threading import Lock

from flask import current_app, jsonify, request

_BUCKETS = defaultdict(deque)
_LOCK = Lock()


def reset_rate_limits():
    """Clear in-memory rate limit buckets (useful in tests)."""
    with _LOCK:
        _BUCKETS.clear()


def _client_key(scope):
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    ip = forwarded or request.remote_addr or "local"
    return f"{scope}:{ip}"


def rate_limit(scope, limit=30, window_seconds=60):
    """Lightweight sliding-window rate limiter decorator."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if current_app.config.get("TESTING") and not current_app.config.get("ENFORCE_RATE_LIMIT_IN_TESTS"):
                return view(*args, **kwargs)
            if not current_app.config.get("RATE_LIMIT_ENABLED", True):
                return view(*args, **kwargs)

            now = time.monotonic()
            key = _client_key(scope)
            with _LOCK:
                bucket = _BUCKETS[key]
                cutoff = now - window_seconds
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()
                if len(bucket) >= limit:
                    return jsonify({
                        "error": "Too many requests. Please wait a moment and try again."
                    }), 429
                bucket.append(now)
            return view(*args, **kwargs)

        return wrapper

    return decorator


def log_admin_activity(db, *, actor, action, target_type, target_id=None, details=None):
    """Persist an admin audit log entry without storing secrets."""
    try:
        db.admin_activity_logs.insert_one({
            "actor": str(actor or "admin"),
            "action": str(action),
            "target_type": str(target_type),
            "target_id": str(target_id) if target_id else None,
            "details": str(details or "")[:400],
            "created_at": datetime.now(timezone.utc),
        })
    except Exception:
        # Activity logging must never break primary mutations.
        pass
