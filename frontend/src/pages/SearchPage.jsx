import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import PlatformLogo, { PLATFORM_LIST } from "../components/PlatformLogo";
import ProductCard from "../components/ProductCard";
import EnquiryModal from "../components/EnquiryModal";
import { api, errorMessage } from "../lib/api";

export default function SearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [products, setProducts] = useState([]);
  const [brands, setBrands] = useState([]);
  const [availableCategories, setAvailableCategories] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [enquiryProduct, setEnquiryProduct] = useState(null);
  const [compareIds, setCompareIds] = useState([]);
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);

  const q = searchParams.get("q") || "";
  const category = searchParams.get("category") || "All";
  const brand = searchParams.get("brand") || "All";
  const minPrice = searchParams.get("min_price") || "";
  const maxPrice = searchParams.get("max_price") || "";
  const minRating = searchParams.get("min_rating") || "";
  const platform = searchParams.get("platform") || "";
  const sort = searchParams.get("sort") || "newest";
  const page = Number(searchParams.get("page") || "1");

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError("");
      try {
        const params = { sort, page, limit: 12 };
        if (q.trim()) params.search = q.trim();
        if (category && category !== "All") params.category = category;
        if (brand && brand !== "All") params.brand = brand;
        if (minPrice) params.min_price = minPrice;
        if (maxPrice) params.max_price = maxPrice;
        if (minRating) params.min_rating = minRating;
        if (platform) params.platform = platform;

        const { data } = await api.get("/products", { params });
        if (cancelled) return;
        setProducts(data.products || []);
        setTotal(data.total || 0);
        setTotalPages(data.total_pages || 1);
        setBrands(data.facets?.brands || []);
        setAvailableCategories(data.facets?.categories || []);
      } catch (err) {
        if (!cancelled) setError(errorMessage(err, "Unable to search products."));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [q, category, brand, minPrice, maxPrice, minRating, platform, sort, page]);

  function updateParam(key, value) {
    const next = new URLSearchParams(searchParams);
    if (!value || value === "All") next.delete(key);
    else next.set(key, String(value));
    if (key !== "page") next.set("page", "1");
    setSearchParams(next);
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

  const activeFilters = [
    q.trim() && { key: "q", label: `Search: "${q.trim()}"` },
    category !== "All" && { key: "category", label: `Category: ${category}` },
    brand !== "All" && { key: "brand", label: `Brand: ${brand}` },
    minPrice && { key: "min_price", label: `Min: ₹${minPrice}` },
    maxPrice && { key: "max_price", label: `Max: ₹${maxPrice}` },
    minRating && { key: "min_rating", label: `${minRating}★+` },
    platform && { key: "platform", label: `Platform: ${platform}` },
  ].filter(Boolean);

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar showSearch={false} />

      <main className="mx-auto max-w-7xl px-5 py-10">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="section-eyebrow">PricePilot Search</p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">Find &amp; Filter Products</h1>
            <p className="mt-1 text-sm text-slate-500">
              {total} verified product{total === 1 ? "" : "s"} matched
              {platform ? ` on ${platform.toUpperCase()}` : ""}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setMobileFiltersOpen((v) => !v)}
              className="btn-secondary lg:hidden"
            >
              {mobileFiltersOpen ? "Hide Filters" : `Filters${activeFilters.length ? ` (${activeFilters.length})` : ""}`}
            </button>
            {compareIds.length > 0 && (
              <Link to={`/compare?ids=${compareIds.join(",")}`} className="btn-primary">
                Compare ({compareIds.length})
              </Link>
            )}
          </div>
        </div>

        {/* Platform Filter Pills */}
        <div className="mb-5 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => updateParam("platform", "")}
            className={`rounded-full px-3.5 py-1.5 text-xs font-bold transition ${
              !platform
                ? "bg-brand text-white shadow-sm"
                : "border border-slate-200 bg-white text-slate-700 hover:border-brand"
            }`}
          >
            All Platforms
          </button>
          {PLATFORM_LIST.map((plat) => {
            const active = platform.toLowerCase() === plat.slug;
            return (
              <button
                key={plat.slug}
                type="button"
                onClick={() => updateParam("platform", plat.slug)}
                className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-bold transition ${
                  active
                    ? "border-brand bg-violet-50 text-brand ring-1 ring-brand/30"
                    : "border-slate-200 bg-white text-slate-700 hover:border-brand"
                }`}
              >
                <PlatformLogo slug={plat.slug} name={plat.name} size="xs" />
              </button>
            );
          })}
        </div>

        {/* Active filter chips */}
        {activeFilters.length > 0 && (
          <div className="mb-6 flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-500">Active filters:</span>
            {activeFilters.map((f) => (
              <button
                key={f.key}
                type="button"
                onClick={() => updateParam(f.key, "")}
                className="inline-flex items-center gap-1.5 rounded-full bg-violet-50 px-3 py-1 text-xs font-semibold text-brand ring-1 ring-violet-200 transition hover:bg-violet-100"
              >
                <span>{f.label}</span>
                <span aria-hidden="true">×</span>
              </button>
            ))}
            <button
              type="button"
              onClick={() => setSearchParams({})}
              className="text-xs font-semibold text-slate-500 underline hover:text-brand"
            >
              Clear all
            </button>
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-4">
          {/* FILTER SIDEBAR */}
          <aside className={`card h-fit space-y-4 ${mobileFiltersOpen ? "block" : "hidden lg:block"}`}>
            <div>
              <label className="label">Search</label>
              <input
                type="search"
                value={q}
                onChange={(e) => updateParam("q", e.target.value)}
                placeholder="Name, brand, model..."
                className="input"
              />
            </div>

            <div>
              <label className="label">Category</label>
              <select
                value={category}
                onChange={(e) => updateParam("category", e.target.value)}
                className="input"
              >
                <option value="All">All categories</option>
                {availableCategories.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="label">Brand</label>
              <select
                value={brand}
                onChange={(e) => updateParam("brand", e.target.value)}
                className="input"
              >
                <option value="All">All brands</option>
                {brands.map((b) => (
                  <option key={b} value={b}>{b}</option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="label">Min (₹)</label>
                <input
                  type="number"
                  min="0"
                  value={minPrice}
                  onChange={(e) => updateParam("min_price", e.target.value)}
                  className="input"
                />
              </div>
              <div>
                <label className="label">Max (₹)</label>
                <input
                  type="number"
                  min="0"
                  value={maxPrice}
                  onChange={(e) => updateParam("max_price", e.target.value)}
                  className="input"
                />
              </div>
            </div>

            <div>
              <label className="label">Minimum Rating</label>
              <select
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
              <label className="label">Sort by</label>
              <select
                value={sort}
                onChange={(e) => updateParam("sort", e.target.value)}
                className="input"
              >
                <option value="newest">Newest</option>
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
              Reset All Filters
            </button>
          </aside>

          {/* RESULTS GRID */}
          <div className="lg:col-span-3">
            {loading ? (
              <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
                {[1, 2, 3, 4, 5, 6].map((i) => (
                  <div key={i} className="card h-72 animate-pulse bg-slate-200/70" />
                ))}
              </div>
            ) : error ? (
              <div className="card border border-red-200 bg-red-50 text-center text-sm text-red-700">
                {error}
              </div>
            ) : products.length === 0 ? (
              <div className="card py-14 text-center">
                <h2 className="text-lg font-bold text-slate-800">No matching products</h2>
                <p className="mt-1 text-sm text-slate-500">Adjust your filters or search query.</p>
                {activeFilters.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setSearchParams({})}
                    className="btn-secondary mt-4"
                  >
                    Reset Filters
                  </button>
                )}
              </div>
            ) : (
              <>
                <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
                  {products.map((product) => (
                    <ProductCard
                      key={product.id}
                      product={product}
                      activePlatform={platform || "all"}
                      onEnquiry={setEnquiryProduct}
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

      <Footer />
      <EnquiryModal product={enquiryProduct} onClose={() => setEnquiryProduct(null)} />
    </div>
  );
}
