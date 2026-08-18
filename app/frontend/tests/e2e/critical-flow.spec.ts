// Playwright E2E：关键流程（创建 → 上传 → 提取 → 匹配 → 导出）（T058）。
// 前置：后端 uvicorn（8010）+ 前端 vite dev（5173）均已启动；
//       OCR 重依赖（unstructured/paddleocr）已安装，否则识别任务会失败。
import { expect, test } from "@playwright/test";
import path from "node:path";

const SAMPLE_PDF = path.resolve(__dirname, "..", "..", "..", "..", "samples", "tender_sample.pdf");

test("critical flow: 上传 → 清单 → 导出", async ({ page }) => {
  const projectName = `E2E-${Date.now()}`;

  // 1. 创建项目
  await page.goto("/");
  await page.getByPlaceholder("输入审查项目名称").fill(projectName);
  await page.getByRole("button", { name: "新建审查项目" }).click();
  await page.getByText(projectName).first().click();

  // 2. 上传招标文件并等待 OCR 完成
  await page.setInputFiles('input[type="file"]', SAMPLE_PDF);
  await page.getByRole("button", { name: "上传并识别" }).click();
  await expect(page.getByText("已上传并进入 OCR 识别队列")).toBeVisible();
  await expect(page.getByText("已完成").first()).toBeVisible({ timeout: 300_000 });

  // 3. 提取条款（规则兜底，无需 LLM）
  await page.getByRole("button", { name: "关键条款" }).click();
  await page.getByRole("button", { name: "提取条款" }).click();
  await expect(page.getByText("资格条件").first()).toBeVisible({ timeout: 120_000 });
  await expect(page.getByText("废标条款").first()).toBeVisible();

  // 4. 匹配生成清单
  await page.getByRole("button", { name: "审查清单" }).click();
  await page.getByRole("button", { name: "执行匹配" }).click();
  await expect(page.getByText("清单版本").first()).toBeVisible({ timeout: 120_000 });

  // 5. 导出 Word 报告并等待就绪
  await page.getByRole("button", { name: "报告导出" }).click();
  await page.getByRole("button", { name: "导出 Word (.docx)" }).click();
  await expect(
    page.locator("table.data", { hasText: "DOCX" }).getByText("已完成").first(),
  ).toBeVisible({ timeout: 120_000 });
  await expect(page.getByRole("link", { name: "下载" }).first()).toBeVisible();
});
