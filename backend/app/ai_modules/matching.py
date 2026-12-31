import re
from urllib.parse import urlparse

MARKETPLACE_DISPLAY_NAMES = {
    "amazon": "Amazon",
    "flipkart": "Flipkart",
    "meesho": "Meesho",
    "myntra": "Myntra",
}

_STOPWORDS = {
    "the", "and", "for", "with", "from", "new", "original", "latest",
    "pack", "of", "in", "by", "on", "to", "a", "an", "at",
}

_DISTINGUISHING_MODIFIERS = {
    "pro", "max", "plus", "ultra", "lite", "mini", "se", "fe", "xl", "xxl",
    "air", "studio", "neo", "prime", "go", "edge", "fold", "flip",
}

_SIZE_KEYS = {"size", "capacity", "storage", "ram", "memory", "screen_size", "screensize", "dimensions"}
_COLOR_KEYS = {"color", "colour", "finish", "shade"}
_SKU_KEYS = {"sku", "asin", "fsn", "product_code", "mpn", "style_id", "external_id", "external_product_id"}

_COLOR_WORDS = {
    "black", "white", "silver", "gold", "grey", "gray", "blue", "navy", "red",
    "green", "olive", "pink", "rose", "purple", "violet", "yellow", "orange",
    "brown", "beige", "maroon", "teal", "cyan", "titanium", "graphite", "midnight",
    "starlight", "cream",
}

_STORAGE_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(tb|gb|mb|ml|l|kg|g|cm|mm|inch|in|w|mah)\b", re.IGNORECASE)
_SIZE_TOKEN_RE = re.compile(r"^(xxs|xs|s|m|l|xl|xxl|xxxl|[2-5]xl)$", re.IGNORECASE)


