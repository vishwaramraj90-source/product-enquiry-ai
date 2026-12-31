export function formatUpdatedAt(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function getOfferUrlLabel(offer, fallbackName = "Store") {
  if (!offer) return null;
  if (offer.url_label) return offer.url_label;
  const name = offer.merchant_name || fallbackName;
  const url = String(offer.product_url || "").toLowerCase();
  if (!url) return null;
  if (
    offer.is_search_url ||
    url.includes("/s?k=") ||
    url.includes("/search?") ||
    url.includes("rawquery=")
  ) {
    return `Search on ${name}`;
  }
  return `View on ${name}`;
}

export function getOfferBadge(offer) {
  if (!offer) return { label: "Price unavailable", className: "badge-demo" };
  if (offer.price_status === "unavailable" || offer.is_unavailable || offer.price == null) {
    return { label: "Price unavailable", className: "badge-demo" };
  }
  if (offer.price_status === "expired" || offer.is_expired) {
    return { label: "Expired Price", className: "badge-demo" };
  }
  if (offer.price_status === "mismatch" || offer.match_confidence === "mismatch") {
    return { label: "No exact match found.", className: "badge-demo" };
  }
  if (offer.is_demo || offer.price_status === "demo_estimate") {
    return { label: "Demo Estimate", className: "badge-demo" };
  }
  return {
    label: offer.source_label || "Official API",
    className: "badge-live",
  };
}

export function getMatchBadge(offer) {
  if (!offer || !offer.match_label) return null;
  if (offer.match_confidence === "high" || offer.exact_match) {
    return {
      label: offer.match_label || "Exact Match",
      className: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200/80",
    };
  }
  if (offer.match_confidence === "demo") {
    return {
      label: "Demo Estimate",
      className: "bg-amber-50 text-amber-800 ring-1 ring-amber-200/80",
    };
  }
  if (offer.match_confidence === "mismatch") {
    return {
      label: "No exact match found.",
      className: "bg-rose-50 text-rose-700 ring-1 ring-rose-200/80",
    };
  }
  return {
    label: offer.match_label,
    className: "bg-slate-100 text-slate-600 ring-1 ring-slate-200",
  };
}

export function computeVerifiedSavings(item) {
  if (!item) return { amount: 0, highest: null, basis: "none" };
  const verified = (item.offers || []).filter(
    (o) =>
      !o.is_demo &&
      !o.is_expired &&
      !o.is_unavailable &&
      o.price_status !== "demo_estimate" &&
      o.price_status !== "expired" &&
      o.price_status !== "unavailable" &&
      o.price_status !== "mismatch" &&
      o.total_price != null &&
      String(o.availability || "").toLowerCase() === "in stock"
  );
  if (verified.length >= 2) {
    const totals = verified.map((o) => Number(o.total_price));
    const minTotal = Math.min(...totals);
    const maxTotal = Math.max(...totals);
    if (maxTotal > minTotal) {
      return {
        amount: Math.round((maxTotal - minTotal) * 100) / 100,
        highest: maxTotal,
        basis: "verified_offers",
      };
    }
  }
  if (Number(item.verified_savings || 0) > 0 && item.savings_basis !== "none") {
    return {
      amount: Number(item.verified_savings),
      highest: null,
      basis: item.savings_basis || "verified",
    };
  }
  return { amount: 0, highest: null, basis: "none" };
}
