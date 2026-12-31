import hashlib
import hmac
import json
from datetime import datetime, timezone

from ..ai_modules.matching import evaluate_offer_match
from .base import PlatformAdapter


def _hmac_sha256(key, msg):
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _sign_paapi_headers(host, region, access_key, secret_key, payload_bytes, now=None):
    """Build AWS Signature Version 4 headers for Amazon PA-API 5.0 SearchItems (stdlib only)."""
    now = now or datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    service = "ProductAdvertisingAPI"
    target = "com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems"
    content_type = "application/json; charset=utf-8"
    canonical_uri = "/paapi5/searchitems"

    payload_hash = hashlib.sha256(payload_bytes).hexdigest()
    canonical_headers = (
        f"content-encoding:amz-1.0\n"
        f"content-type:{content_type}\n"
        f"host:{host}\n"
        f"x-amz-date:{amz_date}\n"
        f"x-amz-target:{target}\n"
    )
    signed_headers = "content-encoding;content-type;host;x-amz-date;x-amz-target"
    canonical_request = "\n".join([
        "POST",
        canonical_uri,
        "",
        canonical_headers,
        signed_headers,
        payload_hash,
    ])

    credential_scope = f"{date_stamp}/{region}/{service}/aws4_request"
    string_to_sign = "\n".join([
        "AWS4-HMAC-SHA256",
        amz_date,
        credential_scope,
        hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
    ])

    k_date = _hmac_sha256(("AWS4" + secret_key).encode("utf-8"), date_stamp)
    k_region = _hmac_sha256(k_date, region)
    k_service = _hmac_sha256(k_region, service)
    k_signing = _hmac_sha256(k_service, "aws4_request")
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    authorization = (
        f"AWS4-HMAC-SHA256 Credential={access_key}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    return {
        "Content-Encoding": "amz-1.0",
        "Content-Type": content_type,
        "Host": host,
        "X-Amz-Date": amz_date,
        "X-Amz-Target": target,
        "Authorization": authorization,
    }


def _parse_amazon_candidate(item, product_doc):
    listings = ((item.get("Offers") or {}).get("Listings")) or []
    if not listings:
        return None
    listing = listings[0]
    amount = (listing.get("Price") or {}).get("Amount")
    if amount is None:
        return None

    delivery_info = listing.get("DeliveryInfo") or {}
    free_ship = bool(delivery_info.get("IsFreeShippingEligible", False))
    avail_info = listing.get("Availability") or {}
    avail_type = str(avail_info.get("Type") or "").lower()
    avail_msg = str(avail_info.get("Message") or "").lower()
    in_stock = avail_type == "now" or ("in stock" in avail_msg and "out of stock" not in avail_msg)

    item_info = item.get("ItemInfo") or {}
    title = ((item_info.get("Title") or {}).get("DisplayValue")) or ""
    byline = item_info.get("ByLineInfo") or {}
    brand = ((byline.get("Brand") or {}).get("DisplayValue")) or ((byline.get("Manufacturer") or {}).get("DisplayValue")) or ""
    mfg_info = item_info.get("ManufactureInfo") or {}
    model_number = ((mfg_info.get("Model") or {}).get("DisplayValue")) or ((mfg_info.get("ItemPartNumber") or {}).get("DisplayValue")) or ""
    sku = str(item.get("ASIN") or "").strip()

    # Only use a DetailPageURL when returned by Amazon PA-API (never invent product URLs)
    detail_url = str(item.get("DetailPageURL") or "").strip()

    candidate = {
        "price": float(amount),
        "delivery_charge": 0.0,
        "delivery_estimated": not free_ship,
        "availability": "In stock" if in_stock else "Out of stock",
        "product_url": detail_url,
        "variant_key": str(product_doc.get("default_variant") or "Standard"),
        "source": "amazon_paapi",
        "last_updated": datetime.now(timezone.utc),
    }
    if title:
        candidate["matched_title"] = str(title).strip()
    if brand:
        candidate["brand"] = str(brand).strip()
    if model_number:
        candidate["model_number"] = str(model_number).strip()
    if sku:
        candidate["sku"] = sku
    return candidate


class AmazonAdapter(PlatformAdapter):
    slug = "amazon"
    display_name = "Amazon"
    base_search_url = "https://www.amazon.in/s?k="
    brand_color = "#FF9900"
    supports_live_api = True
    api_name = "Amazon PA-API 5.0"

    def check_credentials(self, config):
        keys = ["AMAZON_PAAPI_KEY", "AMAZON_PAAPI_SECRET", "AMAZON_PARTNER_TAG"]
        missing = [k for k in keys if not str(config.get(k) or "").strip()]
        return len(missing) == 0, missing

    def _fetch_live_offer(self, product_doc, config):
        query = self._query_text(product_doc)
        if not query:
            return None

        host = str(config.get("AMAZON_PAAPI_HOST") or "webservices.amazon.in").strip()
        region = str(config.get("AMAZON_PAAPI_REGION") or "eu-west-1").strip()
        access_key = str(config.get("AMAZON_PAAPI_KEY") or "").strip()
        secret_key = str(config.get("AMAZON_PAAPI_SECRET") or "").strip()
        partner_tag = str(config.get("AMAZON_PARTNER_TAG") or "").strip()

        payload = {
            "Keywords": query,
            "PartnerTag": partner_tag,
            "PartnerType": "Associates",
            "Marketplace": "www.amazon.in",
            "ItemCount": 5,
            "Resources": [
                "ItemInfo.Title",
                "ItemInfo.ByLineInfo",
                "ItemInfo.ManufactureInfo",
                "Offers.Listings.Price",
                "Offers.Listings.DeliveryInfo.IsFreeShippingEligible",
                "Offers.Listings.Availability.Type",
                "Offers.Listings.Availability.Message",
            ],
        }
        payload_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        headers = _sign_paapi_headers(host, region, access_key, secret_key, payload_bytes)
        url = f"https://{host}/paapi5/searchitems"

        resp = self._request_with_retry("POST", url, config, headers=headers, data=payload_bytes)
        if not resp.ok:
            return None

        body = resp.json() or {}
        items = ((body.get("SearchResult") or {}).get("Items")) or []
        if not items:
            return None

        candidates = [c for c in (_parse_amazon_candidate(it, product_doc) for it in items) if c]
        if not candidates:
            return None

        # Prefer strict exact match across brand/name/model/SKU/variant; reject conflicting products
        has_metadata = any(
            c.get("matched_title") or c.get("brand") or c.get("model_number") or c.get("sku")
            for c in candidates
        )
        if has_metadata:
            exact = self._select_best_exact_candidate(product_doc, candidates)
            return exact

        # Minimal API response without item metadata: return first offer with conflict check
        first = candidates[0]
        evaluation = evaluate_offer_match(product_doc, {**first, "is_demo": False})
        if evaluation["conflicts"] and "insufficient_exact_identifiers" not in evaluation["conflicts"]:
            return None
        return first

    def _build_demo_offer(self, product_doc, fallback_reason="credentials_missing"):
        return self._deterministic_demo_offer(
            product_doc,
            offset_pct=0.0,
            delivery_charge=40.0,
            fallback_reason=fallback_reason,
        )
