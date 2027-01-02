import { Link } from "react-router-dom";
import { formatPrice } from "../lib/api";
import { getOfferUrlLabel, getTimestampLabel, isTimestampStale } from "../lib/offerMeta";
import PlatformLogo from "./PlatformLogo";
import ProductImage from "./ProductImage";

export default function ProductCard({
  product,
  activePlatform = null,
  onEnquiry,
  onWishlist,
  wishlisted = false,
  onToggleCompare,
  compared = false,
}) {
  const platformOffer =
    activePlatform && activePlatform !== "all" ? product.platform_offer : null;

  const displayPrice = platformOffer
    ? platformOffer.total_price
    : product.lowest_total_price || product.price;

  const displayMerchantSlug = platformOffer
    ? platformOffer.merchant_slug
    : product.best_merchant_slug;
  const displayMerchantName = platformOffer
    ? platformOffer.merchant_name
    : product.best_merchant;
  const isDemoOffer = Boolean(
    platformOffer
      ? platformOffer.is_demo || platformOffer.price_status === "demo_estimate"
      : product.best_deal_is_demo || product.best_deal_label === "Demo Estimate"
  );
  const sourceLabel = platformOffer
    ? platformOffer.source_label || (isDemoOffer ? "Demo Estimate" : "Official API")
    : product.best_deal_label || (isDemoOffer ? "Demo Estimate" : null);
  const dealUrl = platformOffer
    ? platformOffer.product_url
    : product.best_deal_url;

  const isPriceUnavailable = Boolean(
    platformOffer ? platformOffer.is_unavailable || platformOffer.total_price == null : product.price_unavailable
  );
  const isExpiredOffer = Boolean(
    platformOffer
      ? platformOffer.is_expired || platformOffer.price_status === "expired"
      : product.best_deal_is_expired
  );
  const dealUrlLabel = platformOffer
    ? getOfferUrlLabel(platformOffer, displayMerchantName)
    : product.best_deal_url_label ||
      (product.best_deal_is_search_url && displayMerchantName
        ? `Search on ${displayMerchantName}`
        : "View Deal");
  const rawLastUpdated = platformOffer
    ? platformOffer.last_updated
    : product.best_deal_last_updated;
  const isTimestampOutdated = Boolean(
    isExpiredOffer || isTimestampStale(rawLastUpdated)
  );
  const timestampLabel = getTimestampLabel(rawLastUpdated, {
    isDemo: isDemoOffer,
    isExpired: isExpiredOffer,
    isUnavailable: isPriceUnavailable,
  });
  const matchLabel = platformOffer ? platformOffer.match_label : product.best_deal_match_label;

  const hasVerifiedDiscount = Boolean(
    !isPriceUnavailable &&
    !isDemoOffer &&
    !isExpiredOffer &&
    product.mrp &&
    Number(product.mrp) > Number(displayPrice)
  );
  const discountPct = hasVerifiedDiscount
    ? Math.round(((Number(product.mrp) - Number(displayPrice)) / Number(product.mrp)) * 100)
    : 0;

  const verifiedOfferPrices = (product.available_platforms || [])
    .filter(
      (o) =>
        !o.is_demo &&
        !o.is_expired &&
        !o.is_unavailable &&
        o.total_price != null &&
        String(o.availability || "").toLowerCase() === "in stock"
    )
    .map((o) => Number(o.total_price))
    .filter((n) => n > 0);
  const highestVerifiedOffer = verifiedOfferPrices.length > 1 ? Math.max(...verifiedOfferPrices) : 0;
  const savingsVsHighest =
    !platformOffer && !isDemoOffer && highestVerifiedOffer > Number(displayPrice)
      ? Math.round(highestVerifiedOffer - Number(displayPrice))
      : 0;

  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm transition-all duration-200 hover:-translate-y-1 hover:border-brand/35 hover:shadow-lift">
      <Link
        to={`/products/${product.id}`}
        className="relative flex aspect-[4/3] w-full items-center justify-center overflow-hidden bg-gradient-to-b from-slate-50 to-violet-50/30 p-4"
        aria-label={`View details for ${product.name}`}
      >
        <ProductImage
          src={product.image_url}
          alt={product.name}
          className="h-full w-full object-contain transition duration-300 group-hover:scale-105"
        />

        {discountPct > 0 && (
          <span className="absolute left-3 top-3 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[11px] font-bold text-white shadow-sm">
            {discountPct}% OFF
          </span>
        )}
        {product.is_trending && (
          <span className="absolute right-3 top-3 rounded-full bg-gradient-to-r from-brand to-indigo-600 px-2.5 py-0.5 text-[11px] font-bold text-white shadow-sm">
            Trending
          </span>
        )}
        {product.offer_count > 1 && !platformOffer && (
          <span className="absolute bottom-2.5 right-2.5 rounded-full bg-white/95 px-2.5 py-0.5 text-[10px] font-bold text-slate-700 shadow-sm ring-1 ring-slate-200/80 backdrop-blur">
            {product.offer_count} stores
          </span>
        )}
      </Link>

      <div className="flex flex-1 flex-col p-5">
        <div className="flex items-center justify-between gap-2">
          <p className="truncate text-[11px] font-bold uppercase tracking-wider text-brand">
            {product.category}
          </p>
          {product.rating != null && (
            <span className="shrink-0 rounded-md bg-amber-50 px-2 py-0.5 text-xs font-bold text-amber-700 ring-1 ring-amber-200/80">
              ★ {product.rating}
            </span>
          )}
        </div>

        <h3 className="mt-2 line-clamp-2 text-[15px] font-bold leading-snug text-slate-900">
          <Link to={`/products/${product.id}`} className="transition hover:text-brand">
            {product.name}
          </Link>
        </h3>

        {product.brand && (
          <p className="mt-0.5 truncate text-xs font-medium text-slate-400">
            {product.brand}
            {product.model_number ? ` · ${product.model_number}` : ""}
          </p>
        )}

        {/* Platform logo & comparison highlight */}
        {(displayMerchantName || isDemoOffer) && (
          <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl bg-slate-50/90 px-2.5 py-2 ring-1 ring-slate-100">
            {displayMerchantName && (
              <PlatformLogo
                slug={displayMerchantSlug}
                name={displayMerchantName}
                size="xs"
                showName={Boolean(platformOffer)}
              />
            )}
            {displayMerchantName && !platformOffer && (
              <span
                className={`text-xs font-semibold ${
                  isDemoOffer || isExpiredOffer || isPriceUnavailable
                    ? "text-amber-800"
                    : "text-emerald-700"
                }`}
              >
                {isPriceUnavailable
                  ? `Price unavailable on ${displayMerchantName}`
                  : isExpiredOffer
                  ? `Last listed on ${displayMerchantName}`
                  : isDemoOffer
                  ? `Lowest estimate on ${displayMerchantName}`
                  : `Best offer on ${displayMerchantName}`}
              </span>
            )}
            {sourceLabel && (
              <span
                className={`ml-auto rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                  isDemoOffer || isExpiredOffer || isPriceUnavailable
                    ? "bg-amber-50 text-amber-800 ring-1 ring-amber-200/80"
                    : "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200/80"
                }`}
              >
                {isPriceUnavailable
                  ? "Price unavailable"
                  : isExpiredOffer
                  ? "Expired Price"
                  : isDemoOffer
                  ? "Demo Estimate"
                  : sourceLabel}
              </span>
            )}
          </div>
        )}

        {((matchLabel && !isDemoOffer) || timestampLabel) && (
          <div className="mt-1.5 flex flex-wrap items-center justify-between gap-1 text-[10px]">
            {matchLabel && !isDemoOffer && (
              <span className="text-slate-400">Match: {matchLabel}</span>
            )}
            {timestampLabel && (
              <span
                className={`ml-auto ${
                  isDemoOffer || isTimestampOutdated
                    ? "font-medium text-amber-700"
                    : "text-slate-400"
                }`}
              >
                {timestampLabel}
              </span>
            )}
          </div>
        )}

        {/* Current price, verified MRP, savings & delivery */}
        <div className="mt-3 flex flex-wrap items-baseline gap-2">
          <span className={`text-xl font-extrabold ${isPriceUnavailable ? "text-slate-500 text-base" : "text-slate-900"}`}>
            {isPriceUnavailable ? "Price unavailable" : formatPrice(displayPrice)}
          </span>
          {hasVerifiedDiscount && (
            <span className="text-xs text-slate-400 line-through">
              {formatPrice(product.mrp)}
            </span>
          )}
          {savingsVsHighest > 0 && (
            <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
              Save {formatPrice(savingsVsHighest)}
            </span>
          )}
          {platformOffer && !isPriceUnavailable && (
            <span className="text-[11px] font-medium text-slate-500">
              {platformOffer.delivery_charge > 0
                ? `(incl. ${formatPrice(platformOffer.delivery_charge)} delivery)`
                : platformOffer.delivery_known === false
                ? "Delivery est."
                : "Free delivery"}
            </span>
          )}
        </div>

        <div className="mt-auto space-y-2 pt-4">
          <div className="flex gap-2">
            {dealUrl ? (
              <a
                href={dealUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="btn-primary flex-1 py-2 text-xs"
              >
                {dealUrlLabel} ↗
              </a>
            ) : (
              <Link
                to={`/products/${product.id}`}
                className="btn-primary flex-1 py-2 text-xs"
              >
                View Deal
              </Link>
            )}

            {onToggleCompare ? (
              <button
                type="button"
                onClick={() => onToggleCompare(product)}
                className={`rounded-xl px-3 py-2 text-xs font-semibold transition ${
                  compared
                    ? "bg-violet-100 text-brand ring-1 ring-brand/40"
                    : "btn-secondary"
                }`}
              >
                {compared ? "✓ Compared" : "+ Add to Compare"}
              </button>
            ) : (
              <Link
                to={`/compare?ids=${product.id}`}
                className="btn-secondary px-3 py-2 text-xs"
              >
                Add to Compare
              </Link>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 text-xs">
            <div className="flex items-center gap-3">
              <Link
                to={`/products/${product.id}`}
                className="font-semibold text-slate-500 transition hover:text-brand"
              >
                Details
              </Link>
              <Link
                to={`/products/${product.id}#price-alert`}
                className="font-semibold text-violet-700 transition hover:text-brand hover:underline"
              >
                Set Price Alert
              </Link>
            </div>

            <div className="flex items-center gap-3">
              {onWishlist && (
                <button
                  type="button"
                  onClick={() => onWishlist(product)}
                  className={`font-semibold transition ${
                    wishlisted ? "text-rose-600" : "text-slate-500 hover:text-brand"
                  }`}
                >
                  {wishlisted ? "♥ Saved" : "♡ Wishlist"}
                </button>
              )}
              {onEnquiry && (
                <button
                  type="button"
                  onClick={() => onEnquiry(product)}
                  className="font-semibold text-brand hover:underline"
                >
                  Send Enquiry
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </article>
  );
}
