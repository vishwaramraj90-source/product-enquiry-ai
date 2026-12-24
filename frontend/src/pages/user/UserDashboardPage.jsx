import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import Footer from "../../components/Footer";
import Navbar from "../../components/Navbar";
import ProductImage from "../../components/ProductImage";
import { api, errorMessage, formatPrice } from "../../lib/api";

export default function UserDashboardPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState(null);
  const [recent, setRecent] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/user/dashboard")
      .then((res) => {
        setSummary(res.data.summary);
        setRecent(res.data.recently_viewed || []);
      })
      .catch((err) => setError(errorMessage(err, "Unable to load your dashboard.")))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-7xl px-5 py-10 space-y-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="badge-brand">Shopper Dashboard</span>
            <h1 className="mt-2 text-3xl font-bold text-slate-900">
              Welcome back, {user?.name || "Shopper"}
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              Track your saved products, active price alerts, and recent views.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link to="/search" className="btn-primary">Browse Deals</Link>
            <Link to="/profile" className="btn-secondary">Account Settings</Link>
          </div>
        </div>

        {error && (
          <div className="card border border-red-200 bg-red-50 text-sm text-red-700">{error}</div>
        )}

        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[1, 2, 3, 4].map((i) => <div key={i} className="card h-28 animate-pulse bg-slate-200/70" />)}
          </div>
        ) : summary ? (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Link to="/wishlist" className="card transition hover:ring-brand/40">
                <p className="text-xs font-semibold uppercase text-slate-500">Wishlist</p>
                <p className="mt-2 text-3xl font-extrabold text-brand">{summary.wishlist_count}</p>
              </Link>
              <Link to="/alerts" className="card transition hover:ring-brand/40">
                <p className="text-xs font-semibold uppercase text-slate-500">Active Price Alerts</p>
                <p className="mt-2 text-3xl font-extrabold text-slate-900">{summary.active_alerts_count}</p>
              </Link>
              <Link to="/alerts" className="card transition hover:ring-brand/40">
                <p className="text-xs font-semibold uppercase text-slate-500">Triggered Alerts</p>
                <p className="mt-2 text-3xl font-extrabold text-emerald-600">{summary.triggered_alerts_count}</p>
              </Link>
              <Link to="/notifications" className="card transition hover:ring-brand/40">
                <p className="text-xs font-semibold uppercase text-slate-500">Unread Notifications</p>
                <p className="mt-2 text-3xl font-extrabold text-rose-600">{summary.unread_notifications}</p>
              </Link>
            </div>

            <section className="card space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-lg font-bold text-slate-900">Recently Viewed Products</h2>
                <Link to="/recently-viewed" className="text-xs font-semibold text-brand hover:underline">
                  View all →
                </Link>
              </div>

              {recent.length === 0 ? (
                <p className="text-sm text-slate-500">
                  You haven&apos;t viewed any products yet. Start exploring to track price trends!
                </p>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {recent.map((item) => (
                    <Link
                      key={item.id}
                      to={`/products/${item.id}`}
                      className="flex items-center gap-3 rounded-xl border border-slate-200 p-3 transition hover:border-brand/40 hover:bg-violet-50/40"
                    >
                      <div className="h-16 w-16 shrink-0 overflow-hidden rounded-lg bg-slate-100 p-1">
                        <ProductImage src={item.image_url} alt={item.name} fallbackText="" />
                      </div>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-bold text-slate-900">{item.name}</p>
                        <p className="text-xs text-slate-500">{item.category}</p>
                        <p className="mt-1 text-sm font-extrabold text-brand">{formatPrice(item.price)}</p>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </section>
          </>
        ) : null}
      </main>
      <Footer />
    </div>
  );
}
