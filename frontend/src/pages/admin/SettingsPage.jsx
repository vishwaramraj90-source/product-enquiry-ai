import { useEffect, useState } from "react";
import Alert from "../../components/Alert";
import { api, errorMessage } from "../../lib/api";

export default function SettingsPage() {
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    api
      .get("/admin/settings")
      .then((res) => setSettings(res.data.settings))
      .catch((err) => setError(errorMessage(err, "Unable to load settings.")))
      .finally(() => setLoading(false));
  }, []);

  async function save(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const { data } = await api.put("/admin/settings", settings);
      setSettings(data.settings);
      setSuccess("System settings saved.");
    } catch (err) {
      setError(errorMessage(err, "Unable to save settings."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">System Settings</h1>
        <p className="text-sm text-slate-500">Configure PricePilot AI platform thresholds and display preferences.</p>
      </div>

      <Alert type="error" message={error} onClose={() => setError("")} />
      <Alert type="success" message={success} onClose={() => setSuccess("")} />

      {loading ? (
        <div className="card p-8 text-sm text-slate-500">Loading settings...</div>
      ) : settings ? (
        <form onSubmit={save} className="card space-y-4">
          <div>
            <label className="label">Platform Name</label>
            <input
              className="input"
              value={settings.site_name}
              onChange={(e) => setSettings({ ...settings, site_name: e.target.value })}
            />
          </div>
          <div>
            <label className="label">Tagline</label>
            <input
              className="input"
              value={settings.tagline}
              onChange={(e) => setSettings({ ...settings, tagline: e.target.value })}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label">Low-Stock Threshold</label>
              <input
                type="number"
                min="1"
                className="input"
                value={settings.low_stock_threshold}
                onChange={(e) => setSettings({ ...settings, low_stock_threshold: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="label">Price Alert Interval (seconds)</label>
              <input
                type="number"
                min="30"
                className="input"
                value={settings.price_alert_interval_seconds}
                onChange={(e) => setSettings({ ...settings, price_alert_interval_seconds: Number(e.target.value) })}
              />
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={Boolean(settings.show_demo_badge)}
              onChange={(e) => setSettings({ ...settings, show_demo_badge: e.target.checked })}
            />
            Show Demo Estimate label on unconfigured merchant adapters
          </label>
          <button type="submit" disabled={saving} className="btn-primary">
            {saving ? "Saving..." : "Save System Settings"}
          </button>
        </form>
      ) : null}
    </section>
  );
}
