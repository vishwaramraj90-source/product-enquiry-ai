from .base import PlatformAdapter


class MeeshoAdapter(PlatformAdapter):
    slug = "meesho"
    display_name = "Meesho"
    base_search_url = "https://www.meesho.com/search?q="
    brand_color = "#F43397"

    def check_credentials(self, config):
        keys = ["MEESHO_PARTNER_API_KEY"]
        missing = [k for k in keys if not str(config.get(k) or "").strip()]
        return len(missing) == 0, missing

    def _build_demo_offer(self, product_doc):
        # Meesho focuses on Fashion, Beauty, Home & Kitchen, and everyday accessories
        return self._deterministic_demo_offer(product_doc, offset_pct=-0.05, delivery_charge=0.0)
