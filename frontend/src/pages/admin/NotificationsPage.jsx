import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, errorMessage } from "../../lib/api";
import Alert from "../../components/Alert";
import { broadcastNotificationSync, NOTIFICATIONS_EVENT } from "../../components/AdminNotificationBell";

function formatDateTime(value) {
  if (!value) return "-";
  return new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export default function NotificationsPage() {
  const navigate = useNavigate();
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get("/admin/notifications", {
        params: { limit: 100 },
      });
      setNotifications(data.notifications || []);
      setUnreadCount(data.unread_count || 0);
    } catch (err) {
      setError(errorMessage(err, "Unable to load notifications."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    window.addEventListener(NOTIFICATIONS_EVENT, load);
    return () => window.removeEventListener(NOTIFICATIONS_EVENT, load);
  }, [load]);

  async function markRead(notificationId) {
    setBusyId(notificationId);
    try {
      const { data } = await api.patch(`/admin/notifications/${notificationId}/read`);
      setNotifications((prev) =>
        prev.map((n) => (n.notification_id === notificationId ? { ...n, is_read: true } : n))
      );
      setUnreadCount(data.unread_count ?? 0);
      broadcastNotificationSync();
    } catch (err) {
      setError(errorMessage(err, "Could not mark notification as read."));
    } finally {
      setBusyId("");
    }
  }

  async function markAllRead() {
    setBusyId("all");
    try {
      await api.patch("/admin/notifications/read-all");
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
      broadcastNotificationSync();
    } catch (err) {
      setError(errorMessage(err, "Could not mark all notifications as read."));
    } finally {
      setBusyId("");
    }
  }

  async function deleteNotification(notificationId) {
    setBusyId(notificationId);
    try {
      const { data } = await api.delete(`/admin/notifications/${notificationId}`);
      setNotifications((prev) =>
        prev.filter((n) => n.notification_id !== notificationId)
      );
      setUnreadCount(data.unread_count ?? 0);
      broadcastNotificationSync();
    } catch (err) {
      setError(errorMessage(err, "Could not delete notification."));
    } finally {
      setBusyId("");
    }
  }

  async function openEnquiry(item) {
    if (!item.is_read) {
      await markRead(item.notification_id);
    }
    if (item.related_enquiry_id) {
      navigate(`/admin/enquiries?enquiryId=${encodeURIComponent(item.related_enquiry_id)}`);
    } else {
      navigate("/admin/enquiries");
    }
  }

  const visible = useMemo(() => {
    if (filter === "unread") return notifications.filter((n) => !n.is_read);
    return notifications;
  }, [notifications, filter]);

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Notifications</h1>
          <p className="mt-1 text-sm text-slate-500">
            Stay updated on new customer enquiries and follow-up messages.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {unreadCount > 0 && (
            <button
              type="button"
              onClick={markAllRead}
              disabled={busyId === "all"}
              className="btn-primary"
            >
              Mark all as read
            </button>
          )}
          <button
            type="button"
            onClick={load}
            disabled={loading}
            className="btn-secondary"
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        </div>
      </div>

      <Alert type="error" message={error} onClose={() => setError("")} />

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setFilter("all")}
          className={`rounded-full px-4 py-1.5 text-sm font-semibold transition ${
            filter === "all"
              ? "bg-brand text-white"
              : "border border-slate-200 bg-white text-slate-600 hover:border-brand"
          }`}
        >
          All ({notifications.length})
        </button>
        <button
          type="button"
          onClick={() => setFilter("unread")}
          className={`rounded-full px-4 py-1.5 text-sm font-semibold transition ${
            filter === "unread"
              ? "bg-brand text-white"
              : "border border-slate-200 bg-white text-slate-600 hover:border-brand"
          }`}
        >
          Unread ({unreadCount})
        </button>
      </div>

      {loading && notifications.length === 0 ? (
        <div className="card p-8 text-center text-sm text-slate-500">
          Loading notifications...
        </div>
      ) : visible.length === 0 ? (
        <div className="card py-12 text-center">
          <h2 className="text-lg font-semibold text-slate-800">
            {filter === "unread" ? "No unread notifications" : "No notifications yet"}
          </h2>
          <p className="mt-2 text-sm text-slate-500">
            Customer enquiries and replies will appear here automatically.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {visible.map((item) => (
            <article
              key={item.notification_id}
              className={`card space-y-3 transition ${
                item.is_read
                  ? "bg-white"
                  : "border-l-4 border-l-brand bg-violet-50/50"
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold text-slate-900">{item.title}</h2>
                  {(item.customer_name || item.customer_email) && (
                    <p className="mt-0.5 text-sm text-slate-700">
                      {item.customer_name}
                      {item.customer_email ? ` · ${item.customer_email}` : ""}
                    </p>
                  )}
                  {item.product_name && (
                    <p className="mt-0.5 text-xs font-semibold uppercase tracking-wide text-brand">
                      {item.product_name}
                    </p>
                  )}
                </div>

                <span
                  className={`rounded-full px-3 py-1 text-xs font-semibold ${
                    item.is_read
                      ? "bg-slate-100 text-slate-600"
                      : "bg-brand text-white"
                  }`}
                >
                  {item.is_read ? "Read" : "Unread"}
                </span>
              </div>

              <p className="whitespace-pre-wrap text-sm text-slate-700">
                {item.enquiry_message || item.message}
              </p>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
                <p className="text-xs text-slate-400">
                  {formatDateTime(item.created_at)}
                </p>

                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => openEnquiry(item)}
                    className="btn-primary px-3 py-1.5 text-xs"
                  >
                    Open enquiry
                  </button>
                  {!item.is_read && (
                    <button
                      type="button"
                      onClick={() => markRead(item.notification_id)}
                      disabled={busyId === item.notification_id}
                      className="btn-secondary px-3 py-1.5 text-xs"
                    >
                      Mark as read
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => deleteNotification(item.notification_id)}
                    disabled={busyId === item.notification_id}
                    className="rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-600 hover:bg-red-50"
                  >
                    Delete
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