def _norm(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").strip().lower())


def _norm_text(value):
    return " ".join(re.findall(r"[a-z0-9]+", str(value or "").lower()))


def _tokenize(value):
    tokens = re.findall(r"[a-z0-9]+", str(value or "").lower())
    return {t for t in tokens if t and t not in _STOPWORDS}


def _spec_lookup(record):
    specs = record.get("specs") if isinstance(record.get("specs"), dict) else {}
    return {re.sub(r"[^a-z0-9]", "", str(k).lower()): str(v).strip() for k, v in specs.items() if str(k).strip()}


def _extract_attr(record, field_names, spec_keys):
    for field in field_names:
        val = str(record.get(field) or "").strip()
        if val:
            return val
    specs = _spec_lookup(record)
    for key in spec_keys:
        if specs.get(key):
            return specs[key]
    return ""


def _variant_components(value):
    """Split a variant string into normalized color/size/capacity tokens for conflict detection."""
    text = str(value or "").strip().lower()
    if not text or text == "standard":
        return {"colors": set(), "sizes": set(), "units": set()}

    words = re.findall(r"[a-z0-9]+", text)
    colors = {w for w in words if w in _COLOR_WORDS}
    sizes = {w for w in words if _SIZE_TOKEN_RE.match(w)}
    units = {f"{m.group(1)}{m.group(2).lower()}" for m in _STORAGE_RE.finditer(text)}
    return {"colors": colors, "sizes": sizes, "units": units}


def extract_product_identifiers(record):
    """Extract normalized brand, name, model, SKU, variant, size, color, and specs."""
    if not isinstance(record, dict):
        return {}
    specs = record.get("specs") if isinstance(record.get("specs"), dict) else {}
    norm_specs = _spec_lookup(record)

    brand = str(record.get("brand") or norm_specs.get("brand") or "").strip()
    model_number = str(
        record.get("model_number")
        or record.get("model")
        or norm_specs.get("modelnumber")
        or norm_specs.get("model")
        or ""
    ).strip()
    sku = _extract_attr(
        record,
        ("sku", "external_product_id", "asin", "fsn", "product_code", "style_id", "mpn"),
        _SKU_KEYS,
    )
    size = _extract_attr(record, ("size", "storage", "capacity"), _SIZE_KEYS)
    color = _extract_attr(record, ("color", "colour"), _COLOR_KEYS)
    variant = str(
        record.get("variant_key")
        or record.get("default_variant")
        or ""
    ).strip()
    name = str(record.get("matched_title") or record.get("name") or record.get("title") or "").strip()
    return {
        "brand": brand,
        "name": name,
        "model_number": model_number,
        "sku": sku,
        "variant": variant,
        "size": size,
        "color": color,
        "specs": {str(k).strip(): str(v).strip() for k, v in specs.items() if str(k).strip() and str(v).strip()},
    }


def classify_product_url(url, merchant_slug=None):
    """Classify a marketplace URL as exact_product, search, or none (never fabricates URLs)."""
    raw = str(url or "").strip()
    slug = str(merchant_slug or "").strip().lower()
    market_name = MARKETPLACE_DISPLAY_NAMES.get(slug, slug.title() if slug else "Store")

    if not raw:
        return {"url_type": "none", "is_search_url": False, "url_label": None}

    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return {"url_type": "none", "is_search_url": False, "url_label": None}

    host = parsed.netloc.lower()
    path = (parsed.path or "").lower()
    query = (parsed.query or "").lower()

    is_search = False
    is_exact = False

    if "amazon." in host:
        if path.startswith("/s") or "k=" in query or "field-keywords=" in query:
            is_search = True
        elif "/dp/" in path or "/gp/product/" in path or "/gp/aw/d/" in path:
            is_exact = True
    elif "flipkart." in host:
        if "/search" in path or "q=" in query and "/p/" not in path:
            is_search = True
        elif "/p/" in path or "pid=" in query:
            is_exact = True
    elif "meesho." in host:
        if "/search" in path or "q=" in query and "/p/" not in path:
            is_search = True
        elif "/p/" in path:
            is_exact = True
    elif "myntra." in host:
        if "rawquery=" in query or path.startswith("/search"):
            is_search = True
        elif re.search(r"/\d{5,}/buy/?$", path) or path.endswith("/buy"):
            is_exact = True
    else:
        if "/search" in path or re.search(r"(^|&)(q|k|query|rawquery)=", query):
            is_search = True
        elif path not in ("", "/"):
            is_exact = True

    if is_search:
        return {
            "url_type": "search",
            "is_search_url": True,
            "url_label": f"Search on {market_name}",
        }
    if is_exact:
        return {
            "url_type": "exact_product",
            "is_search_url": False,
            "url_label": f"View on {market_name}",
        }
    return {
        "url_type": "search",
        "is_search_url": True,
        "url_label": f"Search on {market_name}",
    }


def _check_title_conflicts(name_a, name_b):
    """Detect conflicts between similar-looking but distinct products (e.g. 15 vs 16, Pro vs Lite)."""
    conflicts = []
    if not name_a or not name_b:
        return conflicts

    norm_a = _norm_text(name_a)
    norm_b = _norm_text(name_b)
    if norm_a == norm_b:
        return conflicts

    toks_a = set(norm_a.split())
    toks_b = set(norm_b.split())

    mods_a = toks_a & _DISTINGUISHING_MODIFIERS
    mods_b = toks_b & _DISTINGUISHING_MODIFIERS
    if mods_a != mods_b:
        conflicts.append("modifier_conflict")

    units_a = {f"{m.group(1)}{m.group(2).lower()}" for m in _STORAGE_RE.finditer(name_a)}
    units_b = {f"{m.group(1)}{m.group(2).lower()}" for m in _STORAGE_RE.finditer(name_b)}
    if units_a and units_b and units_a != units_b:
        conflicts.append("capacity_conflict")

    # Detect numeric generation mismatch (e.g., WH-1000XM4 vs WH-1000XM5 or iPhone 15 vs iPhone 16)
    nums_a = {t for t in toks_a if t.isdigit() and len(t) <= 4}
    nums_b = {t for t in toks_b if t.isdigit() and len(t) <= 4}
    if nums_a and nums_b and nums_a != nums_b and not (units_a or units_b):
        conflicts.append("version_conflict")

    return conflicts


def _check_spec_conflicts(specs_a, specs_b):
    conflicts = []
    if not specs_a or not specs_b:
        return conflicts
    map_a = {re.sub(r"[^a-z0-9]", "", k.lower()): (k, _norm(v)) for k, v in specs_a.items() if v}
    map_b = {re.sub(r"[^a-z0-9]", "", k.lower()): (k, _norm(v)) for k, v in specs_b.items() if v}
    for key in set(map_a) & set(map_b):
        if map_a[key][1] and map_b[key][1] and map_a[key][1] != map_b[key][1]:
            conflicts.append(f"spec_conflict:{map_a[key][0]}")
    return sorted(conflicts)


def _confidence_from_result(exact_match, score, conflicts):
    if conflicts:
        return "mismatch", "No exact match found."
    if exact_match and score >= 0.85:
        return "high", "Exact Match"
    if exact_match or score >= 0.65:
        return "medium", "High Confidence"
    if score >= 0.35:
        return "low", "Low Confidence"
    return "mismatch", "No exact match found."


def match_score(product_a, product_b):
    """Compute strict similarity, exact match status & variant compatibility between two products."""
    if not product_a or not product_b:
        return {
            "score": 0.0,
            "same_model": False,
            "variant_conflict": False,
            "exact_match": False,
            "confidence": "mismatch",
            "confidence_label": "No exact match found.",
            "match_reasons": [],
            "conflicts": ["missing_product"],
        }

    id_a = extract_product_identifiers(product_a)
    id_b = extract_product_identifiers(product_b)
    reasons = []
    conflicts = []
    score = 0.0

    # SKU / External Product ID
    sku_a, sku_b = _norm(id_a["sku"]), _norm(id_b["sku"])
    same_sku = bool(sku_a and sku_b and sku_a == sku_b)
    if sku_a and sku_b:
        if same_sku:
            reasons.append("sku_match")
            score += 0.55
        else:
            conflicts.append("sku_conflict")

    # Brand check
    brand_a, brand_b = _norm(id_a["brand"]), _norm(id_b["brand"])
    same_brand = bool(brand_a and brand_b and brand_a == brand_b)
    if brand_a and brand_b:
        if same_brand:
            reasons.append("brand_match")
            score += 0.15
        else:
            conflicts.append("brand_conflict")

    # Model number check
    model_a, model_b = _norm(id_a["model_number"]), _norm(id_b["model_number"])
    same_model = bool(model_a and model_b and model_a == model_b)
    if model_a and model_b:
        if same_model:
            reasons.append("model_match")
            score += 0.50
        else:
            conflicts.append("model_conflict")

    # Category check
    cat_a = _norm(product_a.get("category"))
    cat_b = _norm(product_b.get("category"))
    if cat_a and cat_b:
        if cat_a == cat_b:
            reasons.append("category_match")
            score += 0.10
        else:
            conflicts.append("category_conflict")

    # Variant / Size / Color compatibility
    var_a = _norm(
        id_a["variant"] or (product_a.get("variants") or ["Standard"])[0]
    )
    var_b = _norm(
        id_b["variant"] or (product_b.get("variants") or ["Standard"])[0]
    )
    variant_conflict = bool(
        (same_model or same_sku)
        and var_a and var_b
        and var_a != var_b
    )
    if variant_conflict:
        conflicts.append("variant_conflict")
    elif var_a and var_b and var_a == var_b and var_a != "standard":
        reasons.append("variant_match")
        score += 0.10

    size_a, size_b = _norm(id_a["size"]), _norm(id_b["size"])
    if size_a and size_b:
        if size_a == size_b:
            reasons.append("size_match")
            score += 0.08
        else:
            conflicts.append("size_conflict")
            variant_conflict = True

    color_a, color_b = _norm(id_a["color"]), _norm(id_b["color"])
    if color_a and color_b:
        if color_a == color_b:
            reasons.append("color_match")
            score += 0.07
        else:
            conflicts.append("color_conflict")
            variant_conflict = True

    # Name similarity & conflict detection
    name_a, name_b = id_a["name"], id_b["name"]
    exact_name = bool(name_a and name_b and _norm_text(name_a) == _norm_text(name_b))
    if exact_name:
        reasons.append("exact_name_match")
        score += 0.25
    else:
        tokens_a, tokens_b = _tokenize(name_a), _tokenize(name_b)
        if tokens_a and tokens_b:
            jaccard = len(tokens_a & tokens_b) / len(tokens_a | tokens_b)
            score += 0.20 * jaccard
            if jaccard >= 0.8:
                reasons.append("high_name_similarity")
        conflicts.extend(_check_title_conflicts(name_a, name_b))

    # Specs check
    spec_conflicts = _check_spec_conflicts(id_a["specs"], id_b["specs"])
    if spec_conflicts:
        conflicts.extend(spec_conflicts)

    # Deduplicate conflicts while preserving order
    conflicts = list(dict.fromkeys(conflicts))
    score = round(min(1.0, score), 2)

    if conflicts:
        # Hard conflict prevents exact match & caps score so wrong products never look verified
        exact_match = False
        score = round(min(score, 0.45), 2)
    else:
        exact_match = bool(
            same_sku
            or (same_model and (same_brand or not (brand_a and brand_b)))
            or (exact_name and (same_brand or not (brand_a and brand_b)))
        )

    confidence, confidence_label = _confidence_from_result(exact_match, score, conflicts)
    return {
        "score": score,
        "same_model": same_model,
        "variant_conflict": variant_conflict,
        "exact_match": exact_match,
        "confidence": confidence,
        "confidence_label": confidence_label,
        "match_reasons": reasons,
        "conflicts": conflicts,
    }


def evaluate_offer_match(product_doc, offer_doc, requested_variant=None):
    """Evaluate whether a marketplace offer is an exact match for a catalog product & variant."""
    if not product_doc or not offer_doc:
        return {
            "exact_match": False,
            "score": 0.0,
            "confidence": "mismatch",
            "confidence_label": "No exact match found.",
            "match_reasons": [],
            "conflicts": ["missing_data"],
        }

    is_demo = bool(offer_doc.get("is_demo", False))
    source = str(offer_doc.get("source") or "").lower()
    prod_id = extract_product_identifiers(product_doc)
    offer_id = extract_product_identifiers(offer_doc)

    reasons = []
    conflicts = []
    score = 0.0

    # Variant check against explicitly requested variant first
    offer_variant = offer_id["variant"] or "Standard"
    norm_offer_var = _norm(offer_variant)
    if requested_variant:
        norm_req_var = _norm(requested_variant)
        if norm_offer_var != norm_req_var:
            conflicts.append("variant_conflict")
        else:
            reasons.append("variant_match")
            score += 0.15

    # Compare attributes explicitly present on the offer against the catalog product
    if offer_id["sku"] and prod_id["sku"]:
        if _norm(offer_id["sku"]) == _norm(prod_id["sku"]):
            reasons.append("sku_match")
            score += 0.45
        else:
            conflicts.append("sku_conflict")

    if offer_id["brand"] and prod_id["brand"]:
        if _norm(offer_id["brand"]) == _norm(prod_id["brand"]):
            reasons.append("brand_match")
            score += 0.15
        else:
            conflicts.append("brand_conflict")

    if offer_id["model_number"] and prod_id["model_number"]:
        if _norm(offer_id["model_number"]) == _norm(prod_id["model_number"]):
            reasons.append("model_match")
            score += 0.40
        else:
            conflicts.append("model_conflict")

    if offer_id["size"] and prod_id["size"]:
        if _norm(offer_id["size"]) == _norm(prod_id["size"]):
            reasons.append("size_match")
            score += 0.10
        else:
            conflicts.append("size_conflict")

    if offer_id["color"] and prod_id["color"]:
        if _norm(offer_id["color"]) == _norm(prod_id["color"]):
            reasons.append("color_match")
            score += 0.10
        else:
            conflicts.append("color_conflict")

    # Cross-check variant string color/size/capacity tokens if offer & product share a base spec
    if requested_variant and norm_offer_var == _norm(requested_variant):
        pass
    elif offer_id["variant"] and offer_id["variant"].lower() != "standard":
        prod_vars = {_norm(v) for v in (product_doc.get("variants") or []) if v}
        if prod_vars and norm_offer_var not in prod_vars:
            req_tokens = _variant_components(prod_id["variant"] or (product_doc.get("variants") or [""])[0])
            off_tokens = _variant_components(offer_id["variant"])
            if req_tokens["colors"] and off_tokens["colors"] and req_tokens["colors"] != off_tokens["colors"]:
                conflicts.append("color_conflict")
            if req_tokens["sizes"] and off_tokens["sizes"] and req_tokens["sizes"] != off_tokens["sizes"]:
                conflicts.append("size_conflict")
            if req_tokens["units"] and off_tokens["units"] and req_tokens["units"] != off_tokens["units"]:
                conflicts.append("capacity_conflict")

    # Check matched title / product name if supplied by marketplace API or admin
    if offer_id["name"] and prod_id["name"]:
        if _norm_text(offer_id["name"]) == _norm_text(prod_id["name"]):
            reasons.append("exact_name_match")
            score += 0.25
        else:
            toks_p = _tokenize(prod_id["name"])
            toks_o = _tokenize(offer_id["name"])
            if toks_p and toks_o:
                overlap = len(toks_p & toks_o) / len(toks_p)
                score += 0.20 * overlap
                if overlap >= 0.85:
                    reasons.append("high_name_similarity")
            title_conflicts = _check_title_conflicts(prod_id["name"], offer_id["name"])
            if title_conflicts:
                conflicts.extend(title_conflicts)

    # Check overlapping specs
    if offer_id["specs"] and prod_id["specs"]:
        spec_conflicts = _check_spec_conflicts(prod_id["specs"], offer_id["specs"])
        if spec_conflicts:
            conflicts.extend(spec_conflicts)

    conflicts = list(dict.fromkeys(conflicts))

    # Demo adapter estimates are NEVER high-confidence exact live matches
    if is_demo or source == "demo_adapter":
        if conflicts:
            return {
                "exact_match": False,
                "score": 0.0,
                "confidence": "mismatch",
                "confidence_label": "No exact match found.",
                "match_reasons": reasons,
                "conflicts": conflicts,
            }
        return {
            "exact_match": False,
            "score": round(min(0.6, max(0.35, score or 0.5)), 2),
            "confidence": "demo",
            "confidence_label": "Demo Estimate",
            "match_reasons": reasons + ["demo_catalog_estimate"],
            "conflicts": [],
        }

    # For admin-verified / live official API offers pinned to product_id:
    if not conflicts:
        # An offer explicitly persisted by admin/catalog (or legacy MongoDB offer defaulting to 'admin')
        # with no conflicting attributes retains exact match status for backward compatibility.
        pinned_to_product = bool(
            source in ("admin_verified", "admin", "")
            or str(offer_doc.get("product_id") or "") == str(product_doc.get("_id") or "")
        )
        has_strong_signal = bool(
            "sku_match" in reasons
            or "model_match" in reasons
            or "exact_name_match" in reasons
            or ("brand_match" in reasons and "high_name_similarity" in reasons)
        )
        if has_strong_signal:
            final_score = round(min(1.0, max(0.88, score)), 2)
            return {
                "exact_match": True,
                "score": final_score,
                "confidence": "high",
                "confidence_label": "Exact Match",
                "match_reasons": reasons,
                "conflicts": [],
            }
        if pinned_to_product and (offer_doc.get("match_confidence") or source in ("admin_verified", "admin", "")):
            return {
                "exact_match": True,
                "score": round(min(0.95, max(0.8, score)), 2),
                "confidence": str(offer_doc.get("match_confidence") or "high"),
                "confidence_label": str(offer_doc.get("match_label") or "Exact Match"),
                "match_reasons": reasons or ["admin_linked_product"],
                "conflicts": [],
            }
        # External API candidate without strong identifying match
        if score >= 0.55:
            return {
                "exact_match": False,
                "score": round(min(0.75, score), 2),
                "confidence": "medium",
                "confidence_label": "Possible Match",
                "match_reasons": reasons,
                "conflicts": ["insufficient_exact_identifiers"],
            }
        return {
            "exact_match": False,
            "score": round(min(0.45, score), 2),
            "confidence": "low",
            "confidence_label": "Low Confidence",
            "match_reasons": reasons,
            "conflicts": ["insufficient_exact_identifiers"],
        }

    return {
        "exact_match": False,
        "score": round(min(0.4, score), 2),
        "confidence": "mismatch",
        "confidence_label": "No exact match found.",
        "match_reasons": reasons,
        "conflicts": conflicts,
    }
