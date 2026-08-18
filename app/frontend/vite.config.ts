import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa";

// T015：前端应用外壳 + PWA Service Worker（离线可用，宪法原则 II）。
export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      manifest: {
        name: "招投标文件智能审查平台",
        short_name: "招投标审查",
        description: "招投标文件智能审查：资质匹配、流程预警与报告导出（支持离线）",
        theme_color: "#1f6feb",
        background_color: "#ffffff",
        display: "standalone",
        icons: [
          { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
        ],
      },
      workbox: {
        globPatterns: ["**/*.{js,css,html,svg,png,ico,woff2}"],
        navigateFallbackDenylist: [/^\/api\//],
      },
    }),
  ],
  server: {
    port: 5173,
    proxy: {
      // 8010：避开 Windows Hyper-V 动态端口排除范围（7910–8009，winerror 10013）
      "/api": { target: "http://localhost:8010", changeOrigin: true },
    },
  },
});
