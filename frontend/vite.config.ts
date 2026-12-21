import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig(({ command, mode }) => {
  if (command === "build" && mode === "production") {
    const values = loadEnv(mode, process.cwd(), "VITE_");
    const apiUrl = process.env.VITE_API_BASE_URL?.trim() || values.VITE_API_BASE_URL?.trim();
    if (!apiUrl) {
      throw new Error("Set VITE_API_BASE_URL to the Render backend URL including /api/v1 before building.");
    }
    const url = new URL(apiUrl);
    const loopback = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
    if (
      (url.protocol !== "https:" && !(loopback && url.protocol === "http:")) ||
      url.username || url.password || url.search || url.hash ||
      url.pathname.replace(/\/+$/, "") !== "/api/v1"
    ) {
      throw new Error("VITE_API_BASE_URL must be an HTTPS API URL ending in /api/v1 (HTTP is allowed for localhost).");
    }
  }
  return {
    plugins: [react(), tailwindcss()],
    server: { port: 5000, strictPort: true },
    preview: { port: 4173, strictPort: true },
  };
});
