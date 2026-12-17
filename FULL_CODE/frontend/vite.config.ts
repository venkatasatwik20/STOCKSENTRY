import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// During development the frontend calls /api/* and Vite forwards it to FastAPI,
// so no CORS setup or hard-coded backend URL is needed in the browser code.
export default defineConfig({
  plugins: [react()],
  // Only variables starting with VITE_ ever reach browser code; keep secrets out of them.
  envPrefix: "VITE_",
  build: {
    // No source maps in the public build.
    sourcemap: false,
    rollupOptions: {
      output: {
        // Keep the charting library in its own cacheable file.
        manualChunks: { charts: ["recharts"], vendor: ["react", "react-dom", "react-router-dom"], motion: ["gsap", "lenis"] },
      },
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.VITE_API_TARGET ?? "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  preview: {
    port: 4173,
    proxy: {
      "/api": { target: process.env.VITE_API_TARGET ?? "http://127.0.0.1:8000", changeOrigin: true },
    },
  },
});
