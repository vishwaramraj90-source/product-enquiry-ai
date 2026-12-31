import { useEffect, useState } from "react";
import Alert from "../../components/Alert";
import PlatformLogo from "../../components/PlatformLogo";
import { api, errorMessage } from "../../lib/api";

export default function PlatformsPage() {
  const [platforms, setPlatforms] = useState([]);
  const [allCategories, setAllCategories] = useState([]);
  const [editingSlug, setEditingSlug] = useState(null);
  const [draftCategories, setDraftCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busySlug, setBusySlug] = useState("");

  useEffect(() => {
    Promise.all([
      api.get("/admin/platforms"),
      api.get("/admin/categories").catch(() => ({ data: { categories: [] } })),
    ])
      .then(([pRes, cRes]) => {
        setPlatforms(pRes.data.platforms || []);
        setAllCategories((cRes.data.categories || []).map((c) => c.name));
      })
      .catch((err) => setError(errorMessage(err, "Unable to load platforms.")))
      .finally(() => setLoading(false));
  }, []);

  async function togglePlatform(p) {
    setBusySlug(p.slug);
    setError("");
    setSuccess("");
    try {
      const { data } = await api.patch(`/admin/platforms/${p.slug}`, {
        is_enabled: !p.is_enabled,
      });
      setPlatforms(data.platforms || []);
      setSuccess(data.message);
    } catch (err) {
      setError(errorMessage(err, "Could not update platform."));
    } finally {
      setBusySlug("");
    }
  }

  function startEditCategories(p) {
    setEditingSlug(p.slug);
    setDraftCategories(Array.isArray(p.categories) ? [...p.categories] : []);
  }

  function toggleDraftCategory(cat) {
    setDraftCategories((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]
    );
  }

  async function saveCategories(p) {
    setBusySlug(p.slug);
    setError("");
    setSuccess("");
    try {
      const { data } = await api.patch(`/admin/platforms/${p.slug}`, {
        categories: draftCategories,
      });
      setPlatforms(data.platforms || []);
      setEditingSlug(null);
      setSuccess(`Updated categories for ${p.name}.`);
    } catch (err) {
      setError(errorMessage(err, "Could not update platform categories."));
    } finally {
      setBusySlug("");
    }
  }

  async function syncPlatform(p) {
    setBusySlug(p.slug);
    setError("");
    setSuccess("");
    try {
      const { data } = await api.post(`/admin/platforms/${p.slug}/sync`);
      setPlatforms(data.platforms || []);
      const extra =
        data.synced_count != null
          ? ` (${data.synced_count} synced: ${data.live_count || 0} live/verified, ${data.demo_count || 0} Demo Estimate)`
          : "";
      setSuccess(`${data.message}${extra}`);
    } catch (err) {
      setError(errorMessage(err, "Sync failed."));
    } finally {
      setBusySlug("");
    }
  }

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Platform Management</h1>
        <p className="text-sm text-slate-500">
          Manage Amazon, Flipkart, Meesho, and Myntra official partner adapters, category scopes, and Demo Estimate fallbacks.
        </p>
      </div>

      <Alert type="error" message={error} onClose={() => setError("")} />
      <Alert type="success" message={success} onClose={() => setSuccess("")} />

      {loading ? (
        <div className="card p-8 text-sm text-slate-500">Loading platforms...</div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {platforms.map((p) => {
            const isEditing = editingSlug === p.slug;
            return (
              <div key={p.slug} className="card space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <PlatformLogo slug={p.slug} name={p.name} size="md" nameClassName="text-lg font-bold" />
                    <p className="mt-2 text-xs text-slate-500">
                      Source:{" "}
                      <span className={p.mode === "official_api" ? "badge-live" : "badge-demo"}>
                        {p.source_label || (p.mode === "official_api" ? "Official API" : "Demo Estimate")}
                      </span>
                      {" · "}Offers: <strong>{p.offer_count}</strong>
                      {p.cache_ttl_seconds ? ` · Cache: ${p.cache_ttl_seconds}s` : ""}
                    </p>
                    {p.last_synced_at && (
                      <p className="mt-1 text-[11px] text-slate-400">
                        Last synced: {new Date(p.last_synced_at).toLocaleString("en-IN")}
                      </p>
                    )}
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      p.is_enabled ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-500"
                    }`}
                  >
                    {p.is_enabled ? "Enabled" : "Disabled"}
                  </span>
                </div>

                {p.api_status === "partner_endpoint_required" && (
                  <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
                    API key present, waiting for partner endpoint URL before enabling live requests.
                  </p>
                )}

                {p.missing_credentials?.length > 0 && (
                  <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
                    Missing official API env vars: {p.missing_credentials.join(", ")}
                  </p>
                )}

                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <p className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
                      Active Categories {p.categories_customized ? "(Custom)" : "(Default)"}
                    </p>
                    {allCategories.length > 0 && (
                      <button
                        type="button"
                        onClick={() => (isEditing ? setEditingSlug(null) : startEditCategories(p))}
                        className="text-xs font-semibold text-brand hover:underline"
                      >
                        {isEditing ? "Cancel" : "Edit Categories"}
                      </button>
                    )}
                  </div>

                  {!isEditing ? (
                    <div className="flex flex-wrap gap-1.5">
                      {(p.categories || []).length > 0 ? (
                        p.categories.map((cat) => (
                          <span key={cat} className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
                            {cat}
                          </span>
                        ))
                      ) : (
                        <span className="text-xs text-slate-400">No categories assigned.</span>
                      )}
                    </div>
                  ) : (
                    <div className="space-y-3 rounded-xl border border-violet-200 bg-violet-50/60 p-3">
                      <div className="flex flex-wrap gap-1.5">
                        {allCategories.map((cat) => {
                          const active = draftCategories.includes(cat);
                          return (
                            <button
                              key={cat}
                              type="button"
                              onClick={() => toggleDraftCategory(cat)}
                              className={`rounded-full px-2.5 py-1 text-[11px] font-semibold transition ${
                                active
                                  ? "bg-brand text-white"
                                  : "border border-slate-200 bg-white text-slate-600 hover:border-brand"
                              }`}
                            >
                              {active ? "✓ " : "+ "}
                              {cat}
                            </button>
                          );
                        })}
                      </div>
                      <button
                        type="button"
                        disabled={busySlug === p.slug}
                        onClick={() => saveCategories(p)}
                        className="btn-primary px-3 py-1.5 text-xs"
                      >
                        Save Categories
                      </button>
                    </div>
                  )}
                </div>

                <div className="flex gap-2 border-t border-slate-100 pt-3">
                  <button
                    type="button"
                    disabled={busySlug === p.slug}
                    onClick={() => syncPlatform(p)}
                    className="btn-primary px-3.5 py-1.5 text-xs"
                  >
                    {busySlug === p.slug ? "Working..." : "Sync Offers"}
                  </button>
                  <button
                    type="button"
                    disabled={busySlug === p.slug}
                    onClick={() => togglePlatform(p)}
                    className="btn-secondary px-3.5 py-1.5 text-xs"
                  >
                    {p.is_enabled ? "Disable" : "Enable"}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
