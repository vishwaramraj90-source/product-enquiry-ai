import { useEffect, useState } from "react";
import Alert from "../../components/Alert";
import PlatformLogo from "../../components/PlatformLogo";
import { api, errorMessage, formatPrice } from "../../lib/api";

export default function AnalyticsPage() {
  const [analytics, setAnalytics] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      api.get("/admin/analytics"),
      api.get("/admin/activity-logs").catch(() => ({ data: { logs: [] } })),
    ])
      .then(([aRes, lRes]) => {
        setAnalytics(aRes.data);
        setLogs(lRes.data.logs || []);
      })
      .catch((err) => setError(errorMessage(err, "Unable to load analytics.")))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <p className="text-sm text-slate-500">Loading analytics...</p>;
  }

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Analytics &amp; Reports</h1>
        <p className="text-sm text-slate-500">Platform growth, category distribution, price updates, and admin audit trail.</p>
      </div>

      <Alert type="error" message={error} onClose={() => setError("")} />

      {analytics && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="card">
              <p className="text-xs text-slate-500">Registered Users</p>
              <p className="mt-1 text-3xl font-extrabold text-brand">{analytics.overview.total_users}</p>
            </div>
            <div className="card">
              <p className="text-xs text-slate-500">Tracked Products</p>
              <p className="mt-1 text-3xl font-extrabold text-slate-900">{analytics.overview.tracked_products}</p>
            </div>
            <div className="card">
              <p className="text-xs text-slate-500">Active Price Alerts</p>
              <p className="mt-1 text-3xl font-extrabold text-amber-600">{analytics.overview.active_price_alerts}</p>
            </div>
            <div className="card">
              <p className="text-xs text-slate-500">Merchant Offers</p>
              <p className="mt-1 text-3xl font-extrabold text-emerald-600">{analytics.overview.total_merchant_offers}</p>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="card space-y-3">
              <h2 className="text-lg font-bold text-slate-900">Products by Category</h2>
              {analytics.category_breakdown.map((row) => (
                <div key={row.category} className="space-y-1">
                  <div className="flex justify-between text-xs font-semibold">
                    <span>{row.category}</span>
                    <span>{row.count}</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-brand"
                      style={{
                        width: `${Math.min(
                          100,
                          Math.round((row.count / Math.max(1, analytics.overview.total_products)) * 100)
                        )}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>

            <div className="card space-y-3">
              <h2 className="text-lg font-bold text-slate-900">Recent Price Changes</h2>
              {analytics.recent_price_changes.length === 0 ? (
                <p className="text-sm text-slate-500">No recorded price snapshots yet.</p>
              ) : (
                <div className="divide-y divide-slate-100 text-xs">
                  {analytics.recent_price_changes.map((c, idx) => (
                    <div key={idx} className="flex items-center justify-between py-2">
                      <div>
                        <p className="font-bold text-slate-900">{c.product_name}</p>
                        <PlatformLogo slug={c.merchant_slug} name={c.merchant_name} size="xs" nameClassName="text-slate-500 font-medium" />
                      </div>
                      <span className="font-extrabold text-brand">{formatPrice(c.price)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="card space-y-3">
            <h2 className="text-lg font-bold text-slate-900">Admin Activity Logs</h2>
            {logs.length === 0 ? (
              <p className="text-sm text-slate-500">No admin activity recorded yet.</p>
            ) : (
              <div className="divide-y divide-slate-100 text-xs">
                {logs.map((l) => (
                  <div key={l.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                    <div>
                      <span className="font-bold text-slate-900">{l.action}</span>
                      <span className="text-slate-500"> · {l.target_type} · {l.details}</span>
                    </div>
                    <span className="text-slate-400">
                      {l.created_at ? new Date(l.created_at).toLocaleString("en-IN") : ""}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </section>
  );
}
