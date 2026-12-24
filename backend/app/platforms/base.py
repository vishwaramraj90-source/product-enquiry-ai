import hashlib
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from urllib.parse import quote_plus


class PlatformAdapter(ABC):
    """Base adapter for official/partner shopping platform integrations (never scrapes)."""

    slug = ""
    display_name = ""
    base_search_url = ""
    brand_color = "#7C3AED"
    cache_ttl_seconds = 300

    def __init__(self):
        self._cache = {}

    @abstractmethod
    def check_credentials(self, config):
        """Return (configured: bool, missing_keys: list[str])."""

    def search_url(self, product_doc):
        query = product_doc.get("model_number") or product_doc.get("name", "")
        return f"{self.base_search_url}{quote_plus(str(query).strip())}"

    def _deterministic_demo_offer(self, product_doc, offset_pct, delivery_charge):
        """Generate a clearly-labeled deterministic demo catalog offer when partner API keys are absent."""
        base_price = float(product_doc.get("price") or 0)
        seed = f"{self.slug}:{product_doc.get('_id', product_doc.get('name', ''))}"
        digest = int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:6], 16)
        jitter = ((digest % 7) - 3) * 0.008  # +/- 2.4% deterministic variance
        price = round(max(1.0, base_price * (1.0 + offset_pct + jitter)), 2)
        delivery = float(delivery_charge) if price < 499 else 0.0
        now = datetime.now(timezone.utc)
        return {
            "merchant_slug": self.slug,
            "merchant_name": self.display_name,
            "price": price,
            "delivery_charge": delivery,
            "total_price": round(price + delivery, 2),
            "availability": "In stock" if product_doc.get("stock", 1) > 0 else "Out of stock",
            "product_url": self.search_url(product_doc),
            "variant_key": str(product_doc.get("default_variant") or "Standard"),
            "is_demo": True,
            "source": "demo_adapter",
            "last_updated": now,
        }

    def get_offer(self, product_doc, config):
        """Return cached or freshly fetched offer (live partner API if configured, else clearly labeled demo)."""
        cache_key = f"{self.slug}:{product_doc.get('_id')}:{product_doc.get('price')}"
        cached = self._cache.get(cache_key)
        if cached and (time.monotonic() - cached["ts"]) < self.cache_ttl_seconds:
            return dict(cached["data"])

        configured, _ = self.check_credentials(config)
        if configured:
            offer = self._fetch_live_offer(product_doc, config)
        else:
            offer = self._build_demo_offer(product_doc)

        if offer:
            self._cache[cache_key] = {"ts": time.monotonic(), "data": dict(offer)}
        return offer

    def _fetch_live_offer(self, product_doc, config):
        """Override when official partner API endpoints are activated."""
        return self._build_demo_offer(product_doc)

    @abstractmethod
    def _build_demo_offer(self, product_doc):
        """Return a clearly labeled demo offer when official API credentials are absent."""
