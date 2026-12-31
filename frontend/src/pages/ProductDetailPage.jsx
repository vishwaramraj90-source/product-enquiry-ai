import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import EnquiryModal from "../components/EnquiryModal";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import PlatformLogo from "../components/PlatformLogo";
import PriceHistoryChart from "../components/PriceHistoryChart";
import ProductImage from "../components/ProductImage";
import { api, errorMessage, formatPrice } from "../lib/api";
import {
  formatUpdatedAt,
  getMatchBadge,
  getOfferBadge,
  getOfferUrlLabel,
} from "../lib/offerMeta";

export default function ProductDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { isUserAuthenticated } = useAuth();

  const [product, setProduct] = useState(null);
  const [compareData, setCompareData] = useState(null);
  const [history, setHistory] = useState(null);
  const [trendAnalysis, setTrendAnalysis] = useState(null);
  const [sentiment, setSentiment] = useState(null);
  const [selectedVariant, setSelectedVariant] = useState("");
  const [offerSort, setOfferSort] = useState("asc");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [enquiryOpen, setEnquiryOpen] = useState(false);

  const [wishlisted, setWishlisted] = useState(false);
  const [targetPrice, setTargetPrice] = useState("");
  const [alertSubmitting, setAlertSubmitting] = useState(false);
  const [actionMsg, setActionMsg] = useState("");
  const [actionType, setActionType] = useState("success");
  const alertLockRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError("");
      try {
        const [prodRes, cmpRes, trendRes, sentRes] = await Promise.all([
          api.get(`/products/${id}`),
          api.get(`/products/${id}/compare`),
          api.get(`/ai/trends/${id}`),
          api.post("/ai/sentiment", { product_id: id }).catch(() => null),
        ]);
        if (cancelled) return;
        const p = prodRes.data.product;
        setProduct(p);
        setCompareData(cmpRes.data);
        setHistory(trendRes.data.history);
        setTrendAnalysis(trendRes.data.analysis);
        setSentiment(sentRes ? sentRes.data : null);
        setTargetPrice(String(Math.max(1, Math.round((p.lowest_total_price || p.price) * 0.9))));
        if (p.variants?.length) setSelectedVariant(p.variants[0]);
      } catch (err) {
        if (!cancelled) setError(errorMessage(err, "Unable to load product details."));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id]);

  useEffect(() => {
    if (!isUserAuthenticated || !id) return;
    api.post(`/user/recently-viewed/${id}`).catch(() => {});
    api
      .get("/wishlist")
      .then((res) => setWishlisted((res.data.items || []).some((i) => i.product_id === id)))
      .catch(() => {});
  }, [isUserAuthenticated, id]);

  async function handleVariantChange(variant) {
    setSelectedVariant(variant);
    try {
      const { data } = await api.get(`/products/${id}/compare`, {
        params: { variant },
      });
      if (data.offers?.length) {
        setCompareData(data);
        const lowest = data.best_verified_deal?.total_price || data.lowest_total_price;
        if (lowest) {
          setTargetPrice(String(Math.max(1, Math.round(lowest * 0.9))));
        }
      }
    } catch {
      // Keep existing offers if variant filter has none.
    }
  }

  async function toggleWishlist() {
    if (!isUserAuthenticated) {
      navigate("/login", { state: { from: `/products/${id}` } });
      return;
    }
    try {
      if (wishlisted) {
        await api.delete(`/wishlist/${id}`);
        setWishlisted(false);
        setActionType("success");
        setActionMsg("Removed from wishlist.");
      } else {
        await api.post("/wishlist", { product_id: id });
        setWishlisted(true);
        setActionType("success");
        setActionMsg("Saved to your wishlist.");
      }
    } catch (err) {
      setActionType("error");
      setActionMsg(errorMessage(err, "Could not update wishlist."));
    }
  }

  async function createPriceAlert(event) {
    event.preventDefault();
    if (!isUserAuthenticated) {
      navigate("/login", { state: { from: `/products/${id}#price-alert` } });
      return;
    }
    if (alertLockRef.current || alertSubmitting) return;
    alertLockRef.current = true;
    setAlertSubmitting(true);
    try {
      const payload = {
        product_id: id,
        target_price: Number(targetPrice),
      };
      if (selectedVariant) payload.variant_key = selectedVariant;
      const { data } = await api.post("/alerts", payload);
      setActionType("success");
      setActionMsg(
        data.alert?.status === "triggered"
          ? "Alert created and immediately matched current lowest price!"
          : `Price alert set for ${formatPrice(targetPrice)}${selectedVariant ? ` (${selectedVariant})` : ""}.`
      );
    } catch (err) {
      setActionType("error");
      if (err.response?.status === 409) {
        setActionMsg(
          err.response?.data?.error ||
            "An active price alert already exists for this product, variant, and target price."
        );
      } else {
        setActionMsg(errorMessage(err, "Could not create price alert."));
      }
    } finally {
      alertLockRef.current = false;
      setAlertSubmitting(false);
    }
  }

  const offers = [...(compareData?.offers || product?.offers || [])].sort((a, b) => {
    const aVal = a.total_price != null ? Number(a.total_price) : Number.POSITIVE_INFINITY;
    const bVal = b.total_price != null ? Number(b.total_price) : Number.POSITIVE_INFINITY;
    return offerSort === "asc" ? aVal - bVal : bVal - aVal;
  });
  const cheapestVerified = compareData?.cheapest_verified_offer || product?.cheapest_verified_offer || null;
  const bestDeal = compareData?.best_verified_deal || product?.best_verified_deal;
  const coverage = compareData?.marketplace_coverage || product?.marketplace_coverage || [];
  const verifiedTotals = offers
    .filter(
      (o) =>
        !o.is_demo &&
        !o.is_expired &&
        !o.is_unavailable &&
        o.total_price != null &&
        String(o.availability || "").toLowerCase() === "in stock"
    )
    .map((o) => Number(o.total_price));
  const highestVerified = verifiedTotals.length > 1 ? Math.max(...verifiedTotals) : 0;
  const bestTotal = bestDeal?.total_price != null ? Number(bestDeal.total_price) : Number(product?.price || 0);
  const priceUnavailable = Boolean(compareData?.price_unavailable || product?.price_unavailable);
  const savingsVsHighest =
    cheapestVerified && highestVerified > Number(cheapestVerified.total_price)
      ? highestVerified - Number(cheapestVerified.total_price)
      : 0;

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      <main className="mx-auto max-w-7xl px-5 py-10">
        {loading ? (
          <div className="card p-12 text-center text-sm text-slate-500">Loading product...</div>
        ) : error ? (
          <div className="card border border-red-200 bg-red-50 p-8 text-center text-sm text-red-700">
            {error}
          </div>
        ) : product ? (
          <div className="space-y-8">
            <nav className="text-xs text-slate-500">
              <Link to="/" className="hover:text-brand">Home</Link> /{" "}
              <Link to={`/search?category=${encodeURIComponent(product.category)}`} className="hover:text-brand">
                {product.category}
              </Link>{" "}
              / <span className="font-semibold text-slate-700">{product.name}</span>
            </nav>

            {/* HERO DETAIL CARD */}
            <section className="card grid gap-8 lg:grid-cols-2">
              <div className="flex aspect-square items-center justify-center rounded-2xl bg-gradient-to-b from-slate-50 to-violet-50/40 p-6 ring-1 ring-slate-100">
                <ProductImage src={product.image_url} alt={product.name} className="h-full w-full object-contain" />
              </div>

              <div className="flex flex-col space-y-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="badge-brand">{product.category}</span>
                  {product.brand && (
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                      {product.brand}
                    </span>
                  )}
                  {product.model_number && (
                    <span className="text-xs text-slate-400">Model: {product.model_number}</span>
                  )}
                  {product.rating != null && (
                    <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-bold text-amber-700 ring-1 ring-amber-200">
                      ★ {product.rating}
                    </span>
                  )}
                </div>

                <h1 className="text-3xl font-extrabold text-slate-900">{product.name}</h1>

                <div className="flex flex-wrap items-baseline gap-3">
                  <span className={`text-3xl font-extrabold ${priceUnavailable ? "text-slate-500 text-2xl" : "text-brand"}`}>
                    {priceUnavailable ? "Price unavailable" : formatPrice(bestTotal)}
                  </span>
                  {!priceUnavailable && !bestDeal?.is_demo && product.mrp && product.mrp > bestTotal && (
                    <span className="text-base text-slate-400 line-through">
                      {formatPrice(product.mrp)}
                    </span>
                  )}
                  {(savingsVsHighest > 0 || (compareData?.verified_savings > 0 && compareData?.savings_basis !== "none")) && (
                    <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-700">
                      Save {formatPrice(savingsVsHighest > 0 ? savingsVsHighest : compareData.verified_savings)}
                      {savingsVsHighest > 0 ? " vs highest verified offer" : " (verified)"}
                    </span>
                  )}
                </div>

                {bestDeal?.merchant_name && (
                  <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-600">
                    <span>{cheapestVerified ? "Cheapest verified on" : "Lowest listed on"}</span>
                    <PlatformLogo slug={bestDeal.merchant_slug} name={bestDeal.merchant_name} size="xs" />
                    <span className={getOfferBadge(bestDeal).className}>
                      {getOfferBadge(bestDeal).label}
                    </span>
                    {bestDeal.last_updated && (
                      <span className="ml-auto text-[11px] text-slate-400">
                        Updated {formatUpdatedAt(bestDeal.last_updated)}
                      </span>
                    )}
                  </div>
                )}

                <p className="text-sm leading-6 text-slate-600">
                  {product.description || "Compare verified offers across shopping platforms."}
                </p>

                {product.variants?.length > 0 && (
                  <div>
                    <p className="mb-1.5 text-xs font-bold uppercase text-slate-500">Variants</p>
                    <div className="flex flex-wrap gap-2">
                      {product.variants.map((v) => (
                        <button
                          key={v}
                          type="button"
                          onClick={() => handleVariantChange(v)}
                          className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                            selectedVariant === v
                              ? "bg-brand text-white shadow-sm"
                              : "border border-slate-200 bg-white text-slate-700 hover:border-brand/40"
                          }`}
                        >
                          {v}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <div className="flex flex-wrap gap-3 pt-2">
                  <button
                    type="button"
                    onClick={() => setEnquiryOpen(true)}
                    className="btn-primary flex-1"
                  >
                    Send Product Enquiry
                  </button>
                  <button
                    type="button"
                    onClick={toggleWishlist}
                    className="btn-secondary"
                  >
                    {wishlisted ? "♥ Wishlisted" : "♡ Add to Wishlist"}
                  </button>
                  <Link to={`/compare?ids=${product.id}`} className="btn-secondary">
                    Compare
                  </Link>
                </div>

                {/* Price Alert Form */}
                <form
                  id="price-alert"
                  onSubmit={createPriceAlert}
                  className="rounded-xl border border-violet-200 bg-violet-50/70 p-4 space-y-2 scroll-mt-24"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs font-bold uppercase tracking-wider text-brand">
                      Set Target Price Alert
                    </p>
                    {selectedVariant && (
                      <span className="text-[11px] font-medium text-slate-500">
                        Variant: {selectedVariant}
                      </span>
                    )}
                  </div>
                  <div className="flex gap-2">
                    <input
                      type="number"
                      min="1"
                      step="0.01"
                      required
                      disabled={alertSubmitting}
                      value={targetPrice}
                      onChange={(e) => setTargetPrice(e.target.value)}
                      className="input flex-1 bg-white"
                      aria-label="Target price in INR"
                    />
                    <button type="submit" disabled={alertSubmitting} className="btn-primary">
                      {alertSubmitting ? "Saving..." : "Notify Me"}
                    </button>
                  </div>
                </form>

                {actionMsg && (
                  <p
                    className={`rounded-lg px-3 py-2 text-xs font-semibold ${
                      actionType === "error"
                        ? "bg-amber-50 text-amber-900 ring-1 ring-amber-200"
                        : "bg-emerald-50 text-emerald-800"
                    }`}
                  >
                    {actionMsg}
                  </p>
                )}
              </div>
            </section>

            {/* MERCHANT OFFERS SECTION */}
            <section className="card space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">Compare Platform Offers</h2>
                  <p className="text-xs text-slate-500">
                    Total price includes delivery charges where applicable.
                    {compareData?.contains_demo_offers &&
                      " Offers labeled Demo Estimate are simulated catalog estimates when live marketplace API keys are absent."}
                  </p>
                </div>
                <select
                  value={offerSort}
                  onChange={(e) => setOfferSort(e.target.value)}
                  aria-label="Sort platform offers"
                  className="input w-auto py-1.5 text-xs"
                >
                  <option value="asc">Sort: Lowest to Highest Price</option>
                  <option value="desc">Sort: Highest to Lowest Price</option>
                </select>
              </div>

              {/* Marketplace Coverage Summary (Amazon, Flipkart, Meesho, Myntra) */}
              {coverage.length > 0 && (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {coverage.map((entry) => {
                    const hasOffer = Boolean(entry.offer);
                    const badge = hasOffer ? getOfferBadge(entry.offer) : null;
                    return (
                      <div
                        key={entry.merchant_slug}
                        className={`rounded-xl border p-3 text-xs space-y-1.5 ${
                          entry.status === "verified"
                            ? "border-emerald-200 bg-emerald-50/40"
                            : entry.status === "demo_estimate"
                            ? "border-amber-200 bg-amber-50/40"
                            : "border-dashed border-slate-200 bg-slate-50/60"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <PlatformLogo slug={entry.merchant_slug} name={entry.merchant_name} size="xs" />
                          <span className={badge ? badge.className : "rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600"}>
                            {entry.status_label}
                          </span>
                        </div>
                        {hasOffer && entry.offer.total_price != null ? (
                          <p className="text-sm font-extrabold text-slate-900">
                            {formatPrice(entry.offer.total_price)}
                          </p>
                        ) : (
                          <p className="text-[11px] font-medium text-slate-500">
                            {entry.status === "price_unavailable" ? "Price unavailable" : "No exact match found."}
                          </p>
                        )}
                        {entry.search_url && (!hasOffer || entry.offer.is_search_url) && (
                          <a
                            href={entry.search_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-block font-semibold text-brand hover:underline"
                          >
                            {entry.search_label} ↗
                          </a>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Mobile offer cards */}
              <div className="space-y-3 md:hidden">
                {offers.map((o) => {
                  const isBest =
                    bestDeal &&
                    o.merchant_slug === bestDeal.merchant_slug &&
                    o.variant_key === (bestDeal.variant_key || o.variant_key);
                  const badge = getOfferBadge(o);
                  const matchBadge = getMatchBadge(o);
                  const urlLabel = getOfferUrlLabel(o);
                  const updatedAt = formatUpdatedAt(o.last_updated);
                  const isUnavailable = o.is_unavailable || o.price_status === "unavailable" || o.total_price == null;
                  return (
                    <div
                      key={`${o.merchant_slug}-${o.variant_key}`}
                      className={`rounded-xl border p-3.5 text-xs space-y-2 ${
                        isBest && !o.is_demo && !o.is_expired
                          ? "border-emerald-300 bg-emerald-50/50"
                          : "border-slate-200 bg-white"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <PlatformLogo slug={o.merchant_slug} name={o.merchant_name} size="sm" />
                          {isBest && (
                            <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-extrabold text-white">
                              {o.is_demo ? "LOWEST ESTIMATE" : "BEST VERIFIED"}
                            </span>
                          )}
                          <span className={badge.className}>{badge.label}</span>
                          {matchBadge && !o.is_demo && matchBadge.label !== badge.label && (
                            <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${matchBadge.className}`}>
                              {matchBadge.label}
                            </span>
                          )}
                        </div>
                        <span className={`text-base font-extrabold ${isUnavailable ? "text-slate-500 text-xs" : "text-brand"}`}>
                          {isUnavailable ? "Price unavailable" : formatPrice(o.total_price)}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2 text-slate-600">
                        <span>
                          {o.variant_key} ·{" "}
                          {isUnavailable
                            ? "Price unavailable"
                            : o.delivery_charge > 0
                            ? `+${formatPrice(o.delivery_charge)} delivery`
                            : o.delivery_known === false
                            ? "Delivery est."
                            : "Free delivery"}{" "}
                          · {o.availability}
                        </span>
                        {o.product_url && urlLabel && (
                          <a
                            href={o.product_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="font-bold text-brand hover:underline"
                          >
                            {urlLabel} ↗
                          </a>
                        )}
                      </div>
                      {updatedAt && (
                        <p className="text-[10px] text-slate-400">Updated {updatedAt}</p>
                      )}
                    </div>
                  );
                })}
              </div>

              {/* Desktop offers table */}
              <div className="hidden overflow-x-auto md:block">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Platform</th>
                      <th className="px-4 py-3">Variant</th>
                      <th className="px-4 py-3">Price</th>
                      <th className="px-4 py-3">Discount</th>
                      <th className="px-4 py-3">Delivery</th>
                      <th className="px-4 py-3">Total Price</th>
                      <th className="px-4 py-3">Status &amp; Updated</th>
                      <th className="px-4 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {offers.map((o) => {
                      const isBest =
                        bestDeal &&
                        o.merchant_slug === bestDeal.merchant_slug &&
                        o.variant_key === (bestDeal.variant_key || o.variant_key);
                      const badge = getOfferBadge(o);
                      const matchBadge = getMatchBadge(o);
                      const urlLabel = getOfferUrlLabel(o);
                      const updatedAt = formatUpdatedAt(o.last_updated);
                      const isUnavailable = o.is_unavailable || o.price_status === "unavailable" || o.total_price == null;
                      const discountPct =
                        !isUnavailable && !o.is_demo && !o.is_expired && product.mrp && Number(product.mrp) > Number(o.total_price)
                          ? Math.round(((Number(product.mrp) - Number(o.total_price)) / Number(product.mrp)) * 100)
                          : 0;
                      return (
                        <tr key={`${o.merchant_slug}-${o.variant_key}`} className={isBest && !o.is_demo ? "bg-emerald-50/40" : ""}>
                          <td className="px-4 py-3 font-bold text-slate-900">
                            <div className="flex flex-wrap items-center gap-2">
                              <PlatformLogo slug={o.merchant_slug} name={o.merchant_name} size="sm" />
                              {isBest && (
                                <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-extrabold text-white">
                                  {o.is_demo ? "BEST DEAL" : "BEST VERIFIED"}
                                </span>
                              )}
                              <span className={badge.className}>{badge.label}</span>
                              {matchBadge && !o.is_demo && matchBadge.label !== badge.label && (
                                <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${matchBadge.className}`}>
                                  {matchBadge.label}
                                </span>
                              )}
                            </div>
                          </td>
                          <td className="px-4 py-3 text-slate-600">{o.variant_key}</td>
                          <td className="px-4 py-3 text-slate-800">
                            {isUnavailable ? "Price unavailable" : formatPrice(o.price)}
                          </td>
                          <td className="px-4 py-3 font-semibold text-emerald-700">
                            {discountPct > 0 ? `${discountPct}% OFF` : "—"}
                          </td>
                          <td className="px-4 py-3 text-slate-600">
                            {isUnavailable
                              ? "—"
                              : o.delivery_charge > 0
                              ? formatPrice(o.delivery_charge)
                              : o.delivery_known === false
                              ? "Est."
                              : "Free"}
                          </td>
                          <td className={`px-4 py-3 font-extrabold ${isUnavailable ? "text-slate-500 text-xs" : "text-brand"}`}>
                            {isUnavailable ? "Price unavailable" : formatPrice(o.total_price)}
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-700">
                            <p className="font-semibold">{o.availability}</p>
                            {updatedAt && <p className="text-[10px] text-slate-400">{updatedAt}</p>}
                          </td>
                          <td className="px-4 py-3 text-right">
                            {o.product_url && urlLabel ? (
                              <a
                                href={o.product_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="btn-secondary whitespace-nowrap py-1.5 text-xs"
                              >
                                {urlLabel} ↗
                              </a>
                            ) : (
                              "—"
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>

            {/* PRICE HISTORY & AI INSIGHTS */}
            <div className="grid gap-6 lg:grid-cols-3">
              <section className="card lg:col-span-2 space-y-4">
                <div>
                  <h2 className="text-xl font-bold text-slate-900">Price History</h2>
                  {trendAnalysis && (
                    <p className="mt-1 text-sm text-slate-600">{trendAnalysis.recommendation}</p>
                  )}
                </div>
                <PriceHistoryChart history={history} />
              </section>

              <section className="card space-y-4">
                <h2 className="text-xl font-bold text-slate-900">Specs &amp; AI Analysis</h2>
                {sentiment && (
                  <div className="rounded-xl bg-violet-50 p-4 text-xs space-y-2">
                    <p className="font-bold text-brand">Review Sentiment: {sentiment.sentiment}</p>
                    <p className="text-slate-600">{sentiment.note}</p>
                    {sentiment.highlights?.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {sentiment.highlights.map((h) => (
                          <span key={h} className="rounded-full bg-white px-2.5 py-0.5 font-semibold text-emerald-700 ring-1 ring-emerald-200">
                            ✓ {h}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {Object.keys(product.specs || {}).length > 0 ? (
                  <dl className="divide-y divide-slate-100 text-xs">
                    {Object.entries(product.specs).map(([k, v]) => (
                      <div key={k} className="flex justify-between gap-3 py-2">
                        <dt className="font-medium text-slate-500">{k}</dt>
                        <dd className="text-right font-semibold text-slate-900">{String(v)}</dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="text-xs text-slate-500">
                    Detailed specifications can be requested via the Product Enquiry button above.
                  </p>
                )}
              </section>
            </div>
          </div>
        ) : null}
      </main>

      <Footer />
      <EnquiryModal product={enquiryOpen ? product : null} onClose={() => setEnquiryOpen(false)} />
    </div>
  );
}
