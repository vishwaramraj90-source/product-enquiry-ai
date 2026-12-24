import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Alert from "../../components/Alert";
import Footer from "../../components/Footer";
import Navbar from "../../components/Navbar";
import ProductImage from "../../components/ProductImage";
import { api, errorMessage, formatPrice } from "../../lib/api";

export default function PriceAlertsPage() {
  const [alerts, setAlerts] = useState([]);
  const [products, setProducts] = useState([]);
  const [productId, setProductId] = useState("");
  const [targetPrice, setTargetPrice] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [alertRes, prodRes] = await Promise.all([
        api.get("/alerts"),
        api.get("/products"),
      ]);
      setAlerts(alertRes.data.alerts || []);
      const prods = prodRes.data.products || [];
      setProducts(prods);
      if (prods.length && !productId) {
        setProductId(prods[0].id);
        setTargetPrice(String(Math.max(1, Math.round(prods[0].price * 0.9))));
      }
    } catch (err) {
      setError(errorMessage(err, "Unable to load price alerts."));
    } finally {
      setLoading(false);
    }
  }, [productId]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleCreate(event) {
    event.preventDefault();
    setError("");
    setSuccess("");
    try {
      const { data } = await api.post("/alerts", {
        product_id: productId,
        target_price: Number(targetPrice),
      });
      setAlerts((prev) => [data.alert, ...prev]);
      setSuccess("Price alert created.");
    } catch (err) {
      setError(errorMessage(err, "Could not create alert."));
    }
  }

  async function toggleStatus(alert) {
    const next = alert.status === "paused" ? "active" : "paused";
    try {
      const { data } = await api.patch(`/alerts/${alert.alert_id}`, { status: next });
      setAlerts((prev) => prev.map((a) => (a.alert_id === alert.alert_id ? data.alert : a)));
    } catch (err) {
      setError(errorMessage(err, "Could not update alert."));
    }
  }

  async function removeAlert(alertId) {
    try {
      await api.delete(`/alerts/${alertId}`);
      setAlerts((prev) => prev.filter((a) => a.alert_id !== alertId));
    } catch (err) {
      setError(errorMessage(err, "Could not delete alert."));
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-6xl px-5 py-10 space-y-6">
        <div>
          <span className="badge-brand">Automated Monitoring</span>
          <h1 className="mt-2 text-3xl font-bold text-slate-900">Price Alerts</h1>
          <p className="mt-1 text-sm text-slate-500">
            Get notified via in-app alert and email when a product hits your target price.
          </p>
        </div>

        <Alert type="error" message={error} onClose={() => setError("")} />
        <Alert type="success" message={success} onClose={() => setSuccess("")} />

        <form onSubmit={handleCreate} className="card grid gap-4 sm:grid-cols-3 sm:items-end">
          <div>
            <label className="label">Product</label>
            <select
              value={productId}
              onChange={(e) => setProductId(e.target.value)}
              className="input"
              required
            >
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({formatPrice(p.lowest_total_price || p.price)})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Target Price (₹)</label>
            <input
              type="number"
              min="1"
              required
              value={targetPrice}
              onChange={(e) => setTargetPrice(e.target.value)}
              className="input"
            />
          </div>
          <button type="submit" disabled={!productId} className="btn-primary">
            Create Price Alert
          </button>
        </form>

        {loading ? (
          <div className="card p-8 text-center text-sm text-slate-500">Loading alerts...</div>
        ) : alerts.length === 0 ? (
          <div className="card py-12 text-center text-sm text-slate-500">
            No price alerts yet. Create one above to monitor a product!
          </div>
        ) : (
          <div className="space-y-3">
            {alerts.map((a) => (
              <div key={a.alert_id} className="card flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-4">
                  <div className="h-14 w-14 overflow-hidden rounded-xl bg-slate-100 p-1">
                    <ProductImage src={a.product_image} alt={a.product_name} fallbackText="" />
                  </div>
                  <div>
                    <Link to={`/products/${a.product_id}`} className="font-bold text-slate-900 hover:text-brand">
                      {a.product_name}
                    </Link>
                    <p className="text-xs text-slate-500">
                      Target: <strong className="text-brand">{formatPrice(a.target_price)}</strong>
                      {a.current_price != null && ` · Current: ${formatPrice(a.current_price)}`}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full px-3 py-1 text-xs font-bold uppercase ${
                      a.status === "triggered"
                        ? "bg-emerald-100 text-emerald-700"
                        : a.status === "paused"
                        ? "bg-slate-100 text-slate-600"
                        : "bg-violet-100 text-brand"
                    }`}
                  >
                    {a.status}
                  </span>
                  {a.status !== "triggered" && (
                    <button type="button" onClick={() => toggleStatus(a)} className="btn-secondary py-1.5 text-xs">
                      {a.status === "paused" ? "Resume" : "Pause"}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => removeAlert(a.alert_id)}
                    className="rounded-xl border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-600 hover:bg-red-50"
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
