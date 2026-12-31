import { useCallback, useEffect, useState } from "react";
import Alert from "../../components/Alert";
import { api, errorMessage } from "../../lib/api";

const PLATFORM_OPTIONS = [
  { slug: "amazon", name: "Amazon" },
  { slug: "flipkart", name: "Flipkart" },
  { slug: "meesho", name: "Meesho" },
  { slug: "myntra", name: "Myntra" },
];

export default function CategoriesManagementPage() {
  const [categories, setCategories] = useState([]);
  const [name, setName] = useState("");
  const [selectedPlatforms, setSelectedPlatforms] = useState(["amazon", "flipkart"]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/admin/categories");
      setCategories(data.categories || []);
    } catch (err) {
      setError(errorMessage(err, "Unable to load categories."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  function togglePlatform(slug) {
    setSelectedPlatforms((prev) =>
      prev.includes(slug) ? prev.filter((s) => s !== slug) : [...prev, slug]
    );
  }

  async function handleAdd(event) {
    event.preventDefault();
    setError("");
    setSuccess("");
    const trimmed = name.trim();
    if (trimmed.length < 2 || trimmed.length > 40) {
      setError("Category name must be 2–40 characters.");
      return;
    }

    setSubmitting(true);
    try {
      const { data } = await api.post("/admin/categories", {
        name: trimmed,
        platforms: selectedPlatforms,
      });
      setSuccess(`Category "${data.category?.name || trimmed}" added.`);
      setName("");
      await load();
    } catch (err) {
      setError(errorMessage(err, "Could not add category."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Category Management</h1>
        <p className="text-sm text-slate-500">
          View default categories, create custom categories, and attach them to marketplace adapters.
        </p>
      </div>

      <Alert type="error" message={error} onClose={() => setError("")} />
      <Alert type="success" message={success} onClose={() => setSuccess("")} />

      <form onSubmit={handleAdd} className="card space-y-4">
        <div className="grid gap-4 sm:grid-cols-[1fr_auto] sm:items-end">
          <div>
            <label htmlFor="new-category-name" className="label">New Custom Category</label>
            <input
              id="new-category-name"
              type="text"
              placeholder="e.g. Smart Home, Gaming Gear"
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              disabled={submitting}
            />
          </div>
          <button type="submit" disabled={submitting} className="btn-primary">
            {submitting ? "Adding..." : "+ Add Category"}
          </button>
        </div>

        <div className="space-y-2">
          <p className="text-xs font-semibold text-slate-600">
            Attach to marketplaces (optional):
          </p>
          <div className="flex flex-wrap gap-2">
            {PLATFORM_OPTIONS.map((p) => {
              const active = selectedPlatforms.includes(p.slug);
              return (
                <button
                  key={p.slug}
                  type="button"
                  onClick={() => togglePlatform(p.slug)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                    active
                      ? "bg-brand text-white shadow-sm"
                      : "border border-slate-200 bg-white text-slate-600 hover:border-brand"
                  }`}
                >
                  {active ? "✓ " : "+ "}
                  {p.name}
                </button>
              );
            })}
          </div>
        </div>
      </form>

      <div className="card overflow-x-auto p-0">
        {loading ? (
          <p className="p-6 text-sm text-slate-500">Loading categories...</p>
        ) : (
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Slug</th>
                <th className="px-4 py-3">Products</th>
                <th className="px-4 py-3">Type</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {categories.map((c) => (
                <tr key={c.slug}>
                  <td className="px-4 py-3 font-bold text-slate-900">{c.name}</td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-500">{c.slug}</td>
                  <td className="px-4 py-3 font-semibold text-brand">{c.product_count}</td>
                  <td className="px-4 py-3">
                    <span className={c.is_default ? "badge-brand" : "badge-live"}>
                      {c.is_default ? "Default" : "Custom"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
