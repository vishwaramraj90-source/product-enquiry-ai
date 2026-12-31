import re
from datetime import datetime, timezone
from urllib.parse import quote_plus

from ..ai_modules.matching import evaluate_offer_match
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
        raw_items = (body.get("offers") if isinstance(body, dict) else None) or ([body] if isinstance(body, dict) else [])
        candidates = []
        for item in raw_items:
            if not isinstance(item, dict) or item.get("price") is None:
                continue
            cand = {
                "price": float(item["price"]),
                "delivery_charge": float(item.get("delivery_charge", 0.0) or 0.0),
                "availability": item.get("availability", "In stock"),
                "product_url": str(item.get("product_url") or "").strip(),
                "variant_key": item.get("variant_key") or str(product_doc.get("default_variant") or "Standard"),
                "source": "myntra_partner_api",
                "last_updated": datetime.now(timezone.utc),
            }
            for k in ("matched_title", "title", "name", "brand", "model_number", "sku", "size", "color", "specs"):
                if item.get(k):
                    cand["matched_title" if k in ("title", "name") else k] = item[k]
            candidates.append(cand)

        if not candidates:
            return None

        has_metadata = any(
            c.get("matched_title") or c.get("brand") or c.get("model_number") or c.get("sku")
            for c in candidates
        )
        if has_metadata:
            return self._select_best_exact_candidate(product_doc, candidates)

        first = candidates[0]
        evaluation = evaluate_offer_match(product_doc, {**first, "is_demo": False})
        if evaluation["conflicts"] and "insufficient_exact_identifiers" not in evaluation["conflicts"]:
            return None
        return first

    def _build_demo_offer(self, product_doc, fallback_reason="credentials_missing"):
        return self._deterministic_demo_offer(
            product_doc,
            offset_pct=0.02,
            delivery_charge=49.0,
            fallback_reason=fallback_reason,
        )
