import axios from "axios";

const API_BASE = import.meta.env.VITE_API_URL || "";

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("kb_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 && localStorage.getItem("kb_token")) {
      // Clear expired token if /me or protected call rejects it
      const url = err.config?.url || "";
      if (!url.includes("/api/auth/login") && !url.includes("/api/auth/signup")) {
        localStorage.removeItem("kb_token");
        localStorage.removeItem("kb_user");
        window.dispatchEvent(new Event("kb-auth-expired"));
      }
    }
    return Promise.reject(err);
  }
);

export function getWsUrl(matchId = "demo", since = 0) {
  const configured = import.meta.env.VITE_WS_URL;
  if (configured) {
    const clean = configured.replace(/\/$/, "");
    return `${clean}/ws?matchId=${encodeURIComponent(matchId)}&since=${encodeURIComponent(since)}`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.host;
  return `${protocol}//${host}/ws?matchId=${encodeURIComponent(matchId)}&since=${encodeURIComponent(since)}`;
}

export function extractErrorMessage(err, fallback = "Something went wrong") {
  return (
    err?.response?.data?.detail ||
    err?.response?.data?.message ||
    err?.message ||
    fallback
  );
}
