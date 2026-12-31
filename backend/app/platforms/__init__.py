from datetime import datetime, timezone

from .amazon import AmazonAdapter
from .base import DEMO_SOURCE_LABEL, OFFICIAL_API_SOURCE_LABEL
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


def clear_adapter_caches(platform_slug=None):
    """Clear cached offers for one or all marketplace adapters."""
    if platform_slug:
        adapter = ADAPTERS.get(str(platform_slug).strip().lower())
        if adapter:
            adapter.clear_cache()
        return
    for adapter in ADAPTERS.values():
        adapter.clear_cache()


def get_platform_statuses(db, config):
    """Return status, credential readiness (without exposing secrets), categories, and offer counts."""
    ensure_default_merchants(db)
    merchants = list(db.merchants.find({}).sort("name", 1))
    offer_counts = {
        row["_id"]: row["count"]
        for row in db.product_offers.aggregate([
            {"$group": {"_id": "$merchant_slug", "count": {"$sum": 1}}}
        ])
    }
    cache_ttl = max(10, int(config.get("PLATFORM_CACHE_TTL_SECONDS", 300)))
    result = []
    for m in merchants:
        slug = m["slug"]
        adapter = ADAPTERS.get(slug)
        configured, missing = adapter.check_credentials(config) if adapter else (False, ["Custom adapter"])
        has_endpoint = adapter.has_live_endpoint(config) if adapter else False
        live_ready = configured and has_endpoint

        if live_ready:
            api_status = "official_api"
            mode = "official_api"
            source_label = OFFICIAL_API_SOURCE_LABEL
        elif configured and not has_endpoint:
            api_status = "partner_endpoint_required"
            mode = "demo_adapter"
            source_label = DEMO_SOURCE_LABEL
        else:
            api_status = "credentials_missing"
            mode = "demo_adapter"
            source_label = DEMO_SOURCE_LABEL

        result.append({
            "slug": slug,
            "name": m["name"],
            "brand_color": m.get("brand_color", "#7C3AED"),
            "is_enabled": bool(m.get("is_enabled", True)),
            "categories": list(m.get("categories", [])),
            "categories_customized": bool(m.get("categories_customized", False)),
            "credentials_configured": configured,
            "has_live_endpoint": has_endpoint,
            "api_name": adapter.api_name if adapter else "Custom API",
            "api_status": api_status,
            "missing_credentials": missing,
            "mode": mode,
            "source_label": source_label,
            "cache_ttl_seconds": cache_ttl,
            "offer_count": offer_counts.get(slug, 0),
            "last_synced_at": m.get("last_synced_at").isoformat() if m.get("last_synced_at") else None,
        })
    return result


def sync_offers_for_product(db, product_doc, config, only_missing=True, platform_slug=None):
    """Populate/refresh platform offers for a product using configured adapters (Demo Estimate if keys absent)."""
    ensure_default_merchants(db)
    pid = str(product_doc["_id"])
    category = str(product_doc.get("category") or "Other").strip()
    category_lower = category.casefold()
    enabled_merchants = {
        m["slug"]: m
        for m in db.merchants.find({"is_enabled": True})
    }

    target_slug = str(platform_slug).strip().lower() if platform_slug else None
    variant_key = str(product_doc.get("default_variant") or "Standard").strip() or "Standard"
    existing_by_slug = {
        doc["merchant_slug"]: doc
        for doc in db.product_offers.find({
            "product_id": pid,
            "variant_key": variant_key,
        })
    }

    synced = []
    for meta in DEFAULT_PLATFORMS:
        slug = meta["slug"]
        if target_slug and slug != target_slug:
            continue
        if slug not in enabled_merchants:
            continue
        merchant_doc = enabled_merchants[slug]
        allowed_cats = {
            str(c).strip().casefold()
            for c in merchant_doc.get("categories", meta["categories"])
        }
        categories_customized = bool(merchant_doc.get("categories_customized", False))
        if category_lower not in allowed_cats:
            # By default Amazon & Flipkart cover custom categories unless an admin explicitly customized them.
            if categories_customized or slug not in ("amazon", "flipkart"):
                continue

        adapter = ADAPTERS.get(slug)
        if not adapter:
            continue

        existing = existing_by_slug.get(slug)
        if existing and only_missing:
            synced.append(existing)
            continue
        if existing and not existing.get("is_demo", False):
            # Never overwrite verified admin/official offers with demo estimates.
            if existing.get("source") == "admin_verified":
                synced.append(existing)
                continue

        offer = adapter.get_offer(product_doc, config)
        if not offer:
            continue
        if existing and not existing.get("is_demo", False) and offer.get("is_demo", False):
            # Preserve previously stored live API offer if the new live call fell back to Demo Estimate.
            synced.append(existing)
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
