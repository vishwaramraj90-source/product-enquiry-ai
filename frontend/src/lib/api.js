import axios from "axios";

export const TOKEN_KEY = "pea_admin_token";
export const SESSION_EXPIRED_EVENT = "pea:session-expired";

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

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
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

    if (error.response?.status === 401 && !url.includes("/admin/login")) {
      localStorage.removeItem(TOKEN_KEY);
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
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
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
  }).format(value);
}
