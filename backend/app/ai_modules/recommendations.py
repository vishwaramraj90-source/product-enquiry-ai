import re


def recommend_products(products, *, query="", max_budget=None, category=None, limit=6):
    """Deterministic budget/category/keyword recommendation engine (works even without Gemini)."""
    q = str(query or "").strip().lower()
    if max_budget is None and q:
        m = re.search(r"(?:under|below|less than|max|within)\s*[₹rs.\s]*(\d[\d,]*)", q)
        if m:
            try:
                max_budget = float(m.group(1).replace(",", ""))
            except ValueError:
                max_budget = None

    tokens = [t for t in re.findall(r"[a-z0-9]+", q) if len(t) > 2 and t not in {"under", "best", "good", "find", "cheap", "cheapest", "suggest", "show", "below", "with", "for"}]

    scored = []
    for p in products:
        price = float(p.get("lowest_total_price") or p.get("price") or 0)
        if max_budget is not None and price > max_budget:
            continue
        if category and category != "All" and p.get("category") != category:
            continue

        haystack = " ".join([
            str(p.get("name", "")),
            str(p.get("brand", "")),
            str(p.get("category", "")),
            str(p.get("description", "")),
        ]).lower()

        score = 0.0
        for tok in tokens:
            if tok in haystack:
                score += 3.0
        if p.get("stock", 1) > 0:
            score += 1.0
        if p.get("is_trending"):
            score += 0.5
        score += float(p.get("rating") or 0) * 0.2

        if not tokens or score > 1.0:
            scored.append((score, -price, p))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored[:limit]]
