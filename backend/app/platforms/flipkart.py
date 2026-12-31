from datetime import datetime, timezone

from .base import PlatformAdapter

FLIPKART_SEARCH_URL = "https://affiliate-api.flipkart.net/affiliate/1.0/search.json"


class FlipkartAdapter(PlatformAdapter):
    slug = "flipkart"
    display_name = "Flipkart"
    base_search_url = "https://www.flipkart.com/search?q="
    brand_color = "#2874F0"
    supports_live_api = True
    api_name = "Flipkart Affiliate API"

    def check_credentials(self, config):
        keys = ["FLIPKART_AFFILIATE_ID", "FLIPKART_AFFILIATE_TOKEN"]
        missing = [k for k in keys if not str(config.get(k) or "").strip()]
        return len(missing) == 0, missing

    def _fetch_live_offer(self, product_doc, config):
        query = self._query_text(product_doc)
        if not query:
            return None

        headers = {
            "Fk-Affiliate-Id": str(config.get("FLIPKART_AFFILIATE_ID") or "").strip(),
            "Fk-Affiliate-Token": str(config.get("FLIPKART_AFFILIATE_TOKEN") or "").strip(),
        }
        params = {"query": query, "resultCount": 1}

        resp = self._request_with_retry("GET", FLIPKART_SEARCH_URL, config, headers=headers, params=params)
        if not resp.ok:
            return None

        body = resp.json() or {}
        products = body.get("products") or []
        if not products:
            return None

        first = products[0]
        base_info = first.get("productBaseInfoV1") or {}
        price_obj = base_info.get("flipkartSpecialPrice") or base_info.get("flipkartSellingPrice") or {}
        amount = price_obj.get("amount")
        if amount is None:
            return None

        shipping_info = first.get("productShippingInfoV1") or {}
        ship_amount = (shipping_info.get("shippingCharges") or {}).get("amount")
        delivery_charge = float(ship_amount) if ship_amount is not None else 0.0
        in_stock = bool(base_info.get("inStock", True))

        return {
            "price": float(amount),
            "delivery_charge": delivery_charge,
            "delivery_estimated": ship_amount is None,
            "availability": "In stock" if in_stock else "Out of stock",
            "product_url": base_info.get("productUrl") or self.search_url(product_doc),
            "variant_key": str(product_doc.get("default_variant") or "Standard"),
            "source": "flipkart_affiliate_api",
            "last_updated": datetime.now(timezone.utc),
        }

    def _build_demo_offer(self, product_doc, fallback_reason="credentials_missing"):
        return self._deterministic_demo_offer(
            product_doc,
            offset_pct=-0.03,
            delivery_charge=40.0,
            fallback_reason=fallback_reason,
        )
