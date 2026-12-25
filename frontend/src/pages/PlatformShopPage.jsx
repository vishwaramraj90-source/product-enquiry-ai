import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import EnquiryModal from "../components/EnquiryModal";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import PlatformLogo, {
  PLATFORM_BRANDS,
  PLATFORM_LIST,
} from "../components/PlatformLogo";
import ProductCard from "../components/ProductCard";
import { api, errorMessage } from "../lib/api";

const VALID_PLATFORMS = ["all", "amazon", "flipkart", "meesho", "myntra"];

export default function PlatformShopPage() {
  const { platformSlug = "all" } = useParams();
  const normalizedSlug = VALID_PLATFORMS.includes(platformSlug.toLowerCase())
    ? platformSlug.toLowerCase()
    : "all";

  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { isUserAuthenticated } = useAuth();

  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [platformMeta, setPlatformMeta] = useState(null);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [enquiryProduct, setEnquiryProduct] = useState(null);
  const [compareIds, setCompareIds] = useState([]);
  const [wishlistIds, setWishlistIds] = useState([]);

  const q = searchParams.get("q") || "";
  const category = searchParams.get("category") || "All";
  const brand = searchParams.get("brand") || "All";
  const minPrice = searchParams.get("min_price") || "";
  const maxPrice = searchParams.get("max_price") || "";
  const minRating = searchParams.get("min_rating") || "";
  const sort = searchParams.get("sort") || "newest";
  const page = Number(searchParams.get("page") || "1");

  const activeBrandInfo =
    normalizedSlug !== "all" ? PLATFORM_BRANDS[normalizedSlug] : null;

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = {
        sort,
        page,
        limit: 12,
      };
      if (normalizedSlug !== "all") params.platform = normalizedSlug;
      if (q.trim()) params.search = q.trim();
      if (category && category !== "All") params.category = category;
      if (brand && brand !== "All") params.brand = brand;
      if (minPrice) params.min_price = minPrice;
      if (maxPrice) params.max_price = maxPrice;
      if (minRating) params.min_rating = minRating;

      const [prodRes, catRes, platRes] = await Promise.all([
        api.get("/products", { params }),
        api.get("/categories", {
          params: normalizedSlug !== "all" ? { platform: normalizedSlug } : {},
        }),
        api.get("/platforms").catch(() => null),
      ]);

      setProducts(prodRes.data.products || []);
      setTotal(prodRes.data.total || 0);
      setTotalPages(prodRes.data.total_pages || 1);
      setBrands(prodRes.data.facets?.brands || []);
      setCategories(catRes.data.categories || []);

      if (platRes?.data?.platforms && normalizedSlug !== "all") {
        setPlatformMeta(
          platRes.data.platforms.find((p) => p.slug === normalizedSlug) || null
        );
      } else {
        setPlatformMeta(null);
      }
    } catch (err) {
      setError(errorMessage(err, "Unable to load platform products."));
    } finally {
      setLoading(false);
    }
  }, [normalizedSlug, q, category, brand, minPrice, maxPrice, minRating, sort, page]);

  useEffect(() => {
    loadData();
  }, [loadData]);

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

  function updateParam(key, value) {
    const next = new URLSearchParams(searchParams);
    if (!value || value === "All") next.delete(key);
    else next.set(key, String(value));
    if (key !== "page") next.set("page", "1");
    setSearchParams(next);
  }

  function handlePlatformSwitch(slug) {
    const next = new URLSearchParams();
    if (q.trim()) next.set("q", q.trim());
    if (sort && sort !== "newest") next.set("sort", sort);
    const qs = next.toString();
    navigate(`/platforms/${slug}${qs ? `?${qs}` : ""}`);
  }

  async function toggleWishlist(product) {
    if (!isUserAuthenticated) {
      navigate("/login", { state: { from: `/platforms/${normalizedSlug}` } });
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
      // Keep UI responsive on transient toggle errors.
    }
  }

  function toggleCompare(product) {
    setCompareIds((prev) =>
      prev.includes(product.id)
        ? prev.filter((id) => id !== product.id)
        : prev.length >= 4
        ? [...prev.slice(1), product.id]
        : [...prev, product.id]
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar showSearch={false} />

      {/* PLATFORM SWITCHER BAR */}
      <section className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => handlePlatformSwitch("all")}
                className={`inline-flex items-center gap-2 rounded-2xl border px-4 py-2 text-xs font-bold transition ${
                  normalizedSlug === "all"
                    ? "border-brand bg-brand text-white shadow-sm"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:border-brand/40 hover:bg-white"
                }`}
              >
                <span className="flex h-5 w-5 items-center justify-center rounded-md bg-white/20 text-[10px] font-black">
                  All
                </span>
                All Platforms
              </button>

              {PLATFORM_LIST.map((plat) => {
                const active = normalizedSlug === plat.slug;
                return (
                  <button
                    key={plat.slug}
                    type="button"
                    onClick={() => handlePlatformSwitch(plat.slug)}
                    aria-pressed={active}
                    className={`inline-flex items-center gap-2 rounded-2xl border px-3 py-1.5 text-xs font-bold transition ${
                      active
                        ? "border-brand bg-violet-50 text-brand ring-2 ring-brand/20 shadow-sm"
                        : "border-slate-200 bg-white text-slate-700 hover:border-brand/40 hover:shadow-sm"
                    }`}
                  >
                    <PlatformLogo slug={plat.slug} name={plat.name} size="xs" />
                  </button>
                );
              })}
            </div>

            {compareIds.length > 0 && (
              <Link
                to={`/compare?ids=${compareIds.join(",")}`}
                className="btn-primary py-2 text-xs"
              >
                Compare Selected ({compareIds.length})
              </Link>
            )}
          </div>
        </div>
      </section>

      <main className="mx-auto max-w-7xl px-5 py-8 space-y-6">
        {/* PLATFORM HERO BANNER */}
        <section className="relative overflow-hidden rounded-3xl border border-violet-200/80 bg-gradient-to-r from-[#1e1044] via-[#341874] to-[#5b21b6] p-6 text-white shadow-soft sm:p-8">
          <div className="flex flex-col justify-between gap-5 md:flex-row md:items-center">
            <div className="space-y-2">
              {activeBrandInfo ? (
                <div className="inline-flex items-center gap-3 rounded-2xl bg-white px-3.5 py-2 shadow-md">
                  <PlatformLogo
                    slug={activeBrandInfo.slug}
                    name={activeBrandInfo.name}
                    size="md"
                  />
                </div>
              ) : (
                <span className="inline-flex items-center rounded-full bg-white/15 px-3 py-1 text-xs font-bold uppercase tracking-wider text-violet-100">
                  Multi-Store Price Comparison
                </span>
              )}

              <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
                {activeBrandInfo
                  ? `${activeBrandInfo.name} Deals & Catalog`
                  : "All Platforms — Verified Product Comparison"}
              </h1>
              <p className="max-w-2xl text-sm text-violet-100/90">
                {activeBrandInfo
                  ? `Showing only products available on ${activeBrandInfo.name}. ${activeBrandInfo.tagline}.`
                  : "Browse and compare products side by side across Amazon, Flipkart, Meesho, and Myntra."}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="rounded-2xl border border-white/20 bg-white/10 px-4 py-2.5 text-center backdrop-blur">
                <p className="text-xl font-extrabold">{total}</p>
                <p className="text-[11px] uppercase tracking-wider text-violet-200">
                  {activeBrandInfo ? `${activeBrandInfo.name} Items` : "Products"}
                </p>
              </div>
              <div className="rounded-2xl border border-white/20 bg-white/10 px-4 py-2.5 text-center backdrop-blur">
                <p className="text-xl font-extrabold">{categories.length}</p>
                <p className="text-[11px] uppercase tracking-wider text-violet-200">
                  Categories
                </p>
              </div>
              {platformMeta && (
                <span className="rounded-full bg-white/15 px-3 py-1 text-xs font-semibold text-amber-200 ring-1 ring-white/25">
                  {platformMeta.mode === "official_api"
                    ? "Official API Feed"
                    : "Demo Estimates"}
                </span>
              )}
            </div>
          </div>
        </section>

        {/* PLATFORM-SPECIFIC DYNAMIC CATEGORY CHIPS */}
        <section aria-label="Platform categories" className="card p-4">
          <div className="mb-2.5 flex items-center justify-between gap-2">
            <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
              {activeBrandInfo
                ? `Available ${activeBrandInfo.name} Categories`
                : "Available Categories Across Platforms"}
            </p>
            {category !== "All" && (
              <button
                type="button"
                onClick={() => updateParam("category", "All")}
                className="text-xs font-semibold text-brand hover:underline"
              >
                Show all categories
              </button>
            )}
          </div>

          {categories.length === 0 && !loading ? (
            <p className="text-xs text-slate-500">
              No categorized products available for this selection yet.
            </p>
          ) : (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => updateParam("category", "All")}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                  category === "All"
                    ? "bg-brand text-white shadow-sm"
                    : "border border-slate-200 bg-white text-slate-700 hover:border-brand hover:text-brand"
                }`}
              >
                All Categories
              </button>
              {categories.map((cat) => (
                <button
                  key={cat.slug}
                  type="button"
                  onClick={() => updateParam("category", cat.name)}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                    category === cat.name
                      ? "bg-brand text-white shadow-sm"
                      : "border border-slate-200 bg-white text-slate-700 hover:border-brand hover:text-brand"
                  }`}
                >
                  <span>{cat.name}</span>
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] ${
                      category === cat.name
                        ? "bg-white/20 text-white"
                        : "bg-slate-100 text-slate-600"
                    }`}
                  >
                    {cat.product_count}
                  </span>
                </button>
              ))}
            </div>
          )}
        </section>

        {/* FILTERS & RESULTS GRID */}
        <div className="grid gap-6 lg:grid-cols-4">
          <aside className="card h-fit space-y-4">
            <div>
              <label className="label" htmlFor="platform-search-input">
                Search {activeBrandInfo ? activeBrandInfo.name : "All Stores"}
              </label>
              <input
                id="platform-search-input"
                type="search"
                value={q}
                onChange={(e) => updateParam("q", e.target.value)}
                placeholder="Product name, brand, model..."
                className="input"
              />
            </div>

            <div>
              <label className="label" htmlFor="platform-brand-select">
                Brand
              </label>
              <select
                id="platform-brand-select"
                value={brand}
                onChange={(e) => updateParam("brand", e.target.value)}
                className="input"
              >
                <option value="All">All brands</option>
                {brands.map((b) => (
                  <option key={b} value={b}>
                    {b}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="label" htmlFor="platform-min-price">
                  Min (₹)
                </label>
                <input
                  id="platform-min-price"
                  type="number"
                  min="0"
                  value={minPrice}
                  onChange={(e) => updateParam("min_price", e.target.value)}
                  className="input"
                />
              </div>
              <div>
                <label className="label" htmlFor="platform-max-price">
                  Max (₹)
                </label>
                <input
                  id="platform-max-price"
                  type="number"
                  min="0"
                  value={maxPrice}
                  onChange={(e) => updateParam("max_price", e.target.value)}
                  className="input"
                />
              </div>
            </div>

            <div>
              <label className="label" htmlFor="platform-rating-select">
                Minimum Rating
              </label>
              <select
                id="platform-rating-select"
                value={minRating}
                onChange={(e) => updateParam("min_rating", e.target.value)}
                className="input"
              >
                <option value="">Any rating</option>
                <option value="4.5">4.5★ &amp; above</option>
                <option value="4">4.0★ &amp; above</option>
                <option value="3">3.0★ &amp; above</option>
              </select>
            </div>

            <div>
              <label className="label" htmlFor="platform-sort-select">
                Sort by
              </label>
              <select
                id="platform-sort-select"
                value={sort}
                onChange={(e) => updateParam("sort", e.target.value)}
                className="input"
              >
                <option value="newest">Featured / Newest</option>
                <option value="lowest_price">Lowest Price</option>
                <option value="highest_price">Highest Price</option>
                <option value="popularity">Popularity</option>
                <option value="discount">Highest Discount</option>
              </select>
            </div>

            <button
              type="button"
              onClick={() => setSearchParams({})}
              className="btn-secondary w-full"
            >
              Reset Filters
            </button>
          </aside>

          <div className="lg:col-span-3">
            {loading ? (
              <div
                className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3"
                aria-label="Loading platform products"
              >
                {[1, 2, 3, 4, 5, 6].map((i) => (
                  <div key={i} className="card h-80 animate-pulse bg-slate-200/70" />
                ))}
              </div>
            ) : error ? (
              <div className="card border border-red-200 bg-red-50 p-6 text-center text-sm text-red-700">
                <p>{error}</p>
                <button
                  type="button"
                  onClick={loadData}
                  className="btn-secondary mt-3"
                >
                  Retry
                </button>
              </div>
            ) : products.length === 0 ? (
              <div className="card py-14 text-center">
                <h2 className="text-lg font-bold text-slate-800">
                  No products found{activeBrandInfo ? ` on ${activeBrandInfo.name}` : ""}
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  Try clearing category/price filters or explore All Platforms.
                </p>
                <div className="mt-4 flex justify-center gap-2">
                  <button
                    type="button"
                    onClick={() => setSearchParams({})}
                    className="btn-secondary text-xs"
                  >
                    Clear Filters
                  </button>
                  {normalizedSlug !== "all" && (
                    <Link to="/platforms/all" className="btn-primary text-xs">
                      Browse All Platforms
                    </Link>
                  )}
                </div>
              </div>
            ) : (
              <>
                <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
                  {products.map((product) => (
                    <ProductCard
                      key={product.id}
                      product={product}
                      activePlatform={normalizedSlug}
                      onEnquiry={setEnquiryProduct}
                      onWishlist={toggleWishlist}
                      wishlisted={wishlistIds.includes(product.id)}
                      onToggleCompare={toggleCompare}
                      compared={compareIds.includes(product.id)}
                    />
                  ))}
                </div>

                {totalPages > 1 && (
                  <div className="mt-8 flex items-center justify-center gap-3">
                    <button
                      type="button"
                      disabled={page <= 1}
                      onClick={() => updateParam("page", page - 1)}
                      className="btn-secondary"
                    >
                      Previous
                    </button>
                    <span className="text-sm font-medium text-slate-600">
                      Page {page} of {totalPages}
                    </span>
                    <button
                      type="button"
                      disabled={page >= totalPages}
                      onClick={() => updateParam("page", page + 1)}
                      className="btn-secondary"
                    >
                      Next
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      </main>

      {compareIds.length > 0 && (
        <div className="fixed bottom-5 left-5 z-40 flex items-center gap-3 rounded-2xl border border-violet-200 bg-white px-4 py-3 shadow-2xl">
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
    </div>
  );
}
