from .base import PlatformAdapter


class AmazonAdapter(PlatformAdapter):
    slug = "amazon"
    display_name = "Amazon"
    base_search_url = "https://www.amazon.in/s?k="
    brand_color = "#FF9900"

    def check_credentials(self, config):
        keys = ["AMAZON_PAAPI_KEY", "AMAZON_PAAPI_SECRET", "AMAZON_PARTNER_TAG"]
        missing = [k for k in keys if not str(config.get(k) or "").strip()]
        return len(missing) == 0, missing

    def _build_demo_offer(self, product_doc):
        return self._deterministic_demo_offer(product_doc, offset_pct=0.0, delivery_charge=40.0)
