import axios from "axios";

// Only the server URL lives here. The Gemini API key stays on the server.
export const api = axios.create({ baseURL: `${import.meta.env.VITE_API_URL}/api` });

const TOKEN_KEY = "nova-token";

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

// Every request of a logged-in owner carries their token
api.interceptors.request.use((config) => {
  const token = tokenStore.get();
  // A request that brings its own token (the two-factor login step) keeps it
  if (token && !config.headers.Authorization) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export function getErrorMessage(err) {
  const detail = err.response?.data?.detail;
  if (Array.isArray(detail)) {
    // FastAPI validation errors: [{loc: [..., "field"], msg}]
    return detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join("; ");
  }
  return detail?.toString() || err.message || "Something went wrong";
}
