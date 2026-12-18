import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

export default defineConfig(({ command }) => ({
  plugins: [react()],
  // Built assets are served by Django under /static/ (see caloriecount/settings.py).
  base: command === "build" ? "/static/" : "/",
  server: {
    proxy: { "/api": backend },
  },
}));
