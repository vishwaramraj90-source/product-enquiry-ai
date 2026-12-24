import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import ProductImage from "../components/ProductImage";
import { api, errorMessage, formatPrice } from "../lib/api";

export default function ComparePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [allProducts, setAllProducts] = useState([]);
  const [items, setItems] = useState([]);
  const [specKeys, setSpecKeys] = useState([]);
  const [aiInsight, setAiInsight] = useState(null);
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

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      <main className="mx-auto max-w-7xl px-5 py-10 space-y-6">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-brand">Side-by-Side Comparison</p>
          <h1 className="mt-1 text-3xl font-bold text-slate-900">Compare Products &amp; Platform Prices</h1>
          <p className="mt-1 text-sm text-slate-500">
            Select up to 4 products to compare verified specifications, merchant offers, and total landed prices.
          </p>
        </div>

        {/* Selector */}
        {allProducts.length > 0 && (
          <div className="card">
            <p className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-500">
              Choose products to compare (max 4)
            </p>
            <div className="flex flex-wrap gap-2">
              {allProducts.map((p) => {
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
            </div>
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
                        <span className="block text-xs font-medium text-slate-500">
                          via {i.best_verified_deal.merchant_name}
                          {i.best_verified_deal.is_demo ? " (Demo)" : ""}
                        </span>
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
                  {items.map((i) => (
                    <td key={i.id} className="px-4 py-3">
                      <div className="space-y-1.5">
                        {i.offers.map((o) => (
                          <div key={`${o.merchant_slug}-${o.variant_key}`} className="flex items-center justify-between text-xs">
                            <span className="text-slate-600">{o.merchant_name}</span>
                            <span className="font-semibold text-slate-900">{formatPrice(o.total_price)}</span>
                          </div>
                        ))}
                      </div>
                    </td>
                  ))}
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
