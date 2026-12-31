import { useEffect, useState } from "react";
import Alert from "../../components/Alert";
import PlatformLogo from "../../components/PlatformLogo";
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
        <p className="text-sm text-slate-500">
          Health of database, cloud media, AI, email, and shopping platform adapters. Secrets are never exposed.
        </p>
      </div>

      <Alert type="error" message={error} onClose={() => setError("")} />

      {loading ? (
        <div className="card p-8 text-sm text-slate-500">Checking integrations...</div>
      ) : data ? (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            {data.services.map((svc) => (
              <div key={svc.name} className="card-interactive space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="font-bold text-slate-900">{svc.name}</h2>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                      svc.status === "connected"
                        ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
                        : svc.status === "fallback" || svc.status === "warning"
                        ? "bg-amber-50 text-amber-800 ring-1 ring-amber-200"
                        : "bg-red-50 text-red-700 ring-1 ring-red-200"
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
                <div key={p.slug} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div className="space-y-1">
                    <PlatformLogo slug={p.slug} name={p.name} size="sm" />
                    <p className="text-xs text-slate-500">
                      {p.mode === "official_api"
                        ? `${p.api_name || "Official API"} active`
                        : p.api_status === "partner_endpoint_required"
                        ? "Key configured; partner endpoint URL required for live calls"
                        : `Demo Estimate fallback (missing: ${(p.missing_credentials || []).join(", ")})`}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {p.cache_ttl_seconds && (
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
                        Cache {p.cache_ttl_seconds}s
                      </span>
                    )}
                    <span className={p.mode === "official_api" ? "badge-live" : "badge-demo"}>
                      {p.source_label || p.mode}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
