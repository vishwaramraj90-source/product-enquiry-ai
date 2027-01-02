import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import Chatbot from "../components/Chatbot";
import EnquiryModal from "../components/EnquiryModal";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import PlatformLogo, { PlatformShowcase } from "../components/PlatformLogo";
import ProductCard from "../components/ProductCard";
import { api, errorMessage, formatPrice } from "../lib/api";
import robot from "../assets/robot-assistant.jpeg";

function isDemoDeal(deal) {
  return Boolean(
    deal?.best_deal_is_demo ||
      deal?.best_verified_deal?.is_demo ||
      deal?.best_deal_label === "Demo Estimate"
  );
}

export default function Home() {
  const navigate = useNavigate();
  const { isUserAuthenticated } = useAuth();
  const [products, setProducts] = useState([]);
  const [trendingDeals, setTrendingDeals] = useState([]);
  const [bestDeals, setBestDeals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [search, setSearch] = useState(() => {
    try {
      return window.sessionStorage.getItem("pp_saved_search") || "";
    } catch {
      return "";
    }
  });
  const [category, setCategory] = useState("All");
  const [chatbotOpen, setChatbotOpen] = useState(false);
  const [enquiryProduct, setEnquiryProduct] = useState(null);
  const [compareIds, setCompareIds] = useState([]);
  const [wishlistIds, setWishlistIds] = useState([]);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const response = await api.get("/products");
      const list = response.data.products || [];
      setProducts(list);

      const [trendRes, bestRes] = await Promise.allSettled([
        api.get("/deals", { params: { type: "trending" } }),
        api.get("/deals", { params: { type: "best" } }),
      ]);
      if (trendRes.status === "fulfilled") {
        setTrendingDeals((trendRes.value.data.deals || []).slice(0, 4));
      }
      if (bestRes.status === "fulfilled") {
        setBestDeals((bestRes.value.data.deals || []).slice(0, 4));
      }
    } catch (error) {
      setLoadError(errorMessage(error, "Unable to load products."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    try {
      if (search.trim()) {
        window.sessionStorage.setItem("pp_saved_search", search);
      } else {
        window.sessionStorage.removeItem("pp_saved_search");
      }
    } catch {
      // Ignore storage errors in restricted contexts.
    }
  }, [search]);

  useEffect(() => {
    loadProducts();
  }, [loadProducts]);

  useEffect(() => {
    if (!isUserAuthenticated) {
      setWishlistIds([]);
      return;
    }
    api
      .get("/wishlist")
      .then((res) => setWishlistIds((res.data.items || []).map((i) => i.product_id)))
      .catch(() => {});
  }, [isUserAuthenticated]);

  const categories = useMemo(
    () => ["All", ...new Set(products.map((p) => p.category))],
    [products]
  );

  const categoryCounts = useMemo(() => {
    const counts = {};
    for (const p of products) {
      if (p.category) counts[p.category] = (counts[p.category] || 0) + 1;
    }
    return counts;
  }, [products]);

  const filteredProducts = useMemo(() => {
    const q = search.trim().toLowerCase();
    return products.filter((product) => {
      const matchesSearch =
        !q ||
        product.name.toLowerCase().includes(q) ||
        product.brand?.toLowerCase().includes(q) ||
        product.description?.toLowerCase().includes(q) ||
        product.category?.toLowerCase().includes(q);

      const matchesCategory =
        category === "All" || product.category === category;

      return matchesSearch && matchesCategory;
    });
  }, [products, search, category]);

  async function toggleWishlist(product) {
    if (!isUserAuthenticated) {
      navigate("/login", { state: { from: "/" } });
      return;
    }
    const exists = wishlistIds.includes(product.id);
    try {
      if (exists) {
        await api.delete(`/wishlist/${product.id}`);
        setWishlistIds((prev) => prev.filter((id) => id !== product.id));
      } else {
        await api.post("/wishlist", { product_id: product.id });
        setWishlistIds((prev) => [...prev, product.id]);
      }
    } catch {
      // Ignore transient toggle failures.
    }
  }

  function toggleCompare(product) {
    setCompareIds((prev) => {
      if (prev.includes(product.id)) return prev.filter((id) => id !== product.id);
      if (prev.length >= 4) return [...prev.slice(1), product.id];
      return [...prev, product.id];
    });
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      {/* HERO SECTION */}
      <section className="relative isolate overflow-hidden bg-gradient-to-br from-[#130b33] via-[#2b145e] to-[#5b21b6] px-5 py-14 text-white md:py-20">
        <div className="pointer-events-none absolute -left-24 top-10 h-80 w-80 rounded-full bg-violet-500/25 blur-3xl" />
        <div className="pointer-events-none absolute -right-20 bottom-0 h-96 w-96 rounded-full bg-indigo-400/20 blur-3xl" />
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_70%_20%,rgba(255,255,255,0.08),transparent_45%)]" />

        <div className="relative mx-auto grid max-w-7xl items-center gap-12 lg:grid-cols-2">
          <div className="animate-fade-in-up text-center lg:text-left">
            <span className="inline-flex items-center gap-2 rounded-full border border-violet-300/30 bg-white/10 px-4 py-1.5 text-xs font-semibold uppercase tracking-[0.2em] text-violet-100 backdrop-blur">
              <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_10px_#4ade80]" />
              PricePilot AI · Smart Price Comparison
            </span>

            <h1 className="mt-6 text-4xl font-extrabold leading-[1.1] tracking-tight sm:text-5xl lg:text-6xl">
              Find the Best Price
              <span className="mt-1 block bg-gradient-to-r from-violet-200 via-white to-indigo-200 bg-clip-text text-transparent">
                Before You Buy
              </span>
            </h1>

            <p className="mx-auto mt-5 max-w-xl text-base leading-7 text-violet-100/90 lg:mx-0">
              Compare prices across Amazon, Flipkart, Meesho &amp; Myntra, track real price history, set instant drop alerts, and get grounded AI buying advice.
            </p>

            {/* Quick Hero Smart Search */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                navigate(search.trim() ? `/search?q=${encodeURIComponent(search.trim())}` : "/compare");
              }}
              className="mx-auto mt-7 flex max-w-xl flex-col gap-2 rounded-2xl border border-white/20 bg-white/10 p-1.5 shadow-2xl backdrop-blur sm:flex-row lg:mx-0"
            >
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search products (e.g. Wireless Headphones), brands..."
                aria-label="Smart product search"
                className="flex-1 rounded-xl bg-white px-4 py-3 text-sm text-slate-900 shadow-sm focus:outline-none focus:ring-2 focus:ring-violet-300"
              />
              <button
                type="submit"
                className="rounded-xl bg-gradient-to-r from-violet-500 to-indigo-500 px-6 py-3 text-sm font-bold text-white shadow-lg transition hover:from-violet-400 hover:to-indigo-400 sm:bg-white sm:bg-none sm:text-brand sm:hover:bg-violet-50"
              >
                Compare Prices
              </button>
            </form>

            <div className="mt-3.5 flex flex-wrap items-center justify-center gap-2 text-xs lg:justify-start">
              <span className="text-violet-200/90">Try searching:</span>
              {["Bluetooth Headphones", "Gaming Mouse", "Denim Jacket"].map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => setSearch(sample)}
                  className="rounded-full border border-white/20 bg-white/10 px-3 py-1 text-[11px] font-semibold text-white transition hover:bg-white/20"
                >
                  {sample}
                </button>
              ))}
              {search.trim() && (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  className="rounded-full px-2 py-1 text-[11px] font-semibold text-violet-200 underline hover:text-white"
                >
                  Clear
                </button>
              )}
            </div>

            <div className="mt-7 flex flex-wrap justify-center gap-3 lg:justify-start">
              <button
                type="button"
                onClick={() => setChatbotOpen(true)}
                className="rounded-xl bg-white/15 px-5 py-2.5 text-sm font-semibold text-white ring-1 ring-white/25 backdrop-blur transition hover:bg-white/25"
              >
                Chat with PricePilot AI
              </button>
              <Link
                to="/assistant"
                className="rounded-xl border border-white/25 bg-transparent px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-white/10"
              >
                Open AI Assistant →
              </Link>
            </div>

            {/* Trust Stats Row */}
            <div className="mt-8 grid max-w-lg grid-cols-3 gap-4 border-t border-white/15 pt-6 text-center mx-auto lg:mx-0 lg:text-left">
              <div>
                <p className="text-2xl font-extrabold text-white">4</p>
                <p className="text-xs text-violet-200/80">Top Marketplaces</p>
              </div>
              <div>
                <p className="text-2xl font-extrabold text-white">{products.length || "—"}</p>
                <p className="text-xs text-violet-200/80">Tracked Products</p>
              </div>
              <div>
                <p className="text-2xl font-extrabold text-emerald-300">24/7</p>
                <p className="text-xs text-violet-200/80">Price Alert Checks</p>
              </div>
            </div>
          </div>

          <div className="relative mx-auto flex w-full max-w-md items-center justify-center">
            <div className="absolute h-72 w-72 rounded-full bg-violet-400/25 blur-3xl" />
            <img
              src={robot}
              alt="PricePilot AI shopping assistant"
              className="relative z-10 mx-auto max-h-[390px] w-full animate-float-slow rounded-3xl border border-white/15 object-contain shadow-2xl drop-shadow-[0_20px_50px_rgba(124,58,237,0.45)]"
            />
            <div className="absolute bottom-4 left-1/2 z-20 -translate-x-1/2 whitespace-nowrap rounded-full border border-white/20 bg-slate-900/80 px-5 py-2 text-xs font-semibold text-white shadow-xl backdrop-blur">
              Find the Best Price. Shop Smarter with AI.
            </div>
          </div>
        </div>
      </section>

      {/* MARKETPLACE SHORTCUTS */}
      <PlatformShowcase searchQuery={search} />

      {/* BROWSE BY CATEGORY STRIP */}
      {categories.length > 2 && (
        <section className="mx-auto max-w-7xl px-5 pt-10">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="section-eyebrow">Quick Browse</p>
              <h2 className="mt-0.5 text-xl font-bold text-slate-900">Shop by Category</h2>
            </div>
            <Link to="/categories" className="text-xs font-bold text-brand hover:underline">
              Explore all categories →
            </Link>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
            {categories.filter((c) => c !== "All").slice(0, 6).map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => {
                  setCategory(cat);
                  document.getElementById("products")?.scrollIntoView({ behavior: "smooth" });
                }}
                className={`rounded-2xl border px-4 py-3 text-left transition ${
                  category === cat
                    ? "border-brand bg-violet-50 shadow-sm ring-1 ring-brand/30"
                    : "border-slate-200 bg-white hover:border-brand/40 hover:bg-violet-50/40"
                }`}
              >
                <p className="truncate text-sm font-bold text-slate-900">{cat}</p>
                <p className="mt-0.5 text-xs text-slate-500">
                  {categoryCounts[cat] || 0} item{categoryCounts[cat] === 1 ? "" : "s"}
                </p>
              </button>
            ))}
          </div>
        </section>
      )}

      {/* CATALOGUE & FILTERED PRODUCTS */}
      <main id="products" className="mx-auto max-w-7xl px-5 py-12">
        <div className="mb-6 flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div>
            <p className="section-eyebrow">Verified Catalogue &amp; Cross-Store Offers</p>
            <h2 className="mt-1 text-3xl font-bold text-slate-900">
              Explore &amp; Compare Products
            </h2>
          </div>

          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search products..."
            aria-label="Search products"
            className="input w-full md:max-w-xs"
          />
        </div>

        {/* CATEGORY FILTERS */}
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap gap-2">
            {categories.map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => setCategory(item)}
                className={`rounded-full px-4 py-1.5 text-sm font-semibold transition ${
                  category === item
                    ? "bg-brand text-white shadow-sm"
                    : "border border-slate-200 bg-white text-slate-600 hover:border-brand hover:text-brand"
                }`}
              >
                {item}
              </button>
            ))}
          </div>

          {!loading && !loadError && (
            <p className="text-xs font-medium text-slate-500">
              Showing {filteredProducts.length} of {products.length} products
            </p>
          )}
        </div>

        {loading && (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" aria-label="Loading products">
            {[1, 2, 3, 4].map((item) => (
              <div key={item} className="card animate-pulse">
                <div className="h-44 rounded-xl bg-slate-200" />
                <div className="mt-4 h-4 w-3/4 rounded bg-slate-200" />
                <div className="mt-2 h-3 w-full rounded bg-slate-100" />
                <div className="mt-5 h-9 w-full rounded-xl bg-slate-200" />
              </div>
            ))}
          </div>
        )}

        {loadError && (
          <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center text-sm text-red-700">
            <p>{loadError}</p>
            <button type="button" onClick={loadProducts} className="btn-secondary mt-3">
              Retry
            </button>
          </div>
        )}

        {!loading && !loadError && filteredProducts.length === 0 && (
          <div className="card py-12 text-center">
            <h3 className="text-lg font-semibold text-slate-800">No products found</h3>
            <p className="mt-1 text-sm text-slate-500">Try another search or category.</p>
          </div>
        )}

        {!loading && !loadError && filteredProducts.length > 0 && (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {filteredProducts.map((product) => (
              <ProductCard
                key={product.id}
                product={product}
                onEnquiry={setEnquiryProduct}
                onWishlist={toggleWishlist}
                wishlisted={wishlistIds.includes(product.id)}
                onToggleCompare={toggleCompare}
                compared={compareIds.includes(product.id)}
              />
            ))}
          </div>
        )}

        {/* TRENDING DEALS & BEST PRICES */}
        {(trendingDeals.length > 0 || bestDeals.length > 0) && (
          <section className="mt-16 grid gap-8 lg:grid-cols-2">
            {trendingDeals.length > 0 && (
              <div className="card border border-violet-100">
                <div className="mb-4 flex items-center justify-between">
                  <div>
                    <p className="section-eyebrow">Hot Right Now</p>
                    <h2 className="text-xl font-bold text-slate-900">Trending Deals</h2>
                  </div>
                  <Link to="/trending" className="text-xs font-semibold text-brand hover:underline">
                    View all →
                  </Link>
                </div>
                <div className="space-y-3">
                  {trendingDeals.map((d) => {
                    const isDemo = isDemoDeal(d);
                    return (
                      <Link
                        key={d.id}
                        to={`/products/${d.id}`}
                        className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/60 p-3 transition hover:border-brand/30 hover:bg-violet-50/50"
                      >
                        <div className="min-w-0 space-y-1">
                          <p className="truncate text-sm font-bold text-slate-900">{d.name}</p>
                          <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                            {d.best_merchant ? (
                              <>
                                <PlatformLogo slug={d.best_merchant_slug} name={d.best_merchant} size="xs" showName={false} />
                                <span>{isDemo ? `Lowest est. on ${d.best_merchant}` : `Best on ${d.best_merchant}`}</span>
                              </>
                            ) : (
                              <span>{d.category}</span>
                            )}
                            {isDemo && <span className="badge-demo">Demo Estimate</span>}
                          </div>
                        </div>
                        <span className="shrink-0 font-extrabold text-brand">
                          {formatPrice(d.lowest_total_price || d.price)}
                        </span>
                      </Link>
                    );
                  })}
                </div>
              </div>
            )}

            {bestDeals.length > 0 && (
              <div className="card border border-emerald-100">
                <div className="mb-4 flex items-center justify-between">
                  <div>
                    <p className="text-xs font-bold uppercase tracking-[0.14em] text-emerald-700">Lowest Listed Estimates</p>
                    <h2 className="text-xl font-bold text-slate-900">Marketplace Price Estimates</h2>
                  </div>
                  <Link to="/deals" className="text-xs font-semibold text-brand hover:underline">
                    View all →
                  </Link>
                </div>
                <div className="space-y-3">
                  {bestDeals.map((d) => {
                    const isDemo = isDemoDeal(d);
                    return (
                      <Link
                        key={d.id}
                        to={`/products/${d.id}`}
                        className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/60 p-3 transition hover:border-emerald-300 hover:bg-emerald-50/50"
                      >
                        <div className="min-w-0 space-y-1">
                          <p className="truncate text-sm font-bold text-slate-900">{d.name}</p>
                          <div className="flex flex-wrap items-center gap-1.5 text-xs text-emerald-700">
                            {d.best_merchant && (
                              <PlatformLogo slug={d.best_merchant_slug} name={d.best_merchant} size="xs" showName={false} />
                            )}
                            <span>
                              {!isDemo && d.verified_savings > 0
                                ? `Save up to ${formatPrice(d.verified_savings)}`
                                : d.best_merchant || d.category}
                            </span>
                            {isDemo && <span className="badge-demo">Demo Estimate</span>}
                          </div>
                        </div>
                        <span className="shrink-0 font-extrabold text-slate-900">
                          {formatPrice(d.lowest_total_price || d.price)}
                        </span>
                      </Link>
                    );
                  })}
                </div>
              </div>
            )}
          </section>
        )}

        {/* PRICE TRACKING & TRUST HIGHLIGHTS */}
        <section className="mt-16 grid gap-6 sm:grid-cols-3">
          <div className="card-interactive">
            <span className="badge-brand">Cross-Store Matching</span>
            <h3 className="mt-3 text-lg font-bold text-slate-900">Verified Variant Matching</h3>
            <p className="mt-1.5 text-sm leading-6 text-slate-600">
              We match model numbers, brands, and variants across Amazon, Flipkart, Meesho, and Myntra—never conflating different variants.
            </p>
          </div>
          <div className="card-interactive">
            <span className="badge-brand">Price Alerts</span>
            <h3 className="mt-3 text-lg font-bold text-slate-900">Target Price Monitoring</h3>
            <p className="mt-1.5 text-sm leading-6 text-slate-600">
              Set your target price per product or variant and receive instant in-app and email alerts the moment an offer hits your budget.
            </p>
          </div>
          <div className="card-interactive">
            <span className="badge-brand">Gemini AI</span>
            <h3 className="mt-3 text-lg font-bold text-slate-900">AI Shopping Assistant</h3>
            <p className="mt-1.5 text-sm leading-6 text-slate-600">
              Ask natural-language questions, analyze review highlights, and compare specs using real catalog records with clear demo/live labels.
            </p>
          </div>
        </section>
      </main>

      {/* FLOATING COMPARE TRAY */}
      {compareIds.length > 0 && (
        <div className="fixed bottom-5 left-5 z-40 flex items-center gap-3 rounded-2xl border border-violet-200 bg-white/95 px-4 py-3 shadow-2xl backdrop-blur">
          <span className="text-xs font-bold text-slate-800">
            {compareIds.length} selected for comparison
          </span>
          <Link
            to={`/compare?ids=${compareIds.join(",")}`}
            className="btn-primary py-1.5 text-xs"
          >
            Compare Now
          </Link>
          <button
            type="button"
            onClick={() => setCompareIds([])}
            className="text-xs font-semibold text-slate-400 hover:text-slate-700"
          >
            Clear
          </button>
        </div>
      )}

      <Footer />

      <EnquiryModal product={enquiryProduct} onClose={() => setEnquiryProduct(null)} />

      <Chatbot
        open={chatbotOpen}
        onOpenChange={setChatbotOpen}
        onSelectProduct={setEnquiryProduct}
      />
    </div>
  );
}
