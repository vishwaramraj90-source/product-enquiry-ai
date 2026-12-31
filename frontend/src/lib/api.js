import axios from "axios";

export const TOKEN_KEY = "pea_admin_token";
export const USER_TOKEN_KEY = "pp_user_token";
export const SESSION_EXPIRED_EVENT = "pea:session-expired";
export const USER_SESSION_EXPIRED_EVENT = "pp:user-session-expired";

export function resolveApiBaseUrl(rawUrl = import.meta.env.VITE_API_BASE_URL) {
  const trimmed = String(rawUrl || "").trim().replace(/\/+$/, "");
  if (!trimmed) return "/api";
  if (/^https?:\/\//i.test(trimmed)) {
    try {
      const parsed = new URL(trimmed);
      if (parsed.pathname === "/" || parsed.pathname === "") {
        return `${parsed.origin}/api`;
      }
      return trimmed;
    } catch {
      return trimmed;
    }
  }
  return trimmed;
}

export const api = axios.create({
  baseURL: resolveApiBaseUrl(),
  timeout: 60000,
});

export function getImageUrl(url) {
  const value = String(url || "").trim();
  if (!value) return "";
  if (!value.startsWith("/")) return value;

  const backendUrl = resolveApiBaseUrl();
  if (!/^https?:\/\//i.test(backendUrl)) return value;
  try {
    return `${new URL(backendUrl).origin}${value}`;
  } catch {
    return value;
  }
}

function isUserScopedUrl(url = "") {
  return (
    url.startsWith("/auth") ||
    url.startsWith("/user") ||
    url.startsWith("/wishlist") ||
    url.startsWith("/alerts")
  );
}

api.interceptors.request.use((config) => {
  if (!config.headers.Authorization) {
    const url = config.url || "";
    const adminToken = localStorage.getItem(TOKEN_KEY);
    const userToken = localStorage.getItem(USER_TOKEN_KEY);

    if (url.startsWith("/admin")) {
      if (adminToken) config.headers.Authorization = `Bearer ${adminToken}`;
    } else if (isUserScopedUrl(url)) {
      if (userToken) config.headers.Authorization = `Bearer ${userToken}`;
      else if (adminToken) config.headers.Authorization = `Bearer ${adminToken}`;
    } else if (url.startsWith("/customer")) {
      // CustomerNotificationBell passes explicit Authorization if scoped token exists;
      // fall back to logged-in user token when present.
      if (userToken) config.headers.Authorization = `Bearer ${userToken}`;
    } else if (adminToken) {
      config.headers.Authorization = `Bearer ${adminToken}`;
    }
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const config = error.config;
    const url = config?.url || "";

    // Retry idempotent GET requests once on transient network / Render cold-start timeouts.
    if (
      !error.response &&
      config &&
      config.method?.toLowerCase() === "get" &&
      !config._retried
    ) {
      config._retried = true;
      await new Promise((resolve) => setTimeout(resolve, 1500));
      return api(config);
    }

    if (error.response?.status === 401) {
      if (url.startsWith("/admin") && !url.includes("/admin/login")) {
        localStorage.removeItem(TOKEN_KEY);
        window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
      } else if (
        isUserScopedUrl(url) &&
        !url.includes("/auth/login") &&
        !url.includes("/auth/register") &&
        !url.includes("/auth/forgot-password") &&
        !url.includes("/auth/reset-password")
      ) {
        localStorage.removeItem(USER_TOKEN_KEY);
        window.dispatchEvent(new Event(USER_SESSION_EXPIRED_EVENT));
      }
    }
    return Promise.reject(error);
  }
);

export function errorMessage(error, fallback) {
  if (!error.response) {
    if (error.code === "ECONNABORTED") {
      return "The server took too long to respond while waking up. Please try again.";
    }
    return "Cannot reach the server. Check that the Flask backend is running.";
  }
  return error.response.data?.error || fallback;
}

export function formatPrice(value) {
  const num = Number(value || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: num % 1 === 0 ? 0 : 2,
  }).format(num);
}
