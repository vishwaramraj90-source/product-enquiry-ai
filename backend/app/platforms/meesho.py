from datetime import datetime, timezone

from .base import PlatformAdapter


class MeeshoAdapter(PlatformAdapter):
    slug = "meesho"
    display_name = "Meesho"
    base_search_url = "https://www.meesho.com/search?q="
    brand_color = "#F43397"
    supports_live_api = False
    requires_partner_endpoint = True
    api_name = "Meesho Partner API"

    def check_credentials(self, config):
        keys = ["MEESHO_PARTNER_API_KEY"]
        missing = [k for k in keys if not str(config.get(k) or "").strip()]
        return len(missing) == 0, missing

    def has_live_endpoint(self, config):
        url = str(config.get("MEESHO_PARTNER_API_URL") or "").strip()
        return url.startswith("https://") or url.startswith("http://")

    def _fetch_live_offer(self, product_doc, config):
        endpoint = str(config.get("MEESHO_PARTNER_API_URL") or "").strip()
        api_key = str(config.get("MEESHO_PARTNER_API_KEY") or "").strip()
        query = self._query_text(product_doc)
        if not endpoint or not api_key or not query:
            return None

        resp = self._request_with_retry(
            "GET",
            endpoint,
            config,
            headers={"Authorization": f"Bearer {api_key}"},
            params={"q": query, "sku": product_doc.get("model_number") or ""},
        )
        if not resp.ok:
            return None

        body = resp.json() or {}
        item = (body.get("offers") or [body])[0] if isinstance(body, dict) else None
        if not isinstance(item, dict) or item.get("price") is None:
            return None

        return {
            "price": float(item["price"]),
            "delivery_charge": float(item.get("delivery_charge", 0.0) or 0.0),
            "availability": item.get("availability", "In stock"),
            "product_url": item.get("product_url") or self.search_url(product_doc),
            "variant_key": item.get("variant_key") or str(product_doc.get("default_variant") or "Standard"),
            "source": "meesho_partner_api",
            "last_updated": datetime.now(timezone.utc),
        }

    def _build_demo_offer(self, product_doc, fallback_reason="credentials_missing"):
        # Meesho focuses on Fashion, Beauty, Home & Kitchen, and everyday accessories
        return self._deterministic_demo_offer(
            product_doc,
            offset_pct=-0.05,
            delivery_charge=0.0,
            fallback_reason=fallback_reason,
        )
