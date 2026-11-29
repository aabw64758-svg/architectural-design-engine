import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const { VITE_API_TARGET } = loadEnv(mode, ".", "VITE_");
  const target = VITE_API_TARGET || "http://127.0.0.1:8000";

  return {
    plugins: [react()],
    server: {
      host: "127.0.0.1",
      strictPort: true,
      proxy: { "/api": { target } },
    },
    preview: {
      host: "127.0.0.1",
      strictPort: true,
      proxy: { "/api": { target } },
    },
  };
});
