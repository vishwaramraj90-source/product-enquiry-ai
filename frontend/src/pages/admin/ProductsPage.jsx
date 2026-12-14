import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, errorMessage, formatPrice } from "../../lib/api";
import { CATEGORIES } from "../../lib/constants";
import Alert from "../../components/Alert";
import ConfirmDialog from "../../components/ConfirmDialog";
import ProductImage from "../../components/ProductImage";

export default function ProductsPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(location.state?.flash || "");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [pendingDelete, setPendingDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  // Clear the one-time flash message from navigation state so a refresh does not repeat it.
  useEffect(() => {
    if (location.state?.flash) navigate(location.pathname, { replace: true, state: null });
  }, [location.pathname, location.state, navigate]);

  // Debounced fetch for search and category filters.
  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(async () => {
      setLoading(true);
      setError("");
      try {
        const params = {};
        if (search.trim()) params.search = search.trim();
        if (category) params.category = category;
        const { data } = await api.get("/admin/products", { params });
        if (!cancelled) setProducts(data.products);
      } catch (err) {
        if (!cancelled) setError(errorMessage(err, "Could not load products."));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 300);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [search, category, refreshKey]);

  async function confirmDelete() {
    if (!pendingDelete) return;
    setDeleting(true);
    try {
      await api.delete(`/admin/products/${pendingDelete.id}`);
      setSuccess(`"${pendingDelete.name}" was deleted.`);
      setPendingDelete(null);
      setRefreshKey((k) => k + 1);
    } catch (err) {
      setError(errorMessage(err, "Could not delete the product."));
      setPendingDelete(null);
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Products</h1>
          <p className="text-sm text-slate-500">Manage the catalogue shown to customers.</p>
        </div>
        <Link to="/admin/products/add" className="btn-primary">Add product</Link>
      </div>

      <Alert type="success" message={success} onClose={() => setSuccess("")} />
      <Alert type="error" message={error} onClose={() => setError("")} />

      <div className="card grid grid-cols-1 gap-3 sm:grid-cols-3">
        <input className="input sm:col-span-2" type="search" placeholder="Search by product name" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search products" />
        <select className="input" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Filter by category">
          <option value="">All categories</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </div>

      <div className="card overflow-hidden p-0">
        {loading && products.length === 0 ? (
          <p className="p-6 text-sm text-slate-500">Loading products…</p>
        ) : products.length === 0 ? (
          <div className="p-8 text-center">
            <p className="text-sm text-slate-500">No products match your filters.</p>
            {(search || category) && (
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setCategory("");
                }}
                className="btn-secondary mt-3"
              >
                Clear filters
              </button>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Image</th>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Price</th>
                  <th className="px-4 py-3">Stock</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {products.map((p) => (
                  <tr key={p.id} className={loading ? "opacity-60" : ""}>
                    <td className="px-4 py-3">
                      <div className="h-12 w-12 overflow-hidden rounded-md bg-slate-100 ring-1 ring-slate-200">
                        <ProductImage
                          src={p.image_url}
                          alt={p.name}
                          className="h-full w-full object-contain"
                          fallbackText=""
                        />
                      </div>
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-900">{p.name}</td>
                    <td className="px-4 py-3 text-slate-600">{p.category}</td>
                    <td className="px-4 py-3 text-slate-900">{formatPrice(p.price)}</td>
                    <td className={`px-4 py-3 font-semibold ${p.stock <= 5 ? "text-amber-600" : "text-slate-700"}`}>{p.stock}</td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-3">
                        <Link to={`/admin/products/edit/${p.id}`} className="font-semibold text-brand hover:underline">Edit</Link>
                        <button type="button" onClick={() => setPendingDelete(p)} className="font-semibold text-red-600 hover:underline">Delete</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={Boolean(pendingDelete)}
        title="Delete product?"
        message={pendingDelete ? `"${pendingDelete.name}" and its image will be permanently removed.` : ""}
        confirmLabel="Delete"
        busy={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  );
}
