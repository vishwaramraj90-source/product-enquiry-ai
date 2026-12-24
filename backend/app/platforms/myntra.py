from .base import PlatformAdapter


class MyntraAdapter(PlatformAdapter):
    slug = "myntra"
    display_name = "Myntra"
    base_search_url = "https://www.myntra.com/"
    brand_color = "#FF3F6C"

    def check_credentials(self, config):
        keys = ["MYNTRA_PARTNER_API_KEY"]
        missing = [k for k in keys if not str(config.get(k) or "").strip()]
        return len(missing) == 0, missing

    def _build_demo_offer(self, product_doc):
        return self._deterministic_demo_offer(product_doc, offset_pct=0.02, delivery_charge=49.0)
