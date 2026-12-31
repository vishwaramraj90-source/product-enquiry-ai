import re
from datetime import datetime, timezone
from urllib.parse import quote_plus

from .base import PlatformAdapter


class MyntraAdapter(PlatformAdapter):
    slug = "myntra"
    display_name = "Myntra"
    base_search_url = "https://www.myntra.com/"
    brand_color = "#FF3F6C"
    supports_live_api = False
    requires_partner_endpoint = True
    api_name = "Myntra Partner API"

    def search_url(self, product_doc):
        query = str(product_doc.get("model_number") or product_doc.get("name", "")).strip()
        slug_path = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")
        if not slug_path:
            return self.base_search_url
        return f"{self.base_search_url}{slug_path}?rawQuery={quote_plus(query)}"

    def check_credentials(self, config):
        keys = ["MYNTRA_PARTNER_API_KEY"]
        missing = [k for k in keys if not str(config.get(k) or "").strip()]
        return len(missing) == 0, missing

    def has_live_endpoint(self, config):
        url = str(config.get("MYNTRA_PARTNER_API_URL") or "").strip()
        return url.startswith("https://") or url.startswith("http://")

    def _fetch_live_offer(self, product_doc, config):
        endpoint = str(config.get("MYNTRA_PARTNER_API_URL") or "").strip()
        api_key = str(config.get("MYNTRA_PARTNER_API_KEY") or "").strip()
        query = self._query_text(product_doc)
        if not endpoint or not api_key or not query:
            return None

        resp = self._request_with_retry(
            "GET",
            endpoint,
            config,
            headers={"Authorization": f"Bearer {api_key}"},
            params={"q": query, "style_id": product_doc.get("model_number") or ""},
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
            "source": "myntra_partner_api",
            "last_updated": datetime.now(timezone.utc),
        }

    def _build_demo_offer(self, product_doc, fallback_reason="credentials_missing"):
        return self._deterministic_demo_offer(
            product_doc,
            offset_pct=0.02,
            delivery_charge=49.0,
            fallback_reason=fallback_reason,
        )
