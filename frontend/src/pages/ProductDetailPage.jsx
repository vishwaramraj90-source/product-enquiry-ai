import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import EnquiryModal from "../components/EnquiryModal";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import PlatformLogo from "../components/PlatformLogo";
import PriceHistoryChart from "../components/PriceHistoryChart";
import ProductImage from "../components/ProductImage";
import { api, errorMessage, formatPrice } from "../lib/api";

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
  const [actionMsg, setActionMsg] = useState("");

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
        setActionMsg("Removed from wishlist.");
      } else {
        await api.post("/wishlist", { product_id: id });
        setWishlisted(true);
        setActionMsg("Saved to your wishlist.");
      }
    } catch (err) {
      setActionMsg(errorMessage(err, "Could not update wishlist."));
    }
  }

  async function createPriceAlert(event) {
    event.preventDefault();
    if (!isUserAuthenticated) {
      navigate("/login", { state: { from: `/products/${id}` } });
      return;
    }
    try {
      const { data } = await api.post("/alerts", {
        product_id: id,
        target_price: Number(targetPrice),
      });
      setActionMsg(
        data.alert?.status === "triggered"
          ? "Alert created and immediately matched current lowest price!"
          : `Price alert set for ${formatPrice(targetPrice)}.`
      );
    } catch (err) {
      setActionMsg(errorMessage(err, "Could not create price alert."));
    }
  }

  const offers = [...(compareData?.offers || product?.offers || [])].sort((a, b) =>
    offerSort === "asc"
      ? Number(a.total_price) - Number(b.total_price)
      : Number(b.total_price) - Number(a.total_price)
  );
  const bestDeal = compareData?.best_verified_deal || product?.best_verified_deal;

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
              <div className="flex aspect-square items-center justify-center rounded-2xl bg-slate-50 p-6">
                <ProductImage src={product.image_url} alt={product.name} className="h-full w-full object-contain" />
              </div>

              <div className="flex flex-col space-y-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="badge-brand">{product.category}</span>
                  {product.brand && <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">{product.brand}</span>}
                  {product.model_number && <span className="text-xs text-slate-400">Model: {product.model_number}</span>}
                </div>

                <h1 className="text-3xl font-extrabold text-slate-900">{product.name}</h1>

                <div className="flex flex-wrap items-baseline gap-3">
                  <span className="text-3xl font-extrabold text-brand">
                    {formatPrice(bestDeal?.total_price || product.price)}
                  </span>
                  {product.mrp && product.mrp > (bestDeal?.total_price || product.price) && (
                    <span className="text-base text-slate-400 line-through">
                      {formatPrice(product.mrp)}
                    </span>
                  )}
                  {compareData?.verified_savings > 0 && (
                    <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-700">
                      Save {formatPrice(compareData.verified_savings)}
                    </span>
                  )}
                  {bestDeal?.merchant_name && (
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600">
                      <span>Best on</span>
                      <PlatformLogo slug={bestDeal.merchant_slug} name={bestDeal.merchant_name} size="xs" />
                    </span>
                  )}
                </div>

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
                          className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                            selectedVariant === v
                              ? "bg-brand text-white"
                              : "border border-slate-200 bg-white text-slate-700"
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
                <form onSubmit={createPriceAlert} className="rounded-xl border border-violet-100 bg-violet-50/70 p-4 space-y-2">
                  <p className="text-xs font-bold uppercase tracking-wider text-brand">
                    Set Target Price Alert
                  </p>
                  <div className="flex gap-2">
                    <input
                      type="number"
                      min="1"
                      step="1"
                      required
                      value={targetPrice}
                      onChange={(e) => setTargetPrice(e.target.value)}
                      className="input flex-1 bg-white"
                      aria-label="Target price in INR"
                    />
                    <button type="submit" className="btn-primary">
                      Notify Me
                    </button>
                  </div>
                </form>

                {actionMsg && (
                  <p className="rounded-lg bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-800">
                    {actionMsg}
                  </p>
                )}
              </div>
            </section>

            {/* MERCHANT OFFERS TABLE */}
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

              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Platform</th>
                      <th className="px-4 py-3">Variant</th>
                      <th className="px-4 py-3">Price</th>
                      <th className="px-4 py-3">Discount</th>
                      <th className="px-4 py-3">Delivery</th>
                      <th className="px-4 py-3">Total Price</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {offers.map((o) => {
                      const isBest =
                        bestDeal &&
                        o.merchant_slug === bestDeal.merchant_slug &&
                        o.variant_key === (bestDeal.variant_key || o.variant_key);
                      const discountPct =
                        product.mrp && Number(product.mrp) > Number(o.total_price)
                          ? Math.round(((Number(product.mrp) - Number(o.total_price)) / Number(product.mrp)) * 100)
                          : 0;
                      return (
                        <tr key={`${o.merchant_slug}-${o.variant_key}`} className={isBest ? "bg-emerald-50/40" : ""}>
                          <td className="px-4 py-3 font-bold text-slate-900">
                            <div className="flex flex-wrap items-center gap-2">
                              <PlatformLogo slug={o.merchant_slug} name={o.merchant_name} size="sm" />
                              {isBest && (
                                <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-extrabold text-white">
                                  BEST DEAL
                                </span>
                              )}
                              {o.is_demo && (
                                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                                  Demo Estimate
                                </span>
                              )}
                            </div>
                          </td>
                          <td className="px-4 py-3 text-slate-600">{o.variant_key}</td>
                          <td className="px-4 py-3 text-slate-800">{formatPrice(o.price)}</td>
                          <td className="px-4 py-3 font-semibold text-emerald-700">
                            {discountPct > 0 ? `${discountPct}% OFF` : "—"}
                          </td>
                          <td className="px-4 py-3 text-slate-600">
                            {o.delivery_charge > 0 ? formatPrice(o.delivery_charge) : "Free"}
                          </td>
                          <td className="px-4 py-3 font-extrabold text-brand">{formatPrice(o.total_price)}</td>
                          <td className="px-4 py-3 text-xs font-semibold text-slate-700">{o.availability}</td>
                          <td className="px-4 py-3 text-right">
                            {o.product_url ? (
                              <a
                                href={o.product_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="btn-secondary py-1.5 text-xs"
                              >
                                Visit Store ↗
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
                      <div key={k} className="flex justify-between py-2">
                        <dt className="font-medium text-slate-500">{k}</dt>
                        <dd className="font-semibold text-slate-900">{String(v)}</dd>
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
