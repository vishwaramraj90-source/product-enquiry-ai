import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../lib/api";

export const NOTIFICATIONS_EVENT = "pea:notifications-sync";

function formatDateTime(value) {
  if (!value) return "";
  return new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function broadcastNotificationSync() {
  window.dispatchEvent(new Event(NOTIFICATIONS_EVENT));
  if (typeof BroadcastChannel !== "undefined") {
    try {
      const ch = new BroadcastChannel("pea-notifications");
      ch.postMessage("sync");
      ch.close();
    } catch {
      // Ignore if BroadcastChannel is unavailable.
    }
  }
}

export default function AdminNotificationBell({ darkTrigger = false }) {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState("");
  const containerRef = useRef(null);

  const loadNotifications = useCallback(async ({ silent = true } = {}) => {
    if (!silent) setLoading(true);
    try {
      const { data } = await api.get("/admin/notifications", {
        params: { limit: 20 },
      });
      setNotifications(data.notifications || []);
      setUnreadCount(data.unread_count || 0);
    } catch {
      // Keep previous notifications on transient polling errors.
    } finally {
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadNotifications({ silent: false });
    const interval = setInterval(() => loadNotifications({ silent: true }), 10000);

    const onFocusOrSync = () => loadNotifications({ silent: true });
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        loadNotifications({ silent: true });
      }
    };

    window.addEventListener("focus", onFocusOrSync);
    window.addEventListener(NOTIFICATIONS_EVENT, onFocusOrSync);
    document.addEventListener("visibilitychange", onVisibility);

    let channel = null;
    if (typeof BroadcastChannel !== "undefined") {
      try {
        channel = new BroadcastChannel("pea-notifications");
        channel.onmessage = onFocusOrSync;
      } catch {
        channel = null;
      }
    }

    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", onFocusOrSync);
      window.removeEventListener(NOTIFICATIONS_EVENT, onFocusOrSync);
      document.removeEventListener("visibilitychange", onVisibility);
      if (channel) channel.close();
    };
  }, [loadNotifications]);

  useEffect(() => {
    if (!open) return;
    function handleOutsideClick(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setOpen(false);
      }
    }
    function handleEscape(event) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", handleOutsideClick);
    window.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      window.removeEventListener("keydown", handleEscape);
    };
  }, [open]);

  async function markAsRead(notificationId) {
    setBusyId(notificationId);
    try {
      const { data } = await api.patch(`/admin/notifications/${notificationId}/read`);
      setNotifications((prev) =>
        prev.map((n) => (n.notification_id === notificationId ? { ...n, is_read: true } : n))
      );
      setUnreadCount(data.unread_count ?? 0);
      broadcastNotificationSync();
    } finally {
      setBusyId("");
    }
  }

  async function markAllAsRead() {
    setBusyId("all");
    try {
      await api.patch("/admin/notifications/read-all");
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
      broadcastNotificationSync();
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
    } finally {
      setBusyId("");
    }
  }

  async function handleNotificationClick(item) {
    if (!item.is_read) {
      await markAsRead(item.notification_id);
    }
    setOpen(false);
    if (item.related_enquiry_id) {
      navigate(`/admin/enquiries?enquiryId=${encodeURIComponent(item.related_enquiry_id)}`);
    } else {
      navigate("/admin/enquiries");
    }
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => {
          const next = !open;
          setOpen(next);
          if (next) loadNotifications({ silent: false });
        }}
        aria-label="Notifications"
        aria-expanded={open}
        className={`relative flex h-10 w-10 items-center justify-center rounded-lg border transition ${
          darkTrigger
            ? "border-white/15 bg-white/10 text-white hover:bg-white/20"
            : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 hover:text-brand"
        }`}
      >
        <svg
          className="h-5 w-5"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <path d="M15 17h5l-1.4-1.4A2 2 0 0 1 18 14.2V11a6 6 0 1 0-12 0v3.2a2 2 0 0 1-.6 1.4L4 17h5" />
          <path d="M9 17v1a3 3 0 0 0 6 0v-1" />
        </svg>

        {unreadCount > 0 && (
          <span
            data-testid="notification-unread-badge"
            className="absolute -right-1.5 -top-1.5 flex min-w-5 items-center justify-center rounded-full bg-red-600 px-1.5 py-0.5 text-[10px] font-bold leading-none text-white shadow"
          >
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="fixed left-4 right-4 top-16 z-50 overflow-hidden rounded-2xl border border-slate-200 bg-white text-slate-800 shadow-2xl sm:absolute sm:left-auto sm:right-0 sm:top-12 sm:w-96">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-bold text-slate-900">Notifications</h2>
              {unreadCount > 0 && (
                <span className="rounded-full bg-red-50 px-2 py-0.5 text-xs font-semibold text-red-600">
                  {unreadCount} unread
                </span>
              )}
            </div>

            {unreadCount > 0 && (
              <button
                type="button"
                onClick={markAllAsRead}
                disabled={busyId === "all"}
                className="text-xs font-semibold text-brand hover:underline disabled:opacity-50"
              >
                Mark all as read
              </button>
            )}
          </div>

          <div className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
            {loading && notifications.length === 0 ? (
              <p className="p-6 text-center text-sm text-slate-500">
                Loading notifications...
              </p>
            ) : notifications.length === 0 ? (
              <div className="p-8 text-center">
                <p className="text-sm font-medium text-slate-700">
                  No notifications yet
                </p>
                <p className="mt-1 text-xs text-slate-400">
                  New customer enquiries and messages will appear here.
                </p>
              </div>
            ) : (
              notifications.map((item) => (
                <div
                  key={item.notification_id}
                  className={`p-4 transition ${
                    item.is_read
                      ? "bg-white hover:bg-slate-50"
                      : "border-l-4 border-l-brand bg-violet-50/70 hover:bg-violet-50"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => handleNotificationClick(item)}
                    className="block w-full text-left"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-semibold text-slate-900">
                        {item.title}
                      </p>
                      <span
                        className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                          item.is_read
                            ? "bg-slate-100 text-slate-500"
                            : "bg-brand text-white"
                        }`}
                      >
                        {item.is_read ? "Read" : "Unread"}
                      </span>
                    </div>

                    {(item.customer_name || item.customer_email) && (
                      <p className="mt-1 text-xs font-medium text-slate-700">
                        {item.customer_name}
                        {item.customer_email ? ` (${item.customer_email})` : ""}
                      </p>
                    )}

                    {item.product_name && (
                      <p className="mt-0.5 text-xs font-medium text-brand">
                        Product: {item.product_name}
                      </p>
                    )}

                    <p className="mt-1 line-clamp-2 text-xs text-slate-600">
                      {item.enquiry_message || item.message}
                    </p>

                    <p className="mt-1.5 text-[11px] text-slate-400">
                      {formatDateTime(item.created_at)}
                    </p>
                  </button>

                  <div className="mt-2 flex items-center justify-end gap-3">
                    {!item.is_read && (
                      <button
                        type="button"
                        onClick={() => markAsRead(item.notification_id)}
                        disabled={busyId === item.notification_id}
                        className="text-xs font-semibold text-brand hover:underline"
                      >
                        Mark as read
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => deleteNotification(item.notification_id)}
                      disabled={busyId === item.notification_id}
                      className="text-xs font-semibold text-red-600 hover:underline"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="border-t border-slate-100 bg-slate-50 px-4 py-2.5 text-center">
            <Link
              to="/admin/notifications"
              onClick={() => setOpen(false)}
              className="text-xs font-semibold text-brand hover:underline"
            >
              View all notifications
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
