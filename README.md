# 招投标文件智能审查平台

上传招标文件 / 企业资质 / 历史投标书 → OCR 识别扫描件 → 提取资格条件、评分标准、
废标条款、时间节点 → 资质逐项匹配 → 生成「满足 / 缺失 / 存在风险」检查清单 →
React Flow 投标流程可视化 → 导出 Word/PDF/Excel 审查报告。

- 规格与设计：`specs/001-bid-doc-review/`（spec.md、plan.md、data-model.md、
  contracts/rest-api.md、quickstart.md、tasks.md）
- 性能基线与验证记录：`samples/baselines.md`
- 开发宪法：`.specify/memory/constitution.md`（版本 v1.0.0）

## 技术栈

| 层 | 选型 |
|----|------|
| 前端 | React 18 + TypeScript + Vite 6、Zustand 5、TanStack Query 5、React Flow 11、Dexie 4（PWA 离线） |
| 后端 | Python 3.10+、FastAPI、SQLAlchemy 2.0 async、Alembic、MySQL 8.0（utf8mb4） |
| 队列 | BullMQ（Redis 协议）+ Memurai，worker 独立进程 |
| 识别 | Unstructured（原生文档）+ PaddleOCR（扫描页），全本地 |
| 检索 | LangChain 分块 + paraphrase-multilingual-MiniLM + LanceDB |
| LLM | 仅经企业脱敏网关（熔断降级 + 审计回执），无直连公网模型 |
| 报告 | ReportIR 同源渲染 docx（python-docx）/ pdf（ReportLab）/ xlsx（openpyxl） |

## 目录结构

```text
app/backend     FastAPI 应用、workers、迁移、测试（contract/unit/integration）
app/frontend    Vite + React PWA、Dexie 离线层、Playwright E2E
samples/        样例 PDF 生成脚本、匹配标注集、性能基准、基线记录
specs/          Spec Kit 规格产物（001-bid-doc-review）
```

## 启动

### 零外部依赖开发模式（本地体验推荐）

仓库自带 `app/backend/.env`（SQLite + 内存队列），无需 MySQL / Memurai：
workers 随 API 进程内运行，只需两个终端。

```powershell
cd app/backend
.\.venv\Scripts\python.exe -m alembic upgrade head   # 一次性建表
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8010   # 终端 1（日志含 queue=memory）

cd app/frontend
npm.cmd run dev                                       # 终端 2，http://localhost:5173
```

端到端冒烟（上传样例 → OCR → 提取 → 匹配 → 清单）：

```powershell
.\.venv\Scripts\python.exe samples\e2e_smoke.py      # 默认打 http://127.0.0.1:8010
```

### 生产形态（三终端）

```powershell
# 终端 1：API（先完成一次性安装：venv + pip install -r requirements.txt + alembic upgrade head；
# 并经 BID_DATABASE_URL / BID_REDIS_URL 注入 MySQL 8.0 与 Memurai 连接）
cd app/backend; uvicorn app.main:app --port 8010      # BID_QUEUE_BACKEND 保持默认 bull

# 终端 2：workers（OCR/提取/匹配/嵌入/导出，独立进程消费 BullMQ）
cd app/backend; python -m app.workers.run

# 终端 3：前端（先 npm install）
cd app/frontend; npm.cmd run dev          # http://localhost:5173
```

关键环境变量（`BID_` 前缀，见 `app/backend/app/core/config.py`）：
`BID_DATABASE_URL`、`BID_REDIS_URL`、`BID_LLM_GATEWAY_URL`、`BID_LLM_GATEWAY_TOKEN`。
生产部署 MUST 通过环境变量注入数据库与网关凭据，禁止使用默认值。

## 验证门禁

```powershell
cd app/backend
.\.venv\Scripts\python.exe -m pytest tests -q                 # 40 passed（契约/单元/集成）
.\.venv\Scripts\python.exe -m pytest tests/integration/test_matching_regression.py -q  # 匹配回归门禁（≥95%）
.\.venv\Scripts\python.exe -m ruff check app tests            # lint

cd app/frontend
npm.cmd run build                                             # tsc + vite + PWA
npm.cmd run lint                                              # ESLint（strict）
npx playwright test                                           # E2E（需先启动前后端）
```

Quickstart 全场景验证（VS-1~VS-6 + 降级/离线/重试/审计演练）见
`specs/001-bid-doc-review/quickstart.md`，自动化覆盖矩阵见 `samples/baselines.md`。

## 韧性与安全要点

- **降级**：LLM 网关熔断（连续 3 次失败 → 开路 60s）时，提取/匹配自动回退规则引擎，
  清单携带 `degraded/degraded_note`，`GET /api/v1/health/degradation` 暴露状态。
- **离线**：清单与流程图缓存于 IndexedDB（Dexie），断网可读；`online` 事件触发
  `since_version` 增量同步。
- **断点续跑**：所有长任务以 checkpoint 持久化进度，失败重试自断点继续。
- **证据强制**：条款缺失 excerpt/page_no 即丢弃；结论双方证据落库（FR-008）。
- **安全复核（T062，2026-08-17）**：LLM 出口唯一（`app/integrations/llm_gateway.py`，
  全仓仅此一处 httpx 外呼）；网关调用全部写入审计（payload 哈希 + 回执，不落原文）；
  token 仅经环境变量注入且不出现在日志；默认数据库凭据已移除。

## 重依赖说明

PaddleOCR / Unstructured / sentence-transformers / LanceDB / langchain-text-splitters
均为惰性导入：未安装时测试以 fake 注入覆盖（40 passed），生产环境安装后按
`samples/perf_benchmark.py` 同口径补测 OCR 端到端时延（SC-001 ≤10 分钟）。
