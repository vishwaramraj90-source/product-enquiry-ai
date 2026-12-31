import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import Alert from "../../components/Alert";
import Footer from "../../components/Footer";
import Navbar from "../../components/Navbar";
import PlatformLogo from "../../components/PlatformLogo";
import ProductImage from "../../components/ProductImage";
import { api, errorMessage, formatPrice } from "../../lib/api";

export default function WishlistPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [alertBusyId, setAlertBusyId] = useState("");
  const alertLockRef = useRef(false);

  const load = useCallback(() => {
    setLoading(true);
    api
      .get("/wishlist")
      .then((res) => setItems(res.data.items || []))
      .catch((err) => setError(errorMessage(err, "Unable to load wishlist.")))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function remove(productId) {
    try {
      await api.delete(`/wishlist/${productId}`);
      setItems((prev) => prev.filter((i) => i.product_id !== productId));
    } catch (err) {
      setError(errorMessage(err, "Could not remove item."));
    }
  }

  async function quickAlert(item) {
    if (alertLockRef.current || alertBusyId === item.product_id) return;
    alertLockRef.current = true;
    setAlertBusyId(item.product_id);
    setError("");
    setSuccess("");
    const current = Number(item.lowest_price || item.price || 0);
    const suggestedTarget = Math.max(1, Math.round(current * 0.9));
    try {
      await api.post("/alerts", {
        product_id: item.product_id,
        target_price: suggestedTarget,
      });
      setSuccess(
        `Quick Price Alert set for ${item.name} at ${formatPrice(suggestedTarget)} (10% below current price).`
      );
    } catch (err) {
      if (err.response?.status === 409) {
        setError(
          err.response?.data?.error ||
            `An active price alert already exists for ${item.name} at ${formatPrice(suggestedTarget)}.`
        );
      } else {
        setError(errorMessage(err, "Could not set quick price alert."));
      }
    } finally {
      alertLockRef.current = false;
      setAlertBusyId("");
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-6xl px-5 py-10 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="section-eyebrow">Saved Collection</p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">My Wishlist</h1>
            <p className="mt-1 text-sm text-slate-500">Saved products and their current lowest prices.</p>
          </div>
          <Link to="/search" className="btn-primary">Discover More</Link>
        </div>

        <Alert type="error" message={error} onClose={() => setError("")} />
        <Alert type="success" message={success} onClose={() => setSuccess("")} />

        {loading ? (
          <div className="card p-10 text-center text-sm text-slate-500">Loading wishlist...</div>
        ) : items.length === 0 ? (
          <div className="card py-14 text-center">
            <h2 className="text-lg font-bold text-slate-800">Your wishlist is empty</h2>
            <p className="mt-1 text-sm text-slate-500">Save products you want to monitor and compare.</p>
            <Link to="/search" className="btn-primary mt-4">Browse Products</Link>
          </div>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((item) => (
              <article key={item.product_id} className="card-interactive flex flex-col gap-3">
                <Link
                  to={`/products/${item.product_id}`}
                  className="flex h-44 items-center justify-center rounded-xl bg-gradient-to-b from-slate-50 to-violet-50/30 p-3"
                >
                  <ProductImage src={item.image_url} alt={item.name} />
                </Link>
                <div>
                  <p className="text-xs font-bold uppercase tracking-wide text-brand">{item.category}</p>
                  <Link to={`/products/${item.product_id}`} className="mt-1 block font-bold text-slate-900 hover:text-brand">
                    {item.name}
                  </Link>
                  <p className="mt-2 text-xl font-extrabold text-slate-900">
                    {formatPrice(item.lowest_price || item.price)}
                  </p>
                  {item.best_merchant && (
                    <div className="mt-1 flex items-center gap-1.5">
                      <PlatformLogo slug={item.best_merchant_slug} name={item.best_merchant} size="xs" showName={false} />
                      <p className="text-xs font-medium text-emerald-700">Best on {item.best_merchant}</p>
                    </div>
                  )}
                </div>
                <div className="mt-auto space-y-2 pt-2">
                  <div className="flex gap-2">
                    <Link to={`/products/${item.product_id}`} className="btn-primary flex-1 py-2 text-xs">
                      Compare Offers
                    </Link>
                    <button
                      type="button"
                      disabled={alertBusyId === item.product_id}
                      onClick={() => quickAlert(item)}
                      className="btn-secondary px-3 py-2 text-xs"
                    >
                      {alertBusyId === item.product_id ? "Setting..." : "Set Alert"}
                    </button>
                  </div>
                  <button
                    type="button"
                    onClick={() => remove(item.product_id)}
                    className="w-full rounded-xl py-1.5 text-xs font-semibold text-red-600 transition hover:bg-red-50"
                  >
                    Remove from wishlist
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
