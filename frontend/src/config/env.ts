const configuredUrl = import.meta.env.VITE_API_BASE_URL?.trim();

export const env = Object.freeze({
  apiBaseUrl: (configuredUrl || "http://127.0.0.1:8000/api/v1").replace(
    /\/+$/,
    ""
  ),
});
