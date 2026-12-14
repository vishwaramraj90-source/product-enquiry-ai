import axios from "axios";

export const TOKEN_KEY = "pea_admin_token";
export const SESSION_EXPIRED_EVENT = "pea:session-expired";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api",
  timeout: 20000,
});

export function getImageUrl(url) {
  const value = String(url || "").trim();
  if (!value) return "";
  if (!value.startsWith("/")) return value;

  const backendUrl = import.meta.env.VITE_API_BASE_URL;
  if (!backendUrl) return value;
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
  (error) => {
    const url = error.config?.url || "";
    if (error.response?.status === 401 && !url.includes("/admin/login")) {
      localStorage.removeItem(TOKEN_KEY);
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    }
    return Promise.reject(error);
  }
);

export function errorMessage(error, fallback) {
  if (!error.response) {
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