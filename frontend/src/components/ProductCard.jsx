import { Link } from "react-router-dom";
import { formatPrice } from "../lib/api";
import ProductImage from "./ProductImage";

export default function ProductCard({
  product,
  onEnquiry,
  onWishlist,
  wishlisted = false,
  onToggleCompare,
  compared = false,
}) {
  const bestPrice = product.lowest_total_price || product.price;

  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-sm transition duration-200 hover:-translate-y-1 hover:shadow-soft">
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

        {product.discount_pct > 0 && (
          <span className="absolute left-3 top-3 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[11px] font-bold text-white shadow">
            {product.discount_pct}% OFF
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

        <p className="mt-2 line-clamp-2 min-h-10 text-xs leading-5 text-slate-500">
          {product.description || "Compare verified offers across platforms."}
        </p>

        <div className="mt-4 flex items-baseline gap-2">
          <span className="text-xl font-extrabold text-slate-900">
            {formatPrice(bestPrice)}
          </span>
          {product.mrp && product.mrp > bestPrice && (
            <span className="text-xs text-slate-400 line-through">
              {formatPrice(product.mrp)}
            </span>
          )}
        </div>

        {product.best_merchant && (
          <p className="mt-1 text-xs font-medium text-emerald-700">
            Best offer on {product.best_merchant}
          </p>
        )}

        <div className="mt-auto space-y-2 pt-4">
          <div className="flex gap-2">
            <Link
              to={`/products/${product.id}`}
              className="btn-primary flex-1 py-2 text-xs"
            >
              Compare Prices
            </Link>
            {onEnquiry && (
              <button
                type="button"
                onClick={() => onEnquiry(product)}
                className="btn-secondary px-3 py-2 text-xs"
              >
                Send Enquiry
              </button>
            )}
          </div>

          {(onWishlist || onToggleCompare) && (
            <div className="flex items-center justify-between gap-2 pt-1 text-xs">
              {onWishlist && (
                <button
                  type="button"
                  onClick={() => onWishlist(product)}
                  className={`font-semibold transition ${
                    wishlisted ? "text-rose-600" : "text-slate-500 hover:text-brand"
                  }`}
                >
                  {wishlisted ? "♥ Wishlisted" : "♡ Wishlist"}
                </button>
              )}
              {onToggleCompare && (
                <button
                  type="button"
                  onClick={() => onToggleCompare(product)}
                  className={`font-semibold transition ${
                    compared ? "text-brand" : "text-slate-500 hover:text-brand"
                  }`}
                >
                  {compared ? "✓ In Compare" : "+ Compare"}
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </article>
  );
}
