// Playwright E2E：离线演练（离线可读 + 恢复同步）（T059）。
// 验证：在线时写入 Dexie 缓存 → 断网后应用展示离线模式 → 恢复联网后状态复位。
import { expect, test } from "@playwright/test";

const SEED_BUNDLE = {
  checklist: {
    id: "offline-checklist",
    project_id: "offline-demo",
    version: 1,
    degraded: false,
    degraded_note: null,
    generated_at: "2026-08-17T09:00:00",
  },
  conclusions: [
    {
      id: "offline-conclusion-1",
      checklist_id: "offline-checklist",
      project_id: "offline-demo",
      clause_id: "offline-clause",
      qualification_id: null,
      result: "satisfied",
      reason: "离线缓存样例结论",
      requirement_excerpt: "投标人须具备一级资质",
      evidence_excerpt: "我公司持有一级资质证书",
      needs_human_review: false,
      human_override: null,
    },
  ],
};

test("offline: 断网显示离线模式，恢复联网后自动复位", async ({ page, context }) => {
  await page.goto("/");
  await expect(page.getByText("招投标文件智能审查平台")).toBeVisible();

  // 模拟在线期间已同步的清单缓存（与 src/db/index.ts 的 Dexie schema 一致）。
  await page.evaluate(async (bundle) => {
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
      const req = indexedDB.open("bid-review", 1);
      req.onupgradeneeded = () => {
        req.result.createObjectStore("checklists", { keyPath: "project_id" });
        req.result.createObjectStore("flows", { keyPath: "project_id" });
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction("checklists", "readwrite");
      tx.objectStore("checklists").put({
        project_id: "offline-demo",
        version: 1,
        bundle,
        synced_at: new Date().toISOString(),
      });
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  }, SEED_BUNDLE);

  // PWA Service Worker 已注册（离线外壳可用）。
  const swActive = await page.evaluate(async () => {
    const reg = await navigator.serviceWorker.getRegistration();
    return reg !== undefined;
  });
  expect(swActive).toBe(true);

  // 断网：展示离线模式徽标。
  await context.setOffline(true);
  await page.reload();
  await expect(page.getByText("离线模式")).toBeVisible();

  // 恢复联网：徽标消失（online 事件触发重同步）。
  await context.setOffline(false);
  await page.reload();
  await expect(page.getByText("离线模式")).toHaveCount(0);
});
