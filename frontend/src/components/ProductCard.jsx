import { Link } from "react-router-dom";
import { formatPrice } from "../lib/api";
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
  const isDemoOffer = platformOffer
    ? platformOffer.is_demo
    : product.best_deal_is_demo;
  const dealUrl = platformOffer
    ? platformOffer.product_url
    : product.best_deal_url;

  const hasVerifiedDiscount = Boolean(
    product.mrp && Number(product.mrp) > Number(displayPrice)
  );
  const discountPct = hasVerifiedDiscount
    ? Math.round(((Number(product.mrp) - Number(displayPrice)) / Number(product.mrp)) * 100)
    : 0;

  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-sm transition duration-200 hover:-translate-y-1 hover:border-brand/30 hover:shadow-soft">
      <Link
        to={`/products/${product.id}`}
        className="relative flex aspect-[4/3] w-full items-center justify-center overflow-hidden bg-slate-50 p-4"
        aria-label={`View details for ${product.name}`}
      >
        <ProductImage
          src={product.image_url}
          alt={product.name}
          className="h-full w-full object-contain transition duration-300 group-hover:scale-105"
        />

        {discountPct > 0 && (
          <span className="absolute left-3 top-3 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[11px] font-bold text-white shadow">
            {discountPct}% OFF
          </span>
        )}
        {product.is_trending && (
          <span className="absolute right-3 top-3 rounded-full bg-brand px-2.5 py-0.5 text-[11px] font-bold text-white shadow">
            Trending
          </span>
        )}
      </Link>

      <div className="flex flex-1 flex-col p-5">
        <div className="flex items-center justify-between gap-2">
          <p className="text-xs font-semibold uppercase tracking-wider text-brand">
            {product.category}
          </p>
          {product.rating != null && (
            <span className="rounded-md bg-amber-50 px-2 py-0.5 text-xs font-bold text-amber-700 ring-1 ring-amber-200">
              ★ {product.rating}
            </span>
          )}
        </div>

        <h3 className="mt-2 line-clamp-2 text-base font-bold text-slate-900">
          <Link to={`/products/${product.id}`} className="hover:text-brand">
            {product.name}
          </Link>
        </h3>

        {product.brand && (
          <p className="mt-0.5 text-xs font-medium text-slate-400">
            {product.brand}
            {product.model_number ? ` · ${product.model_number}` : ""}
          </p>
        )}

        {/* Platform logo & name */}
        {displayMerchantName && (
          <div className="mt-2.5 flex flex-wrap items-center gap-2 rounded-xl bg-slate-50 px-2.5 py-1.5 ring-1 ring-slate-100">
            <PlatformLogo
              slug={displayMerchantSlug}
              name={displayMerchantName}
              size="xs"
              showName={Boolean(platformOffer)}
            />
            {!platformOffer && (
              <span className="text-xs font-medium text-emerald-700">
                Best offer on {displayMerchantName}
              </span>
            )}
            {isDemoOffer && (
              <span className="ml-auto rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold text-slate-500 ring-1 ring-slate-200">
                Demo
              </span>
            )}
          </div>
        )}

        {/* Current price, verified MRP & delivery */}
        <div className="mt-3 flex flex-wrap items-baseline gap-2">
          <span className="text-xl font-extrabold text-slate-900">
            {formatPrice(displayPrice)}
          </span>
          {hasVerifiedDiscount && (
            <span className="text-xs text-slate-400 line-through">
              {formatPrice(product.mrp)}
            </span>
          )}
          {platformOffer && (
            <span className="text-[11px] font-medium text-slate-500">
              {platformOffer.delivery_charge > 0
                ? `(incl. ${formatPrice(platformOffer.delivery_charge)} delivery)`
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
                View Deal ↗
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

          <div className="flex items-center justify-between gap-2 pt-1 text-xs">
            <Link
              to={`/products/${product.id}`}
              className="font-semibold text-slate-500 hover:text-brand"
            >
              Details &amp; History
            </Link>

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
