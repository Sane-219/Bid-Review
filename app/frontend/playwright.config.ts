import { defineConfig } from "@playwright/test";

// E2E 配置（T058/T059）：前端 vite dev（5173）+ 后端 FastAPI（8010）。
// 运行前先启动：uvicorn app.main:app（后端）与 npm run dev（前端）。
export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 90_000,
  retries: 0,
  use: {
    baseURL: "http://localhost:5173",
    viewport: { width: 1400, height: 900 },
    trace: "on-first-retry",
  },
});
