import { useCallback, useEffect, useState } from "react";
import Alert from "../../components/Alert";
import Footer from "../../components/Footer";
import Navbar from "../../components/Navbar";
import { api, errorMessage } from "../../lib/api";

export default function NotificationCentrePage() {
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    setLoading(true);
    api
      .get("/customer/notifications", { params: { limit: 100 } })
      .then((res) => {
        setNotifications(res.data.notifications || []);
        setUnreadCount(res.data.unread_count || 0);
      })
      .catch((err) => setError(errorMessage(err, "Unable to load notifications.")))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function markRead(id) {
    try {
      const { data } = await api.patch(`/customer/notifications/${id}/read`);
      setNotifications((prev) =>
        prev.map((n) => (n.notification_id === id ? { ...n, is_read: true } : n))
      );
      setUnreadCount(data.unread_count ?? 0);
    } catch (err) {
      setError(errorMessage(err, "Could not update notification."));
    }
  }

  async function markAll() {
    try {
      await api.patch("/customer/notifications/read-all");
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch (err) {
      setError(errorMessage(err, "Could not mark all read."));
    }
  }

  async function remove(id) {
    try {
      const { data } = await api.delete(`/customer/notifications/${id}`);
      setNotifications((prev) => prev.filter((n) => n.notification_id !== id));
      setUnreadCount(data.unread_count ?? 0);
    } catch (err) {
      setError(errorMessage(err, "Could not delete notification."));
    }
  }

  const visible =
    filter === "unread" ? notifications.filter((n) => !n.is_read) : notifications;

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-4xl px-5 py-10 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="section-eyebrow">Inbox</p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">Notification Centre</h1>
            <p className="mt-1 text-sm text-slate-500">
              {unreadCount} unread notification{unreadCount === 1 ? "" : "s"}
            </p>
          </div>
          {unreadCount > 0 && (
            <button type="button" onClick={markAll} className="btn-primary">
              Mark all as read
            </button>
          )}
        </div>

        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setFilter("all")}
            className={`rounded-full px-4 py-1.5 text-xs font-bold transition ${
              filter === "all"
                ? "bg-brand text-white shadow-sm"
                : "border border-slate-200 bg-white text-slate-600 hover:border-brand"
            }`}
          >
            All ({notifications.length})
          </button>
          <button
            type="button"
            onClick={() => setFilter("unread")}
            className={`rounded-full px-4 py-1.5 text-xs font-bold transition ${
              filter === "unread"
                ? "bg-brand text-white shadow-sm"
                : "border border-slate-200 bg-white text-slate-600 hover:border-brand"
            }`}
          >
            Unread ({unreadCount})
          </button>
        </div>

        <Alert type="error" message={error} onClose={() => setError("")} />

        {loading ? (
          <div className="card p-10 text-center text-sm text-slate-500">Loading notifications...</div>
        ) : visible.length === 0 ? (
          <div className="card py-14 text-center text-sm text-slate-500">
            {filter === "unread"
              ? "All caught up! No unread notifications."
              : "No notifications yet. Price alerts, enquiry updates, and account notices will appear here."}
          </div>
        ) : (
          <div className="space-y-3">
            {visible.map((n) => (
              <article
                key={n.notification_id}
                className={`card space-y-2 ${n.is_read ? "bg-white" : "border-l-4 border-l-brand bg-violet-50/50"}`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="space-y-1">
                    <h2 className="font-bold text-slate-900">{n.title}</h2>
                    {n.notification_type && (
                      <span className="inline-block rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-500 ring-1 ring-slate-200">
                        {n.notification_type.replace(/_/g, " ")}
                      </span>
                    )}
                  </div>
                  <span
                    className={`shrink-0 rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                      n.is_read ? "bg-slate-100 text-slate-500" : "bg-brand text-white"
                    }`}
                  >
                    {n.is_read ? "Read" : "Unread"}
                  </span>
                </div>
                <p className="text-sm text-slate-600">{n.message}</p>
                <div className="flex items-center justify-between pt-2 text-xs text-slate-400">
                  <span>{n.created_at ? new Date(n.created_at).toLocaleString("en-IN") : ""}</span>
                  <div className="flex gap-3">
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => markRead(n.notification_id)}
                        className="font-semibold text-brand hover:underline"
                      >
                        Mark as read
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => remove(n.notification_id)}
                      className="font-semibold text-red-600 hover:underline"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
