import { useEffect, useState } from "react";
import Alert from "../../components/Alert";
import PlatformLogo from "../../components/PlatformLogo";
import { api, errorMessage } from "../../lib/api";

export default function PlatformsPage() {
  const [platforms, setPlatforms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busySlug, setBusySlug] = useState("");

  useEffect(() => {
    api
      .get("/admin/platforms")
      .then((res) => setPlatforms(res.data.platforms || []))
      .catch((err) => setError(errorMessage(err, "Unable to load platforms.")))
      .finally(() => setLoading(false));
  }, []);

  async function togglePlatform(p) {
    setBusySlug(p.slug);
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

  async function syncPlatform(p) {
    setBusySlug(p.slug);
    try {
      const { data } = await api.post(`/admin/platforms/${p.slug}/sync`);
      setPlatforms(data.platforms || []);
      setSuccess(data.message);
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
          Manage Amazon, Flipkart, Meesho, and Myntra official adapters and demo fallback behavior.
        </p>
      </div>

      <Alert type="error" message={error} onClose={() => setError("")} />
      <Alert type="success" message={success} onClose={() => setSuccess("")} />

      {loading ? (
        <div className="card p-8 text-sm text-slate-500">Loading platforms...</div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {platforms.map((p) => (
            <div key={p.slug} className="card space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <PlatformLogo slug={p.slug} name={p.name} size="md" nameClassName="text-lg font-bold" />
                  <p className="mt-2 text-xs text-slate-500">
                    Mode: <strong>{p.mode === "official_api" ? "Official Partner API" : "Demo Catalog Adapter"}</strong>
                    {" · "}Offers: {p.offer_count}
                  </p>
                </div>
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${p.is_enabled ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-500"}`}>
                  {p.is_enabled ? "Enabled" : "Disabled"}
                </span>
              </div>

              {p.missing_credentials?.length > 0 && (
                <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
                  Missing official API env vars: {p.missing_credentials.join(", ")}
                </p>
              )}

              <div className="flex gap-2 pt-1">
                <button
                  type="button"
                  disabled={busySlug === p.slug}
                  onClick={() => syncPlatform(p)}
                  className="btn-primary px-3 py-1.5 text-xs"
                >
                  Sync Offers
                </button>
                <button
                  type="button"
                  disabled={busySlug === p.slug}
                  onClick={() => togglePlatform(p)}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  {p.is_enabled ? "Disable" : "Enable"}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
