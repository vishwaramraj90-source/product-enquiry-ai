def analyze_price_trend(history_summary):
    """Explain real historical price movements without fabricating future or past prices."""
    records = history_summary.get("records") or []
    current = float(history_summary.get("current_price") or 0)
    previous = history_summary.get("previous_price")
    min_price = float(history_summary.get("min_recorded_price") or current)
    max_price = float(history_summary.get("max_recorded_price") or current)

    if len(records) <= 1 or previous is None:
        return {
            "trend": "baseline",
            "change_amount": 0.0,
            "change_pct": 0.0,
            "is_at_lowest": True,
            "recommendation": "Only the initial price snapshot is recorded so far. Set a target price alert to get notified if it drops.",
        }

    diff = round(current - float(previous), 2)
    pct = round((diff / float(previous)) * 100, 1) if float(previous) > 0 else 0.0
    is_at_lowest = current <= min_price

    if diff < 0:
        trend = "falling"
        rec = (
            f"Price dropped by ₹{abs(diff):,.2f} ({abs(pct)}%) since the previous snapshot"
            + (" and is currently at its lowest recorded price." if is_at_lowest else ".")
        )
    elif diff > 0:
        trend = "rising"
        rec = (
            f"Price increased by ₹{diff:,.2f} ({pct}%) since the previous snapshot. "
            f"Lowest recorded price is ₹{min_price:,.2f} (highest: ₹{max_price:,.2f})."
        )
    else:
        trend = "stable"
        rec = (
            f"Price has remained steady at ₹{current:,.2f}."
            + (" Currently at its lowest recorded price." if is_at_lowest else "")
        )

    return {
        "trend": trend,
        "change_amount": diff,
        "change_pct": pct,
        "is_at_lowest": is_at_lowest,
        "recommendation": rec,
    }
