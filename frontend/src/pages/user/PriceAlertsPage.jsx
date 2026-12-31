import { useCallback, useEffect, useRef, useState } from "react";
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
  const [variantKey, setVariantKey] = useState("");
  const [targetPrice, setTargetPrice] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState({ product_id: "", variant_key: "", target_price: "" });
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [savingEditId, setSavingEditId] = useState("");
  const [busyAlertId, setBusyAlertId] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const createLockRef = useRef(false);
  const initializedRef = useRef(false);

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
      if (prods.length && !initializedRef.current) {
        initializedRef.current = true;
        setProductId(prods[0].id);
        setTargetPrice(String(Math.max(1, Math.round((prods[0].lowest_total_price || prods[0].price) * 0.9))));
      }
    } catch (err) {
      setError(errorMessage(err, "Unable to load price alerts."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  function handleProductSelect(newPid) {
    setProductId(newPid);
    const prod = products.find((p) => p.id === newPid);
    if (prod) {
      setTargetPrice(String(Math.max(1, Math.round((prod.lowest_total_price || prod.price) * 0.9))));
    }
  }

  async function handleCreate(event) {
    event.preventDefault();
    if (createLockRef.current || creating) return;

    setError("");
    setSuccess("");
    const parsedTarget = Number(targetPrice);
    if (!productId) {
      setError("Select a product.");
      return;
    }
    if (!Number.isFinite(parsedTarget) || parsedTarget <= 0) {
      setError("Target price must be greater than 0.");
      return;
    }

    createLockRef.current = true;
    setCreating(true);
    try {
      const payload = {
        product_id: productId,
        target_price: parsedTarget,
      };
      if (variantKey.trim()) payload.variant_key = variantKey.trim();
      const { data } = await api.post("/alerts", payload);
      if (data.alert) {
        setAlerts((prev) =>
          prev.some((a) => a.alert_id === data.alert.alert_id)
            ? prev.map((a) => (a.alert_id === data.alert.alert_id ? data.alert : a))
            : [data.alert, ...prev]
        );
      }
      setVariantKey("");
      setSuccess(
        data.alert?.status === "triggered"
          ? "Price alert created and immediately matched the current lowest price!"
          : "Price alert created."
      );
    } catch (err) {
      if (err.response?.status === 409) {
        setError(
          err.response?.data?.error ||
            "An active price alert already exists for this product, variant, and target price."
        );
      } else {
        setError(errorMessage(err, "Could not create alert."));
      }
    } finally {
      createLockRef.current = false;
      setCreating(false);
    }
  }

  function startEdit(alert) {
    setEditingId(alert.alert_id);
    setEditForm({
      product_id: alert.product_id,
      variant_key: alert.variant_key || "",
      target_price: String(alert.target_price),
    });
  }

  async function saveEdit(event, alertId) {
    event.preventDefault();
    if (savingEditId === alertId) return;

    setError("");
    setSuccess("");
    setSavingEditId(alertId);
    try {
      const { data } = await api.patch(`/alerts/${alertId}`, {
        product_id: editForm.product_id,
        variant_key: editForm.variant_key.trim(),
        target_price: Number(editForm.target_price),
      });
      setAlerts((prev) => prev.map((a) => (a.alert_id === alertId ? data.alert : a)));
      setEditingId(null);
      setSuccess("Price alert updated and recalculated.");
    } catch (err) {
      setError(errorMessage(err, "Could not update alert."));
    } finally {
      setSavingEditId("");
    }
  }

  async function toggleStatus(alert) {
    if (busyAlertId === alert.alert_id) return;
    const next = alert.status === "paused" ? "active" : "paused";
    setError("");
    setSuccess("");
    setBusyAlertId(alert.alert_id);
    try {
      const { data } = await api.patch(`/alerts/${alert.alert_id}`, { status: next });
      setAlerts((prev) => prev.map((a) => (a.alert_id === alert.alert_id ? data.alert : a)));
    } catch (err) {
      setError(errorMessage(err, "Could not update alert."));
    } finally {
      setBusyAlertId("");
    }
  }

  async function removeAlert(alertId) {
    if (busyAlertId === alertId) return;
    setError("");
    setSuccess("");
    setBusyAlertId(alertId);
    try {
      await api.delete(`/alerts/${alertId}`);
      setAlerts((prev) => prev.filter((a) => a.alert_id !== alertId));
    } catch (err) {
      setError(errorMessage(err, "Could not delete alert."));
    } finally {
      setBusyAlertId("");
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
            Get notified via in-app alert and email when a product or variant hits your target total price.
          </p>
        </div>

        <Alert type="error" message={error} onClose={() => setError("")} />
        <Alert type="success" message={success} onClose={() => setSuccess("")} />

        <form onSubmit={handleCreate} className="card grid gap-4 sm:grid-cols-4 sm:items-end">
          <div className="sm:col-span-2">
            <label className="label">Product</label>
            <select
              value={productId}
              onChange={(e) => handleProductSelect(e.target.value)}
              className="input"
              disabled={creating}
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
            <label className="label">Variant (optional)</label>
            <input
              type="text"
              placeholder="e.g. Black / 128GB"
              value={variantKey}
              onChange={(e) => setVariantKey(e.target.value)}
              disabled={creating}
              className="input"
            />
          </div>
          <div>
            <label className="label">Target Price (₹)</label>
            <input
              type="number"
              min="1"
              step="0.01"
              required
              value={targetPrice}
              onChange={(e) => setTargetPrice(e.target.value)}
              disabled={creating}
              className="input"
            />
          </div>
          <div className="sm:col-span-4 flex justify-end">
            <button type="submit" disabled={!productId || creating} className="btn-primary">
              {creating ? "Creating..." : "Create Price Alert"}
            </button>
          </div>
        </form>

        {loading ? (
          <div className="card p-8 text-center text-sm text-slate-500">Loading alerts...</div>
        ) : alerts.length === 0 ? (
          <div className="card py-12 text-center text-sm text-slate-500">
            No price alerts yet. Create one above to monitor a product!
          </div>
        ) : (
          <div className="space-y-3">
            {alerts.map((a) => {
              const isEditing = editingId === a.alert_id;
              const isBusy = busyAlertId === a.alert_id;
              return (
                <div key={a.alert_id} className="card space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-4">
                    <div className="flex items-center gap-4">
                      <div className="h-14 w-14 shrink-0 overflow-hidden rounded-xl bg-slate-100 p-1">
                        <ProductImage src={a.product_image} alt={a.product_name} fallbackText="" />
                      </div>
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Link to={`/products/${a.product_id}`} className="font-bold text-slate-900 hover:text-brand">
                            {a.product_name}
                          </Link>
                          {a.variant_key && (
                            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                              {a.variant_key}
                            </span>
                          )}
                          {a.current_price_label && (
                            <span className={a.current_price_is_demo ? "badge-demo" : "badge-live"}>
                              {a.current_price_label}
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-500">
                          Target: <strong className="text-brand">{formatPrice(a.target_price)}</strong>
                          {a.current_price != null && (
                            <>
                              {" · "}Current: <strong className="text-slate-800">{formatPrice(a.current_price)}</strong>
                              {a.current_merchant ? ` (${a.current_merchant})` : ""}
                            </>
                          )}
                          {a.price_difference != null && (
                            <span className={`ml-2 font-semibold ${a.target_reached ? "text-emerald-700" : "text-amber-700"}`}>
                              {a.target_reached
                                ? "Target reached!"
                                : `${formatPrice(a.price_difference)} above target`}
                            </span>
                          )}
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
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => (isEditing ? setEditingId(null) : startEdit(a))}
                        className="btn-secondary py-1.5 text-xs"
                      >
                        {isEditing ? "Cancel" : "Edit"}
                      </button>
                      {a.status !== "triggered" && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => toggleStatus(a)}
                          className="btn-secondary py-1.5 text-xs"
                        >
                          {a.status === "paused" ? "Resume" : "Pause"}
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => removeAlert(a.alert_id)}
                        className="rounded-xl border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-600 hover:bg-red-50 disabled:opacity-50"
                      >
                        Delete
                      </button>
                    </div>
                  </div>

                  {isEditing && (
                    <form
                      onSubmit={(e) => saveEdit(e, a.alert_id)}
                      className="grid gap-3 rounded-xl border border-violet-100 bg-violet-50/60 p-4 sm:grid-cols-4 sm:items-end"
                    >
                      <div className="sm:col-span-2">
                        <label className="label">Product</label>
                        <select
                          className="input"
                          value={editForm.product_id}
                          disabled={savingEditId === a.alert_id}
                          onChange={(e) => setEditForm((f) => ({ ...f, product_id: e.target.value }))}
                        >
                          {products.map((p) => (
                            <option key={p.id} value={p.id}>{p.name}</option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="label">Variant</label>
                        <input
                          className="input"
                          placeholder="Optional"
                          value={editForm.variant_key}
                          disabled={savingEditId === a.alert_id}
                          onChange={(e) => setEditForm((f) => ({ ...f, variant_key: e.target.value }))}
                        />
                      </div>
                      <div>
                        <label className="label">Target (₹)</label>
                        <input
                          type="number"
                          min="1"
                          step="0.01"
                          required
                          className="input"
                          value={editForm.target_price}
                          disabled={savingEditId === a.alert_id}
                          onChange={(e) => setEditForm((f) => ({ ...f, target_price: e.target.value }))}
                        />
                      </div>
                      <div className="sm:col-span-4 flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          disabled={savingEditId === a.alert_id}
                          className="btn-secondary py-1.5 text-xs"
                        >
                          Cancel
                        </button>
                        <button
                          type="submit"
                          disabled={savingEditId === a.alert_id}
                          className="btn-primary py-1.5 text-xs"
                        >
                          {savingEditId === a.alert_id ? "Saving..." : "Save & Recalculate"}
                        </button>
                      </div>
                    </form>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
