from datetime import datetime, timezone

from .amazon import AmazonAdapter
from .flipkart import FlipkartAdapter
from .meesho import MeeshoAdapter
from .myntra import MyntraAdapter

ADAPTERS = {
    "amazon": AmazonAdapter(),
    "flipkart": FlipkartAdapter(),
    "meesho": MeeshoAdapter(),
    "myntra": MyntraAdapter(),
}

DEFAULT_PLATFORMS = [
    {
        "slug": "amazon",
        "name": "Amazon",
        "brand_color": "#FF9900",
        "is_enabled": True,
        "categories": ["Electronics", "Home & Kitchen", "Books", "Sports", "Fashion", "Beauty", "Other"],
    },
    {
        "slug": "flipkart",
        "name": "Flipkart",
        "brand_color": "#2874F0",
        "is_enabled": True,
        "categories": ["Electronics", "Home & Kitchen", "Fashion", "Beauty", "Sports", "Books", "Other"],
    },
    {
        "slug": "meesho",
        "name": "Meesho",
        "brand_color": "#F43397",
        "is_enabled": True,
        "categories": ["Fashion", "Beauty", "Home & Kitchen", "Other"],
    },
    {
        "slug": "myntra",
        "name": "Myntra",
        "brand_color": "#FF3F6C",
        "is_enabled": True,
        "categories": ["Fashion", "Beauty", "Sports"],
    },
]


def ensure_default_merchants(db):
    """Ensure the 4 core platform records exist in MongoDB without overwriting admin overrides."""
    now = datetime.now(timezone.utc)
    for item in DEFAULT_PLATFORMS:
        db.merchants.update_one(
            {"slug": item["slug"]},
            {
                "$setOnInsert": {
                    **item,
                    "created_at": now,
                    "updated_at": now,
                }
            },
            upsert=True,
        )


def get_platform_statuses(db, config):
    """Return status, credential readiness (without exposing secrets), and offer counts."""
    ensure_default_merchants(db)
    merchants = list(db.merchants.find({}).sort("name", 1))
    result = []
    for m in merchants:
        slug = m["slug"]
        adapter = ADAPTERS.get(slug)
        configured, missing = adapter.check_credentials(config) if adapter else (False, ["Custom adapter"])
        offer_count = db.product_offers.count_documents({"merchant_slug": slug})
        result.append({
            "slug": slug,
            "name": m["name"],
            "brand_color": m.get("brand_color", "#7C3AED"),
            "is_enabled": bool(m.get("is_enabled", True)),
            "credentials_configured": configured,
            "missing_credentials": missing,
            "mode": "official_api" if configured else "demo_adapter",
            "offer_count": offer_count,
            "last_synced_at": m.get("last_synced_at").isoformat() if m.get("last_synced_at") else None,
        })
    return result


def sync_offers_for_product(db, product_doc, config, only_missing=True):
    """Populate/refresh platform offers for a product using configured adapters (demo labeled if keys absent)."""
    ensure_default_merchants(db)
    pid = str(product_doc["_id"])
    category = product_doc.get("category", "Other")
    enabled_merchants = {
        m["slug"]: m
        for m in db.merchants.find({"is_enabled": True})
    }

    synced = []
    for meta in DEFAULT_PLATFORMS:
        slug = meta["slug"]
        if slug not in enabled_merchants:
            continue
        if category not in enabled_merchants[slug].get("categories", meta["categories"]):
            # Still ensure at least Amazon & Flipkart cover all categories
            if slug not in ("amazon", "flipkart"):
                continue

        adapter = ADAPTERS.get(slug)
        if not adapter:
            continue

        variant_key = str(product_doc.get("default_variant") or "Standard")
        existing = db.product_offers.find_one({
            "product_id": pid,
            "merchant_slug": slug,
            "variant_key": variant_key,
        })
        if existing and only_missing:
            synced.append(existing)
            continue
        if existing and not existing.get("is_demo", False):
            # Never overwrite verified admin/official offers with demo estimates.
            synced.append(existing)
            continue

        offer = adapter.get_offer(product_doc, config)
        if not offer:
            continue
        offer["product_id"] = pid
        db.product_offers.update_one(
            {
                "product_id": pid,
                "merchant_slug": slug,
                "variant_key": offer["variant_key"],
            },
            {"$set": offer},
            upsert=True,
        )
        synced.append(offer)
    return synced
