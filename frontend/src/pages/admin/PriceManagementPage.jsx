import { useCallback, useEffect, useState } from "react";
import Alert from "../../components/Alert";
import PlatformLogo from "../../components/PlatformLogo";
import { api, errorMessage, formatPrice } from "../../lib/api";

export default function PriceManagementPage() {
  const [products, setProducts] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [offers, setOffers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [snapBusy, setSnapBusy] = useState(false);

  const [form, setForm] = useState({
    merchant_slug: "amazon",
    price: "",
    delivery_charge: "0",
    availability: "In stock",
    variant_key: "Standard",
    product_url: "",
    is_demo: false,
  });

  const loadOffers = useCallback(async (pid) => {
    if (!pid) return;
    try {
      const { data } = await api.get(`/admin/products/${pid}/offers`);
      setOffers(data.offers || []);
    } catch (err) {
      setError(errorMessage(err, "Unable to load product offers."));
    }
  }, []);

  useEffect(() => {
    api
      .get("/admin/products")
      .then((res) => {
        const list = res.data.products || [];
        setProducts(list);
        if (list.length > 0) {
          setSelectedId(list[0].id);
          setForm((prev) => ({ ...prev, price: String(list[0].price) }));
          loadOffers(list[0].id);
        }
      })
      .catch((err) => setError(errorMessage(err, "Unable to load products.")))
      .finally(() => setLoading(false));
  }, [loadOffers]);

  async function handleSaveOffer(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      const { data } = await api.post(`/admin/products/${selectedId}/offers`, {
        ...form,
        price: Number(form.price),
        delivery_charge: Number(form.delivery_charge || 0),
      });
      setSuccess(
        `${data.message}${data.alerts_triggered ? ` (${data.alerts_triggered} price alert triggered!)` : ""}`
      );
      await loadOffers(selectedId);
    } catch (err) {
      setError(errorMessage(err, "Could not save offer."));
    }
  }

  async function runSnapshots() {
    setSnapBusy(true);
    setError("");
    setSuccess("");
    try {
      const { data } = await api.post("/admin/price-snapshots/run");
      setSuccess(
        `Recorded ${data.snapshots_created} price snapshots. Alerts triggered: ${data.alerts_triggered}.`
      );
    } catch (err) {
      setError(errorMessage(err, "Snapshot run failed."));
    } finally {
      setSnapBusy(false);
    }
  }

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Price &amp; Offer Management</h1>
          <p className="text-sm text-slate-500">
            Update verified merchant offers, delivery charges, price snapshots, and trigger alerts.
          </p>
        </div>
        <button type="button" onClick={runSnapshots} disabled={snapBusy} className="btn-primary">
          {snapBusy ? "Recording..." : "Run Daily Price Snapshot"}
        </button>
      </div>

      <Alert type="error" message={error} onClose={() => setError("")} />
      <Alert type="success" message={success} onClose={() => setSuccess("")} />

      {loading ? (
        <div className="card p-8 text-sm text-slate-500">Loading products...</div>
      ) : (
        <>
          <form onSubmit={handleSaveOffer} className="card space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <label className="label">Product</label>
                <select
                  className="input"
                  value={selectedId}
                  onChange={(e) => {
                    const pid = e.target.value;
                    setSelectedId(pid);
                    const p = products.find((x) => x.id === pid);
                    if (p) setForm((prev) => ({ ...prev, price: String(p.price) }));
                    loadOffers(pid);
                  }}
                >
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label">Platform</label>
                <select
                  className="input"
                  value={form.merchant_slug}
                  onChange={(e) => setForm({ ...form, merchant_slug: e.target.value })}
                >
                  <option value="amazon">Amazon</option>
                  <option value="flipkart">Flipkart</option>
                  <option value="meesho">Meesho</option>
                  <option value="myntra">Myntra</option>
                </select>
              </div>
              <div>
                <label className="label">Variant</label>
                <input
                  className="input"
                  value={form.variant_key}
                  onChange={(e) => setForm({ ...form, variant_key: e.target.value })}
                />
              </div>
              <div>
                <label className="label">Offer Price (₹)</label>
                <input
                  type="number"
                  min="1"
                  step="0.01"
                  required
                  className="input"
                  value={form.price}
                  onChange={(e) => setForm({ ...form, price: e.target.value })}
                />
              </div>
              <div>
                <label className="label">Delivery Charge (₹)</label>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  className="input"
                  value={form.delivery_charge}
                  onChange={(e) => setForm({ ...form, delivery_charge: e.target.value })}
                />
              </div>
              <div>
                <label className="label">Availability</label>
                <select
                  className="input"
                  value={form.availability}
                  onChange={(e) => setForm({ ...form, availability: e.target.value })}
                >
                  <option value="In stock">In stock</option>
                  <option value="Out of stock">Out of stock</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="label">Merchant Product URL</label>
                <input
                  type="url"
                  className="input"
                  placeholder="https://..."
                  value={form.product_url}
                  onChange={(e) => setForm({ ...form, product_url: e.target.value })}
                />
              </div>
              <div className="flex items-end">
                <label className="flex items-center gap-2 text-sm text-slate-700 pb-2">
                  <input
                    type="checkbox"
                    checked={form.is_demo}
                    onChange={(e) => setForm({ ...form, is_demo: e.target.checked })}
                    className="h-4 w-4 rounded border-slate-300 text-brand focus:ring-brand"
                  />
                  Mark as Demo Estimate
                </label>
              </div>
            </div>
            <button type="submit" disabled={!selectedId} className="btn-primary">
              Save Merchant Offer
            </button>
          </form>

          <div className="card overflow-x-auto p-0">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Platform</th>
                  <th className="px-4 py-3">Variant</th>
                  <th className="px-4 py-3">Price</th>
                  <th className="px-4 py-3">Delivery</th>
                  <th className="px-4 py-3">Total</th>
                  <th className="px-4 py-3">Source</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {offers.map((o) => (
                  <tr key={`${o.merchant_slug}-${o.variant_key}`}>
                    <td className="px-4 py-3 font-bold text-slate-900">
                      <PlatformLogo slug={o.merchant_slug} name={o.merchant_name} size="sm" />
                    </td>
                    <td className="px-4 py-3 text-slate-600">{o.variant_key}</td>
                    <td className="px-4 py-3 text-slate-800">{formatPrice(o.price)}</td>
                    <td className="px-4 py-3 text-slate-600">
                      {o.delivery_charge > 0 ? formatPrice(o.delivery_charge) : "Free"}
                    </td>
                    <td className="px-4 py-3 font-bold text-brand">{formatPrice(o.total_price)}</td>
                    <td className="px-4 py-3">
                      <span className={o.is_demo ? "badge-demo" : "badge-live"}>
                        {o.source_label || (o.is_demo ? "Demo Estimate" : "Admin Verified")}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs font-semibold text-slate-700">{o.availability}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
