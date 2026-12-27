import tailwindcss from "@tailwindcss/vite";
import basicSsl from "@vitejs/plugin-basic-ssl";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The browser sees one origin, so the login cookie works and the API needs no CORS.
// changeOrigin stays off: the backend compares Host with Origin and refuses a changed Host.
const proxy = {
  "/api": { target: process.env.API_URL ?? "http://127.0.0.1:8000", changeOrigin: false },
};

export default defineConfig(({ mode }) => ({
  // `--mode https` makes a certificate of its own, because Safari refuses the login cookie over http.
  plugins: [react(), tailwindcss(), mode === "https" && basicSsl()],
  server: { proxy },
  preview: { proxy },
  test: {
    include: ["src/**/*.test.{ts,tsx}"],
    environment: "jsdom",
    setupFiles: ["src/test/setup.ts"],
    restoreMocks: true,
    coverage: {
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/api/schema.ts", "src/main.tsx", "src/test/**", "src/**/*.test.{ts,tsx}"],
      thresholds: { statements: 85, branches: 80 },
    },
  },
}));
