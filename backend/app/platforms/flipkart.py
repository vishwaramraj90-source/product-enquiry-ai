from .base import PlatformAdapter


class FlipkartAdapter(PlatformAdapter):
    slug = "flipkart"
    display_name = "Flipkart"
    base_search_url = "https://www.flipkart.com/search?q="
    brand_color = "#2874F0"

    def check_credentials(self, config):
        keys = ["FLIPKART_AFFILIATE_ID", "FLIPKART_AFFILIATE_TOKEN"]
        missing = [k for k in keys if not str(config.get(k) or "").strip()]
        return len(missing) == 0, missing

    def _build_demo_offer(self, product_doc):
        return self._deterministic_demo_offer(product_doc, offset_pct=-0.03, delivery_charge=40.0)
