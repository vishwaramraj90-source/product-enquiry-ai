import re


def _norm(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def match_score(product_a, product_b):
    """Compute similarity & variant compatibility between two product records."""
    if not product_a or not product_b:
        return {"score": 0.0, "same_model": False, "variant_conflict": False}

    model_a = _norm(product_a.get("model_number"))
    model_b = _norm(product_b.get("model_number"))
    same_model = bool(model_a and model_b and model_a == model_b)

    var_a = _norm(product_a.get("default_variant") or (product_a.get("variants") or ["Standard"])[0])
    var_b = _norm(product_b.get("default_variant") or (product_b.get("variants") or ["Standard"])[0])
    variant_conflict = bool(same_model and var_a != var_b)

    score = 0.0
    if same_model:
        score += 0.6
    if _norm(product_a.get("brand")) and _norm(product_a.get("brand")) == _norm(product_b.get("brand")):
        score += 0.15
    if product_a.get("category") == product_b.get("category"):
        score += 0.15

    tokens_a = set(re.findall(r"[a-z0-9]+", str(product_a.get("name", "")).lower()))
    tokens_b = set(re.findall(r"[a-z0-9]+", str(product_b.get("name", "")).lower()))
    if tokens_a and tokens_b:
        score += 0.2 * (len(tokens_a & tokens_b) / len(tokens_a | tokens_b))

    return {
        "score": round(min(1.0, score), 2),
        "same_model": same_model,
        "variant_conflict": variant_conflict,
    }
