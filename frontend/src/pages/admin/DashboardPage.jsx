import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../../lib/api";
import Alert from "../../components/Alert";
import ProductImage from "../../components/ProductImage";

function StatCard({ label, value, tone = "text-slate-900" }) {
  return (
    <div className="card">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className={`mt-2 text-3xl font-bold ${tone}`}>{value}</p>
    </div>
  );
}

export default function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [enquiries, setEnquiries] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [statsResponse, enquiriesResponse] = await Promise.all([
        api.get("/admin/stats"),
        api.get("/admin/enquiries"),
      ]);

      setStats(statsResponse.data);
      setEnquiries(enquiriesResponse.data.enquiries || []);

      api
        .get("/admin/analytics")
        .then((res) => setAnalytics(res.data))
        .catch(() => {});
    } catch (err) {
      setError(errorMessage(err, "Could not load dashboard information."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const newCount = enquiries.filter((e) => e.status === "New").length;
  const progressCount = enquiries.filter(
    (e) => e.status === "In Progress"
  ).length;
  const resolvedCount = enquiries.filter(
    (e) => e.status === "Resolved"
  ).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-500">
            Overview of products, stock and customer enquiries.
          </p>
        </div>

        <button
          type="button"
          onClick={load}
          disabled={loading}
          className="btn-secondary"
        >
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      <Alert type="error" message={error} />

      {loading && !stats ? (
        <p className="text-sm text-slate-500">Loading dashboard...</p>
      ) : stats ? (
        <>
          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-slate-900">
              Product Overview
            </h2>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <StatCard label="Total products" value={stats.total_products} />
              <StatCard label="Total stock" value={stats.total_stock} />
              <StatCard
                label={`Low stock (≤ ${stats.low_stock_threshold})`}
                value={stats.low_stock_count}
                tone={
                  stats.low_stock_count
                    ? "text-amber-600"
                    : "text-slate-900"
                }
              />
            </div>

            {analytics?.overview && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard label="Registered users" value={analytics.overview.total_users} tone="text-brand" />
                <StatCard label="Tracked products" value={analytics.overview.tracked_products} />
                <StatCard label="Active price alerts" value={analytics.overview.active_price_alerts} tone="text-amber-600" />
                <StatCard label="Merchant offers" value={analytics.overview.total_merchant_offers} tone="text-emerald-600" />
              </div>
            )}
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-slate-900">
              Customer Enquiry Overview
            </h2>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard label="Total enquiries" value={enquiries.length} />
              <StatCard
                label="New enquiries"
                value={newCount}
                tone="text-blue-600"
              />
              <StatCard
                label="In Progress"
                value={progressCount}
                tone="text-amber-600"
              />
              <StatCard
                label="Resolved"
                value={resolvedCount}
                tone="text-green-600"
              />
            </div>

            <div>
              <Link to="/admin/enquiries" className="btn-primary">
                Manage Enquiries
              </Link>
            </div>
          </section>

          <section className="card">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-lg font-semibold text-slate-900">
                Low-stock products
              </h2>
              <Link to="/admin/products/add" className="btn-primary">
                Add product
              </Link>
            </div>

            {stats.low_stock_products.length === 0 ? (
              <p className="mt-4 text-sm text-slate-500">
                All products are above the low-stock level.
              </p>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-4 py-2">Product</th>
                      <th className="px-4 py-2">Category</th>
                      <th className="px-4 py-2">Stock</th>
                      <th className="px-4 py-2 text-right">Action</th>
                    </tr>
                  </thead>

                  <tbody className="divide-y divide-slate-100">
                    {stats.low_stock_products.map((p) => (
                      <tr key={p.id}>
                        <td className="px-4 py-3 font-medium text-slate-900">
                          <div className="flex items-center gap-3">
                            {p.image_url && (
                              <div className="h-9 w-9 shrink-0 overflow-hidden rounded-md bg-slate-100 ring-1 ring-slate-200">
                                <ProductImage
                                  src={p.image_url}
                                  alt={p.name}
                                  className="h-full w-full object-contain"
                                  fallbackText=""
                                />
                              </div>
                            )}
                            <span>{p.name}</span>
                          </div>
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          {p.category}
                        </td>
                        <td className="px-4 py-3 font-semibold text-amber-600">
                          {p.stock}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <Link
                            to={`/admin/products/edit/${p.id}`}
                            className="font-semibold text-brand hover:underline"
                          >
                            Update stock
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      ) : null}
    </div>
  );
}
