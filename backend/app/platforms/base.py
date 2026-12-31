import hashlib
import logging
import math
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from threading import Lock
from urllib.parse import quote_plus

import requests

from ..ai_modules.matching import classify_product_url, evaluate_offer_match

logger = logging.getLogger(__name__)

DEMO_SOURCE_LABEL = "Demo Estimate"
OFFICIAL_API_SOURCE_LABEL = "Official API"
PRICE_UNAVAILABLE_LABEL = "Price unavailable"
EXPIRED_PRICE_LABEL = "Expired Price"
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def offer_source_label(source, is_demo):
    """Return a consistent user-facing label for an offer's data source."""
    if is_demo or str(source or "").lower() == "demo_adapter":
        return DEMO_SOURCE_LABEL
    if str(source or "").lower() == "admin_verified":
        return "Admin Verified"
    if str(source or "").lower() == "unavailable":
        return PRICE_UNAVAILABLE_LABEL
    return OFFICIAL_API_SOURCE_LABEL


def is_offer_expired(last_updated, max_age_hours=24, now=None):
    """Return True if an offer's timestamp is older than max_age_hours."""
    if not last_updated:
        return False
    ts = last_updated
    if isinstance(ts, str):
        try:
            ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            return False
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    ref = now or datetime.now(timezone.utc)
    age_seconds = (ref - ts).total_seconds()
    return age_seconds > max(1, int(max_age_hours)) * 3600


