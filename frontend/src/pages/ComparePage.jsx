import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import PlatformLogo from "../components/PlatformLogo";
import ProductImage from "../components/ProductImage";
import { api, errorMessage, formatPrice } from "../lib/api";

export default function ComparePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [allProducts, setAllProducts] = useState([]);
  const [items, setItems] = useState([]);
  const [specKeys, setSpecKeys] = useState([]);
  const [aiInsight, setAiInsight] = useState(null);
  const [searchFilter, setSearchFilter] = useState("");
  const [offerSort, setOfferSort] = useState("asc");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const idsParam = searchParams.get("ids") || "";
  const selectedIds = idsParam.split(",").map((s) => s.trim()).filter(Boolean);

  useEffect(() => {
    api
      .get("/products")
      .then((res) => {
        const list = res.data.products || [];
        setAllProducts(list);
        if (!idsParam && list.length >= 2) {
          setSearchParams({ ids: `${list[0].id},${list[1].id}` }, { replace: true });
        }
      })
      .catch(() => {});
  }, [idsParam, setSearchParams]);

  useEffect(() => {
    if (!idsParam) {
      setItems([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    Promise.all([
      api.get("/compare", { params: { ids: idsParam } }),
      selectedIds.length >= 2
        ? api.post("/ai/compare", { product_ids: selectedIds }).catch(() => null)
        : Promise.resolve(null),
    ])
      .then(([cmpRes, aiRes]) => {
        setItems(cmpRes.data.items || []);
        setSpecKeys(cmpRes.data.spec_keys || []);
        setAiInsight(aiRes ? aiRes.data : null);
      })
      .catch((err) => setError(errorMessage(err, "Unable to compare products.")))
      .finally(() => setLoading(false));
  }, [idsParam]); // eslint-disable-line react-hooks/exhaustive-deps

  function toggleId(id) {
    const next = selectedIds.includes(id)
      ? selectedIds.filter((x) => x !== id)
      : selectedIds.length >= 4
      ? [...selectedIds.slice(1), id]
      : [...selectedIds, id];
    setSearchParams(next.length ? { ids: next.join(",") } : {});
  }

  const filteredProductList = allProducts.filter((p) => {
    const q = searchFilter.trim().toLowerCase();
    if (!q) return true;
    return (
      p.name.toLowerCase().includes(q) ||
      (p.brand || "").toLowerCase().includes(q) ||
      (p.model_number || "").toLowerCase().includes(q) ||
      (p.category || "").toLowerCase().includes(q)
    );
  });

  const hasMixedCategories =
    items.length >= 2 && new Set(items.map((i) => i.category).filter(Boolean)).size > 1;

  function sortedOffers(item) {
    const list = [...(item.offers || [])];
    list.sort((a, b) =>
      offerSort === "asc"
        ? Number(a.total_price) - Number(b.total_price)
        : Number(b.total_price) - Number(a.total_price)
    );
    return list;
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      <main className="mx-auto max-w-7xl px-5 py-10 space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-brand">Side-by-Side Comparison</p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">Compare Products &amp; Platform Prices</h1>
            <p className="mt-1 text-sm text-slate-500">
              Match brand, model, and specifications across Amazon, Flipkart, Meesho &amp; Myntra.
              Offers marked <strong>Demo Estimate</strong> are simulated estimates, never live store prices.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <label htmlFor="compare-offer-sort" className="text-xs font-semibold text-slate-600">
              Sort Offers:
            </label>
            <select
              id="compare-offer-sort"
              value={offerSort}
              onChange={(e) => setOfferSort(e.target.value)}
              className="input w-auto py-1.5 text-xs"
            >
              <option value="asc">Lowest to Highest Price</option>
              <option value="desc">Highest to Lowest Price</option>
            </select>
          </div>
        </div>

        {/* Selector & Search */}
        {allProducts.length > 0 && (
          <div className="card space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Search &amp; choose products to compare (max 4)
              </p>
              <input
                type="search"
                value={searchFilter}
                onChange={(e) => setSearchFilter(e.target.value)}
                placeholder="Search by product name, brand, or model..."
                aria-label="Search product to compare"
                className="input w-full sm:max-w-xs"
              />
            </div>
            <div className="flex flex-wrap gap-2">
              {filteredProductList.map((p) => {
                const active = selectedIds.includes(p.id);
                return (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => toggleId(p.id)}
                    className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                      active
                        ? "bg-brand text-white"
                        : "border border-slate-200 bg-white text-slate-700 hover:border-brand"
                    }`}
                  >
                    {active ? "✓ " : "+ "}
                    {p.name}
                  </button>
                );
              })}
              {filteredProductList.length === 0 && (
                <p className="text-xs text-slate-500">No matching products found for &quot;{searchFilter}&quot;.</p>
              )}
            </div>
          </div>
        )}

        {hasMixedCategories && (
          <div className="rounded-2xl border border-amber-200 bg-amber-50 p-3.5 text-xs font-medium text-amber-900">
            Selected items belong to different categories. PricePilot AI matches offers strictly per brand, model, and variant without comparing unrelated products as equivalent.
          </div>
        )}

        {aiInsight && (
          <div className="rounded-2xl border border-violet-200 bg-violet-50 p-4 text-sm text-slate-800">
            <span className="font-bold text-brand">AI Comparison Summary: </span>
            {aiInsight.summary}
          </div>
        )}

        {loading ? (
          <div className="card p-10 text-center text-sm text-slate-500">Loading comparison...</div>
        ) : error ? (
          <div className="card border border-red-200 bg-red-50 text-center text-sm text-red-700">{error}</div>
        ) : items.length === 0 ? (
          <div className="card py-12 text-center text-sm text-slate-500">
            Select products above to start comparing prices and specifications.
          </div>
        ) : (
          <div className="card overflow-x-auto p-0">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="w-44 px-4 py-4 text-left text-xs font-bold uppercase text-slate-500">
                    Attribute
                  </th>
                  {items.map((item) => (
                    <th key={item.id} className="min-w-[220px] px-4 py-4 text-left">
                      <div className="mb-3 h-28 w-28 overflow-hidden rounded-xl bg-slate-100 p-2">
                        <ProductImage src={item.image_url} alt={item.name} />
                      </div>
                      <Link to={`/products/${item.id}`} className="font-bold text-slate-900 hover:text-brand">
                        {item.name}
                      </Link>
                      {aiInsight?.cheapest_product_id === item.id && (
                        <span className="ml-2 inline-block rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
                          Lowest Price
                        </span>
                      )}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                <tr>
                  <td className="px-4 py-3 font-medium text-slate-500">Brand / Model</td>
                  {items.map((i) => (
                    <td key={i.id} className="px-4 py-3 text-slate-800">
                      {i.brand || "—"} {i.model_number ? `(${i.model_number})` : ""}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="px-4 py-3 font-medium text-slate-500">Best Verified Price</td>
                  {items.map((i) => (
                    <td key={i.id} className="px-4 py-3 font-extrabold text-brand">
                      {formatPrice(i.lowest_total_price)}
                      {i.best_verified_deal && (
                        <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs font-medium text-slate-600">
                          <span>via</span>
                          <PlatformLogo
                            slug={i.best_verified_deal.merchant_slug}
                            name={i.best_verified_deal.merchant_name}
                            size="xs"
                          />
                          {i.best_verified_deal.is_demo && (
                            <span className="text-[11px] text-slate-400">(Demo)</span>
                          )}
                        </div>
                      )}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="px-4 py-3 font-medium text-slate-500">Verified Savings</td>
                  {items.map((i) => (
                    <td key={i.id} className="px-4 py-3 text-emerald-700 font-semibold">
                      {i.verified_savings > 0 ? formatPrice(i.verified_savings) : "—"}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="px-4 py-3 font-medium text-slate-500">Merchant Offers</td>
                  {items.map((i) => {
                    const lowestOfferTotal =
                      i.best_verified_deal?.total_price ?? i.lowest_total_price;
                    return (
                      <td key={i.id} className="px-4 py-3">
                        <div className="space-y-2.5">
                          {sortedOffers(i).map((o) => {
                            const isBest =
                              String(o.availability || "").toLowerCase() === "in stock"
                                ? Number(o.total_price) === Number(lowestOfferTotal) &&
                                  o.merchant_slug ===
                                    (i.best_verified_deal?.merchant_slug || o.merchant_slug)
                                : false;
                            const discountPct =
                              i.mrp && Number(i.mrp) > Number(o.total_price)
                                ? Math.round(((Number(i.mrp) - Number(o.total_price)) / Number(i.mrp)) * 100)
                                : 0;

                            return (
                              <div
                                key={`${o.merchant_slug}-${o.variant_key}`}
                                className={`rounded-xl border p-2.5 text-xs ${
                                  isBest
                                    ? "border-emerald-300 bg-emerald-50/60"
                                    : "border-slate-100 bg-slate-50/60"
                                }`}
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <PlatformLogo
                                      slug={o.merchant_slug}
                                      name={o.merchant_name}
                                      size="xs"
                                    />
                                    {isBest && (
                                      <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-extrabold text-white">
                                        BEST DEAL
                                      </span>
                                    )}
                                    {o.is_demo && (
                                      <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold text-slate-500 ring-1 ring-slate-200">
                                        Demo Estimate
                                      </span>
                                    )}
                                  </div>
                                  <span className="font-extrabold text-slate-900">
                                    {formatPrice(o.total_price)}
                                  </span>
                                </div>

                                <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
                                  <span>
                                    Price {formatPrice(o.price)}
                                    {discountPct > 0 ? ` (${discountPct}% OFF)` : ""}
                                    {o.delivery_charge > 0
                                      ? ` + ${formatPrice(o.delivery_charge)} delivery`
                                      : " · Free delivery"}
                                  </span>
                                  {o.product_url && (
                                    <a
                                      href={o.product_url}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="font-bold text-brand hover:underline"
                                    >
                                      View Deal ↗
                                    </a>
                                  )}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </td>
                    );
                  })}
                </tr>
                {specKeys.map((key) => (
                  <tr key={key}>
                    <td className="px-4 py-3 font-medium text-slate-500">{key}</td>
                    {items.map((i) => (
                      <td key={i.id} className="px-4 py-3 text-slate-700">
                        {i.specs?.[key] || "—"}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}
