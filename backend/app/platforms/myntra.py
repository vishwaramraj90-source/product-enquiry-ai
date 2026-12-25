import re
from urllib.parse import quote_plus

from .base import PlatformAdapter


class MyntraAdapter(PlatformAdapter):
    slug = "myntra"
    display_name = "Myntra"
    base_search_url = "https://www.myntra.com/"
    brand_color = "#FF3F6C"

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

    def _build_demo_offer(self, product_doc):
        return self._deterministic_demo_offer(product_doc, offset_pct=0.02, delivery_charge=49.0)
