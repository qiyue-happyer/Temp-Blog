import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

// The dev server proxies /api and /media to FastAPI so cookies stay same-origin.
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/media": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/rss.xml": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/atom.xml": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/sitemap.xml": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/robots.txt": { target: "http://127.0.0.1:8000", changeOrigin: false },
    },
  },
  build: {
    outDir: "dist",
    assetsDir: "assets",
    sourcemap: false,
    chunkSizeWarningLimit: 900,
  },
});
