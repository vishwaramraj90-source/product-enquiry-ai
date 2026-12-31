from datetime import datetime, timezone

from ..ai_modules.matching import evaluate_offer_match
from .base import PlatformAdapter

FLIPKART_SEARCH_URL = "https://affiliate-api.flipkart.net/affiliate/1.0/search.json"


def _parse_flipkart_candidate(item, product_doc):
    base_info = item.get("productBaseInfoV1") or {}
    price_obj = base_info.get("flipkartSpecialPrice") or base_info.get("flipkartSellingPrice") or {}
    amount = price_obj.get("amount")
    if amount is None:
        return None

    shipping_info = item.get("productShippingInfoV1") or {}
    ship_amount = (shipping_info.get("shippingCharges") or {}).get("amount")
    delivery_charge = float(ship_amount) if ship_amount is not None else 0.0
    in_stock = bool(base_info.get("inStock", True))

    attrs = base_info.get("attributes") or {}
    title = str(base_info.get("title") or "").strip()
    brand = str(base_info.get("productBrand") or "").strip()
    sku = str(base_info.get("productId") or "").strip()
    color = str(attrs.get("color") or "").strip()
    size = str(attrs.get("size") or attrs.get("storage") or "").strip()
    product_url = str(base_info.get("productUrl") or "").strip()

    candidate = {
        "price": float(amount),
        "delivery_charge": delivery_charge,
        "delivery_estimated": ship_amount is None,
        "availability": "In stock" if in_stock else "Out of stock",
        "product_url": product_url,
        "variant_key": str(product_doc.get("default_variant") or "Standard"),
        "source": "flipkart_affiliate_api",
        "last_updated": datetime.now(timezone.utc),
    }
    if title:
        candidate["matched_title"] = title
    if brand:
        candidate["brand"] = brand
    if sku:
        candidate["sku"] = sku
    if color:
        candidate["color"] = color
    if size:
        candidate["size"] = size
    return candidate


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
        params = {"query": query, "resultCount": 5}

        resp = self._request_with_retry("GET", FLIPKART_SEARCH_URL, config, headers=headers, params=params)
        if not resp.ok:
            return None

        body = resp.json() or {}
        products = body.get("products") or []
        if not products:
            return None

        candidates = [c for c in (_parse_flipkart_candidate(it, product_doc) for it in products) if c]
        if not candidates:
            return None

        has_metadata = any(
            c.get("matched_title") or c.get("brand") or c.get("sku") or c.get("size") or c.get("color")
            for c in candidates
        )
        if has_metadata:
            exact = self._select_best_exact_candidate(product_doc, candidates)
            return exact

        first = candidates[0]
        evaluation = evaluate_offer_match(product_doc, {**first, "is_demo": False})
        if evaluation["conflicts"] and "insufficient_exact_identifiers" not in evaluation["conflicts"]:
            return None
        return first

    def _build_demo_offer(self, product_doc, fallback_reason="credentials_missing"):
        return self._deterministic_demo_offer(
            product_doc,
            offset_pct=-0.03,
            delivery_charge=40.0,
            fallback_reason=fallback_reason,
        )
