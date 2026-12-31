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

  const statCards = summary
    ? [
        { to: "/wishlist", label: "Wishlist", value: summary.wishlist_count, color: "text-brand", sub: "Saved items" },
        { to: "/alerts", label: "Active Price Alerts", value: summary.active_alerts_count, color: "text-slate-900", sub: "Monitoring 24/7" },
        { to: "/alerts", label: "Triggered Alerts", value: summary.triggered_alerts_count, color: "text-emerald-600", sub: "Target reached" },
        { to: "/notifications", label: "Unread Notifications", value: summary.unread_notifications, color: "text-rose-600", sub: "Updates & replies" },
      ]
    : [];

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-7xl px-5 py-10 space-y-8">
        <div className="rounded-3xl bg-gradient-to-r from-[#1b1040] via-[#3b1d84] to-[#6d28d9] p-6 text-white shadow-soft sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="inline-flex rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-semibold">
                Shopper Dashboard
              </span>
              <h1 className="mt-3 text-3xl font-extrabold">
                Welcome back, {user?.name || "Shopper"}
              </h1>
              <p className="mt-1 text-sm text-violet-100/90">
                Track your saved products, active price alerts, and recent views.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link to="/alerts" className="rounded-xl bg-white px-4 py-2.5 text-sm font-bold text-brand shadow-sm transition hover:bg-violet-50">
                Set Price Alert
              </Link>
              <Link to="/search" className="rounded-xl border border-white/25 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white backdrop-blur transition hover:bg-white/20">
                Browse Deals
              </Link>
              <Link to="/profile" className="rounded-xl border border-white/25 bg-transparent px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-white/10">
                Profile
              </Link>
            </div>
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
              {statCards.map((s) => (
                <Link key={s.label} to={s.to} className="card-interactive block">
                  <p className="text-xs font-bold uppercase tracking-wider text-slate-500">{s.label}</p>
                  <p className={`mt-2 text-3xl font-extrabold ${s.color}`}>{s.value}</p>
                  <p className="mt-1 text-xs text-slate-400">{s.sub}</p>
                </Link>
              ))}
            </div>

            <section className="card space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-lg font-bold text-slate-900">Recently Viewed Products</h2>
                <Link to="/recently-viewed" className="text-xs font-semibold text-brand hover:underline">
                  View all →
                </Link>
              </div>

              {recent.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 p-8 text-center">
                  <p className="text-sm text-slate-500">
                    You haven&apos;t viewed any products yet. Start exploring to track price trends!
                  </p>
                  <Link to="/search" className="btn-primary mt-4 text-xs">Explore Products</Link>
                </div>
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