class PlatformAdapter(ABC):
    """Base adapter for official/partner shopping platform integrations (never scrapes)."""

    slug = ""
    display_name = ""
    base_search_url = ""
    brand_color = "#7C3AED"
    cache_ttl_seconds = 300
    failure_cache_ttl_seconds = 30
    max_cache_entries = 1024
    supports_live_api = False
    requires_partner_endpoint = False
    api_name = ""

    def __init__(self):
        self._cache = {}
        self._cache_lock = Lock()

    @abstractmethod
    def check_credentials(self, config):
        """Return (configured: bool, missing_keys: list[str])."""

    def has_live_endpoint(self, config):
        """Return True when this adapter has an active documented/configured endpoint to call."""
        return bool(self.supports_live_api)

    def clear_cache(self):
        """Clear cached offers for this adapter."""
        with self._cache_lock:
            self._cache.clear()

    def search_url(self, product_doc):
        query = product_doc.get("model_number") or product_doc.get("name", "")
        return f"{self.base_search_url}{quote_plus(str(query).strip())}"

    def _query_text(self, product_doc):
        return str(product_doc.get("model_number") or product_doc.get("name", "")).strip()

    def _normalize_offer(self, offer, product_doc, *, is_demo, source, fallback_reason=None):
        """Validate and normalize an offer so total_price always equals price + delivery_charge."""
        try:
            price = float(offer["price"])
            delivery = float(offer.get("delivery_charge", 0.0) or 0.0)
        except (KeyError, TypeError, ValueError):
            return None
        if not math.isfinite(price) or price <= 0:
            return None
        if not math.isfinite(delivery) or delivery < 0:
            delivery = 0.0

        price = round(price, 2)
        delivery = round(delivery, 2)
        availability = str(offer.get("availability") or "In stock").strip()
        if availability.lower() not in ("in stock", "out of stock"):
            availability = "In stock" if "out" not in availability.lower() else "Out of stock"
        else:
            availability = "In stock" if availability.lower() == "in stock" else "Out of stock"

        variant_key = str(
            offer.get("variant_key") or product_doc.get("default_variant") or "Standard"
        ).strip() or "Standard"
        raw_url = str(offer.get("product_url") or "").strip()
        if raw_url.startswith("https://") or raw_url.startswith("http://"):
            product_url = raw_url
        else:
            product_url = self.search_url(product_doc)

        url_meta = classify_product_url(product_url, self.slug)
        normalized = {
            "merchant_slug": self.slug,
            "merchant_name": self.display_name,
            "price": price,
            "delivery_charge": delivery,
            "total_price": round(price + delivery, 2),
            "availability": availability,
            "product_url": product_url,
            "url_type": url_meta["url_type"],
            "is_search_url": url_meta["is_search_url"],
            "url_label": url_meta["url_label"],
            "variant_key": variant_key,
            "is_demo": bool(is_demo),
            "source": str(source),
            "source_label": offer_source_label(source, is_demo),
            "last_updated": offer.get("last_updated") or datetime.now(timezone.utc),
        }
        for optional_key in ("brand", "model_number", "sku", "matched_title", "size", "color", "specs"):
            if offer.get(optional_key):
                normalized[optional_key] = offer[optional_key]

        match_eval = evaluate_offer_match(product_doc, normalized)
        normalized["exact_match"] = bool(offer.get("exact_match", match_eval["exact_match"])) if not is_demo else False
        normalized["match_score"] = offer.get("match_score", match_eval["score"])
        normalized["match_confidence"] = offer.get("match_confidence", match_eval["confidence"])
        normalized["match_label"] = offer.get("match_label", match_eval["confidence_label"])
        if match_eval["conflicts"]:
            normalized["match_conflicts"] = match_eval["conflicts"]
        if fallback_reason:
            normalized["fallback_reason"] = str(fallback_reason)
        if offer.get("delivery_estimated") is not None:
            normalized["delivery_estimated"] = bool(offer["delivery_estimated"])
        return normalized

    def _select_best_exact_candidate(self, product_doc, candidates):
        """Select the highest-scoring exact match from official API candidates; never pick a mismatch."""
        best = None
        best_eval = None
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            evaluation = evaluate_offer_match(
                product_doc,
                {**candidate, "is_demo": False, "source": candidate.get("source") or f"{self.slug}_official_api"},
            )
            if evaluation["conflicts"] or not evaluation["exact_match"]:
                continue
            if best_eval is None or evaluation["score"] > best_eval["score"]:
                best = {
                    **candidate,
                    "exact_match": True,
                    "match_score": evaluation["score"],
                    "match_confidence": evaluation["confidence"],
                    "match_label": evaluation["confidence_label"],
                }
                best_eval = evaluation
        return best

    def _deterministic_demo_offer(self, product_doc, offset_pct, delivery_charge, fallback_reason="credentials_missing"):
        """Generate a clearly-labeled deterministic Demo Estimate when official API offers are unavailable."""
        base_price = float(product_doc.get("price") or 0)
        seed = f"{self.slug}:{product_doc.get('_id', product_doc.get('name', ''))}"
        digest = int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:6], 16)
        jitter = ((digest % 7) - 3) * 0.008  # +/- 2.4% deterministic variance
        price = round(max(1.0, base_price * (1.0 + offset_pct + jitter)), 2)
        delivery = float(delivery_charge) if price < 499 else 0.0
        raw = {
            "price": price,
            "delivery_charge": delivery,
            "availability": "In stock" if product_doc.get("stock", 1) > 0 else "Out of stock",
            "product_url": self.search_url(product_doc),
            "variant_key": str(product_doc.get("default_variant") or "Standard"),
            "delivery_estimated": True,
            "last_updated": datetime.now(timezone.utc),
        }
        return self._normalize_offer(
            raw,
            product_doc,
            is_demo=True,
            source="demo_adapter",
            fallback_reason=fallback_reason,
        )

    def _request_with_retry(
        self,
        method,
        url,
        config,
        *,
        headers=None,
        params=None,
        json_body=None,
        data=None,
        backoff_base=0.2,
    ):
        """Perform an HTTP request with explicit timeout, bounded retries, and safe secret-free logging."""
        timeout = max(1, int(config.get("PLATFORM_API_TIMEOUT_SECONDS", 6)))
        max_retries = max(0, int(config.get("PLATFORM_API_MAX_RETRIES", 2)))
        last_exc = None

        for attempt in range(max_retries + 1):
            try:
                resp = requests.request(
                    method=method,
                    url=url,
                    headers=headers,
                    params=params,
                    json=json_body,
                    data=data,
                    timeout=timeout,
                )
                if resp.status_code in RETRYABLE_STATUS_CODES and attempt < max_retries:
                    logger.warning(
                        "%s API returned HTTP %s (attempt %s/%s); retrying",
                        self.display_name,
                        resp.status_code,
                        attempt + 1,
                        max_retries + 1,
                    )
                    time.sleep(backoff_base * (2 ** attempt))
                    continue
                return resp
            except (requests.Timeout, requests.ConnectionError) as exc:
                last_exc = exc
                if attempt < max_retries:
                    logger.warning(
                        "%s API request failed with %s (attempt %s/%s); retrying",
                        self.display_name,
                        type(exc).__name__,
                        attempt + 1,
                        max_retries + 1,
                    )
                    time.sleep(backoff_base * (2 ** attempt))
                    continue
                raise
            except requests.RequestException as exc:
                last_exc = exc
                raise

        if last_exc:
            raise last_exc
        raise RuntimeError(f"{self.display_name} API request failed without response.")

    def _cache_key(self, product_doc, configured, variant_key=None):
        variant = str(variant_key or product_doc.get("default_variant") or "Standard").strip()
        return (
            self.slug,
            str(product_doc.get("_id") or ""),
            variant,
            round(float(product_doc.get("price") or 0), 2),
            int(product_doc.get("stock", 1) > 0),
            bool(configured),
            self._query_text(product_doc),
        )

    def _evict_if_needed(self, now):
        if len(self._cache) < self.max_cache_entries:
            return
        expired = [k for k, v in self._cache.items() if (now - v["ts"]) >= v["ttl"]]
        for k in expired:
            del self._cache[k]
        while len(self._cache) >= self.max_cache_entries:
            oldest_key = min(self._cache, key=lambda k: self._cache[k]["ts"])
            del self._cache[oldest_key]

    def get_offer(self, product_doc, config):
        """Return cached or freshly fetched offer (official partner API if configured, else Demo Estimate)."""
        configured, _ = self.check_credentials(config)
        can_call_live = configured and self.has_live_endpoint(config)
        ttl_seconds = max(10, int(config.get("PLATFORM_CACHE_TTL_SECONDS", self.cache_ttl_seconds)))
        cache_key = self._cache_key(product_doc, can_call_live)
        now = time.monotonic()

        with self._cache_lock:
            cached = self._cache.get(cache_key)
            if cached and (now - cached["ts"]) < cached["ttl"]:
                return dict(cached["data"])

        offer = None
        entry_ttl = ttl_seconds

        if can_call_live:
            try:
                live = self._fetch_live_offer(product_doc, config)
                if live:
                    offer = self._normalize_offer(
                        live,
                        product_doc,
                        is_demo=False,
                        source=live.get("source") or f"{self.slug}_official_api",
                    )
                if not offer:
                    logger.warning(
                        "%s live API returned no usable offer; falling back to Demo Estimate",
                        self.display_name,
                    )
                    offer = self._build_demo_offer(product_doc, fallback_reason="api_unavailable")
                    entry_ttl = min(ttl_seconds, self.failure_cache_ttl_seconds)
            except Exception as exc:
                logger.warning(
                    "%s live API error (%s); falling back to Demo Estimate",
                    self.display_name,
                    type(exc).__name__,
                )
                offer = self._build_demo_offer(product_doc, fallback_reason="api_unavailable")
                entry_ttl = min(ttl_seconds, self.failure_cache_ttl_seconds)
        else:
            reason = "partner_endpoint_required" if (configured and not self.has_live_endpoint(config)) else "credentials_missing"
            offer = self._build_demo_offer(product_doc, fallback_reason=reason)

        if offer:
            with self._cache_lock:
                self._evict_if_needed(now)
                self._cache[cache_key] = {"ts": now, "ttl": entry_ttl, "data": dict(offer)}
        return offer

    def _fetch_live_offer(self, product_doc, config):
        """Override when official partner API endpoints are supported."""
        return None

    def _build_demo_offer(self, product_doc, fallback_reason="credentials_missing"):
        """Return a clearly labeled Demo Estimate offer when official API credentials are absent."""
        raise NotImplementedError
