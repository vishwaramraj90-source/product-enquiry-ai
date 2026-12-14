import { useCallback, useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../lib/api";

export const CUSTOMER_TOKEN_KEY = "pea_customer_token";
export const CUSTOMER_TOKEN_EVENT = "pea:customer-token";

function formatDateTime(value) {
  if (!value) return "";
  return new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function storageGet(key) {
  try {
    return typeof localStorage?.getItem === "function" ? localStorage.getItem(key) || "" : "";
  } catch {
    return "";
  }
}

function storageSet(key, val) {
  try {
    if (typeof localStorage?.setItem === "function") localStorage.setItem(key, val);
  } catch {
    // Ignore storage errors.
  }
}

function storageRemove(key) {
  try {
    if (typeof localStorage?.removeItem === "function") localStorage.removeItem(key);
  } catch {
    // Ignore storage errors.
  }
}

function readCustomerToken() {
  const params = new URLSearchParams(window.location.search);
  const urlToken = params.get("notification_token");
  if (urlToken) {
    storageSet(CUSTOMER_TOKEN_KEY, urlToken);
    params.delete("notification_token");
    const nextSearch = params.toString();
    const nextUrl = `${window.location.pathname}${nextSearch ? `?${nextSearch}` : ""}${window.location.hash}`;
    window.history.replaceState({}, "", nextUrl);
    return urlToken;
  }
  return storageGet(CUSTOMER_TOKEN_KEY);
}

export default function CustomerNotificationBell() {
  const [token, setToken] = useState(readCustomerToken);
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState("notifications");
  const [notifications, setNotifications] = useState([]);
  const [enquiries, setEnquiries] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [followupMap, setFollowupMap] = useState({});
  const [sendingEnquiryId, setSendingEnquiryId] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const containerRef = useRef(null);

  const authHeaders = token ? { Authorization: `Bearer ${token}` } : {};

  const loadData = useCallback(
    async ({ silent = true } = {}) => {
      if (!token) return;
      if (!silent) setLoading(true);
      try {
        const [notifRes, enqRes] = await Promise.all([
          api.get("/customer/notifications", { headers: { Authorization: `Bearer ${token}` } }),
          api.get("/customer/enquiries", { headers: { Authorization: `Bearer ${token}` } }),
        ]);
        setNotifications(notifRes.data.notifications || []);
        setUnreadCount(notifRes.data.unread_count || 0);
        setEnquiries(enqRes.data.enquiries || []);
      } catch (err) {
        if (err.response?.status === 401) {
          storageRemove(CUSTOMER_TOKEN_KEY);
          setToken("");
          setNotifications([]);
          setEnquiries([]);
          setUnreadCount(0);
        }
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [token]
  );

  useEffect(() => {
    const syncToken = () => setToken(storageGet(CUSTOMER_TOKEN_KEY));
    window.addEventListener(CUSTOMER_TOKEN_EVENT, syncToken);
    return () => window.removeEventListener(CUSTOMER_TOKEN_EVENT, syncToken);
  }, []);

  useEffect(() => {
    if (!token) return;
    loadData({ silent: false });
    const interval = setInterval(() => loadData({ silent: true }), 15000);
    const onFocus = () => loadData({ silent: true });
    window.addEventListener("focus", onFocus);
    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", onFocus);
    };
  }, [token, loadData]);

  useEffect(() => {
    if (!open) return;
    function onOutside(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setOpen(false);
      }
    }
    function onEsc(event) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onOutside);
    window.addEventListener("keydown", onEsc);
    return () => {
      document.removeEventListener("mousedown", onOutside);
      window.removeEventListener("keydown", onEsc);
    };
  }, [open]);

  if (!token) return null;

  async function markRead(id) {
    try {
      const { data } = await api.patch(
        `/customer/notifications/${id}/read`,
        {},
        { headers: authHeaders }
      );
      setNotifications((prev) =>
        prev.map((n) => (n.notification_id === id ? { ...n, is_read: true } : n))
      );
      setUnreadCount(data.unread_count ?? 0);
    } catch {
      // Ignore transient failures.
    }
  }

  async function markAllRead() {
    try {
      await api.patch("/customer/notifications/read-all", {}, { headers: authHeaders });
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // Ignore transient failures.
    }
  }

  async function deleteNotification(id) {
    try {
      const { data } = await api.delete(`/customer/notifications/${id}`, {
        headers: authHeaders,
      });
      setNotifications((prev) => prev.filter((n) => n.notification_id !== id));
      setUnreadCount(data.unread_count ?? 0);
    } catch {
      // Ignore transient failures.
    }
  }

  async function sendFollowup(event, enquiryId) {
    event.preventDefault();
    const text = (followupMap[enquiryId] || "").trim();
    if (!text) return;
    setSendingEnquiryId(enquiryId);
    setStatusMessage("");
    try {
      const { data } = await api.post(
        `/customer/enquiries/${enquiryId}/messages`,
        { message: text },
        { headers: authHeaders }
      );
      setEnquiries((prev) =>
        prev.map((e) => (e.id === enquiryId ? data.enquiry : e))
      );
      setFollowupMap((prev) => ({ ...prev, [enquiryId]: "" }));
      setStatusMessage("Follow-up message sent to admin.");
    } catch (err) {
      setStatusMessage(errorMessage(err, "Could not send message."));
    } finally {
      setSendingEnquiryId("");
    }
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => {
          const next = !open;
          setOpen(next);
          if (next) loadData({ silent: false });
        }}
        aria-label="Customer notifications"
        aria-expanded={open}
        className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 transition hover:border-brand/40 hover:text-brand"
      >
        <svg
          className="h-4 w-4"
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
          <span className="absolute -right-1.5 -top-1.5 flex min-w-4 items-center justify-center rounded-full bg-red-600 px-1 py-0.5 text-[10px] font-bold leading-none text-white">
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="fixed left-4 right-4 top-16 z-50 overflow-hidden rounded-2xl border border-slate-200 bg-white text-slate-800 shadow-2xl sm:absolute sm:left-auto sm:right-0 sm:top-11 sm:w-96">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setTab("notifications")}
                className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
                  tab === "notifications"
                    ? "bg-brand text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                Updates ({unreadCount})
              </button>
              <button
                type="button"
                onClick={() => setTab("enquiries")}
                className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
                  tab === "enquiries"
                    ? "bg-brand text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                My Enquiries ({enquiries.length})
              </button>
            </div>

            {tab === "notifications" && unreadCount > 0 && (
              <button
                type="button"
                onClick={markAllRead}
                className="text-xs font-semibold text-brand hover:underline"
              >
                Mark all read
              </button>
            )}
          </div>

          {statusMessage && (
            <p className="border-b border-slate-100 bg-violet-50 px-4 py-2 text-xs text-brand">
              {statusMessage}
            </p>
          )}

          <div className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
            {loading && notifications.length === 0 && enquiries.length === 0 ? (
              <p className="p-6 text-center text-sm text-slate-500">
                Loading updates...
              </p>
            ) : tab === "notifications" ? (
              notifications.length === 0 ? (
                <p className="p-6 text-center text-sm text-slate-500">
                  No updates yet.
                </p>
              ) : (
                notifications.map((item) => (
                  <div
                    key={item.notification_id}
                    className={`p-3.5 text-left ${
                      item.is_read
                        ? "bg-white"
                        : "border-l-4 border-l-brand bg-violet-50/70"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-xs font-bold text-slate-900">
                        {item.title}
                      </p>
                      <span className="text-[10px] font-semibold text-slate-400">
                        {item.is_read ? "Read" : "New"}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-600">{item.message}</p>
                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
                      <span>{formatDateTime(item.created_at)}</span>
                      <div className="flex gap-2">
                        {!item.is_read && (
                          <button
                            type="button"
                            onClick={() => markRead(item.notification_id)}
                            className="font-semibold text-brand hover:underline"
                          >
                            Mark read
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => deleteNotification(item.notification_id)}
                          className="font-semibold text-red-600 hover:underline"
                        >
                          Delete
                        </button>
                      </div>
                    </div>
                  </div>
                ))
              )
            ) : enquiries.length === 0 ? (
              <p className="p-6 text-center text-sm text-slate-500">
                No enquiries found.
              </p>
            ) : (
              enquiries.map((enq) => (
                <div key={enq.id} className="space-y-2 p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-bold text-slate-900">
                      {enq.product_name}
                    </p>
                    <span className="rounded-full bg-violet-50 px-2 py-0.5 text-[10px] font-semibold text-brand">
                      {enq.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600">{enq.message}</p>

                  {enq.replies?.length > 0 && (
                    <div className="space-y-1.5 rounded-lg bg-slate-50 p-2">
                      {enq.replies.map((r) => (
                        <div key={r.id} className="text-[11px] text-slate-700">
                          <span className="font-semibold">
                            {r.sender === "admin" ? "Admin: " : "You: "}
                          </span>
                          <span>{r.message}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  <form
                    onSubmit={(e) => sendFollowup(e, enq.id)}
                    className="flex gap-1.5 pt-1"
                  >
                    <input
                      type="text"
                      value={followupMap[enq.id] || ""}
                      onChange={(e) =>
                        setFollowupMap((prev) => ({
                          ...prev,
                          [enq.id]: e.target.value,
                        }))
                      }
                      placeholder="Send follow-up message..."
                      maxLength={2000}
                      className="min-w-0 flex-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs outline-none focus:border-brand"
                    />
                    <button
                      type="submit"
                      disabled={
                        sendingEnquiryId === enq.id ||
                        !(followupMap[enq.id] || "").trim()
                      }
                      className="rounded-lg bg-brand px-2.5 py-1.5 text-xs font-semibold text-white disabled:opacity-50"
                    >
                      Send
                    </button>
                  </form>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
