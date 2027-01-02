import path from "path";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
  server: {
    // ログインが無いので、ほかの端末からは開けないようにする
    host: "127.0.0.1",
    port: 5173,
    // ブラウザから見て画面と API が同じドメインになるよう、/api を backend に転送する
    proxy: {
      "/api": {
        target: process.env.API_PROXY_TARGET ?? "http://127.0.0.1:8000",
      },
    },
  },
});
