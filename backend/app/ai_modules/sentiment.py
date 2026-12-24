POSITIVE_KEYWORDS = {
    "ergonomic", "silent", "long", "premium", "fast", "comfort", "comfortable",
    "durable", "leak-resistant", "lightweight", "wireless", "adjustable", "smooth",
    "clean", "breathable", "pure", "reliable", "compact", "stainless", "soft",
}
CAUTION_KEYWORDS = {
    "out of stock", "heavy", "wired", "basic", "limited", "fragile",
}


def analyze_product_sentiment(product_doc, reviews=None):
    """Analyze grounded pros, considerations, and sentiment from real product metadata/reviews."""
    description = str(product_doc.get("description") or "")
    specs = product_doc.get("specs") or {}
    rating = product_doc.get("rating")
    review_count = int(product_doc.get("review_count") or 0)
    review_texts = [str(r) for r in (reviews or []) if str(r).strip()]

    combined = " ".join([description, *specs.values(), *review_texts]).lower()
    highlights = sorted({kw for kw in POSITIVE_KEYWORDS if kw in combined})
    considerations = sorted({kw for kw in CAUTION_KEYWORDS if kw in combined})

    if rating is not None:
        r = float(rating)
        if r >= 4.2:
            sentiment = "Positive"
        elif r >= 3.2:
            sentiment = "Balanced"
        else:
            sentiment = "Mixed"
    elif highlights:
        sentiment = "Positive"
    else:
        sentiment = "Informational"

    if not review_texts and not rating:
        note = "Sentiment summary is derived from verified product specifications because customer review scores are not yet recorded."
    else:
        note = f"Based on verified rating ({rating}/5 across {review_count} reviews) and product specifications."

    return {
        "product_name": product_doc.get("name", ""),
        "sentiment": sentiment,
        "rating": rating,
        "review_count": review_count,
        "highlights": highlights[:6],
        "considerations": considerations[:4],
        "note": note,
    }
