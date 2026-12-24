import { useEffect, useState } from "react";
import Alert from "../../components/Alert";
import { api, errorMessage } from "../../lib/api";

export default function IntegrationsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/admin/integrations")
      .then((res) => setData(res.data))
      .catch((err) => setError(errorMessage(err, "Unable to load integration status.")))
      .finally(() => setLoading(false));
  }, []);

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">API Integration Status</h1>
        <p className="text-sm text-slate-500">Health of database, cloud media, AI, email, and shopping platform adapters.</p>
      </div>

      <Alert type="error" message={error} onClose={() => setError("")} />

      {loading ? (
        <div className="card p-8 text-sm text-slate-500">Checking integrations...</div>
      ) : data ? (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            {data.services.map((svc) => (
              <div key={svc.name} className="card space-y-2">
                <div className="flex items-center justify-between">
                  <h2 className="font-bold text-slate-900">{svc.name}</h2>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                      svc.status === "connected"
                        ? "bg-emerald-50 text-emerald-700"
                        : svc.status === "fallback" || svc.status === "warning"
                        ? "bg-amber-50 text-amber-800"
                        : "bg-red-50 text-red-700"
                    }`}
                  >
                    {svc.status}
                  </span>
                </div>
                <p className="text-xs text-slate-600">{svc.details}</p>
              </div>
            ))}
          </div>

          <div className="card space-y-3">
            <h2 className="text-lg font-bold text-slate-900">Shopping Platform Adapters</h2>
            <div className="divide-y divide-slate-100 text-sm">
              {data.platforms.map((p) => (
                <div key={p.slug} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                  <div>
                    <p className="font-bold text-slate-900">{p.name}</p>
                    <p className="text-xs text-slate-500">
                      {p.credentials_configured
                        ? "Official API credentials active"
                        : `Demo mode (missing: ${p.missing_credentials.join(", ")})`}
                    </p>
                  </div>
                  <span className="rounded-full bg-violet-50 px-2.5 py-0.5 text-xs font-semibold text-brand">
                    {p.mode}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
