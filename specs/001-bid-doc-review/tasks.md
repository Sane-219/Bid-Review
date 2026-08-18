# Tasks: 招投标文件智能审查平台基线功能

**Input**: Design documents from `/specs/001-bid-doc-review/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/rest-api.md,
quickstart.md

**Tests**: 宪法原则 V 强制测试先行（Red-Green-Refactor）与五层测试门禁，故本任务
清单包含契约/单元/集成/E2E/回归测试任务，且测试任务先于同故事实现任务。

**Organization**: 任务按用户故事分组（US1~US6），每个故事可独立实现、独立测试、
独立交付。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 可并行（不同文件、无未完成依赖）
- **[Story]**: 归属用户故事（US1~US6）；Setup/Foundational/Polish 阶段无故事标签
- 描述含精确文件路径

## Path Conventions

- Web app：后端 `app/backend/...`，前端 `app/frontend/...`，样例与标注
  `samples/...`（与 plan.md 结构一致）

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: 项目初始化与基础结构

- [x] T001 创建仓库骨架目录（app/frontend、app/backend、samples）按 plan.md 结构
- [x] T002 [P] 初始化后端依赖清单（版本按宪法基线固定）于 app/backend/requirements.txt
- [x] T003 [P] 初始化前端工程（Vite 6 + React 18 + TS，含 Zustand 5 / TanStack Query 5 /
      React Flow 11 / Dexie 4 依赖）于 app/frontend/package.json
- [x] T004 [P] 配置后端 lint/格式化（ruff）于 app/backend/pyproject.toml
- [x] T005 [P] 配置前端 TS 严格模式与 ESLint/Prettier 于 app/frontend/tsconfig.json、
      app/frontend/eslint.config.js

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: 所有用户故事共享的基础设施；未完成前任何故事不得开始

- [x] T006 实现核心配置与结构化日志于 app/backend/app/core/config.py、
      app/backend/app/core/logging.py
- [x] T007 搭建 SQLAlchemy 2.0 async 引擎（aiomysql、utf8mb4）与 Alembic 框架于
      app/backend/app/core/db.py、app/backend/alembic/env.py
- [x] T008 [P] 创建基础 ORM 模型（ReviewProject/Document/DocumentPage/
      ProcessingTask/AuditLog，字段与状态机按 data-model.md）于
      app/backend/app/models/project.py、document.py、task.py、audit.py
- [x] T009 编写初始迁移（含索引与枚举约束）于 app/backend/alembic/versions/0001_init.py
- [x] T010 搭建 BullMQ（Python 客户端）+ Memurai 队列基础设施与 worker 运行器于
      app/backend/app/core/queue.py、app/backend/app/workers/run.py
- [x] T011 [P] 实现脱敏网关客户端（超时/重试/熔断/审计头）与 AuditLog 写入于
      app/backend/app/integrations/llm_gateway.py、app/backend/app/core/audit.py
- [x] T012 实现 FastAPI 应用骨架、统一错误模型与 /health、/health/degradation 于
      app/backend/app/main.py、app/backend/app/api/health.py
- [x] T013 实现审查项目 API（创建/列表/详情/归档，contracts 之 /projects）于
      app/backend/app/api/projects.py、app/backend/app/schemas/project.py
- [x] T014 [P] 编写 health 与 projects 契约测试于 app/backend/tests/contract/test_health_projects.py
- [x] T015 搭建前端应用外壳、PWA Service Worker 与 Dexie 库 schema 于
      app/frontend/vite.config.ts、app/frontend/src/db/index.ts
- [x] T016 [P] 生成前端 API 客户端与契约类型于 app/frontend/src/services/api.ts、
      app/frontend/src/types/api.ts
- [x] T017 [P] 实现前端项目创建/列表页于 app/frontend/src/features/projects/

**Checkpoint**: 基础就绪——API/队列/网关客户端/离线外壳可用，用户故事可开始

---

## Phase 3: User Story 1 - 招标文件上传与扫描件识别 (Priority: P1) 🎯 MVP

**Goal**: 文档进得来、读得出：三类文档上传、异步识别、按页浏览、失败重试

**Independent Test**: 上传含扫描页的招标文件 → 任务进度可见 → 页面文本与置信度可
浏览 → 低置信页标记需人工复核（quickstart VS-1）

### Tests for User Story 1 ⚠️（先写并确认失败）

- [x] T018 [P] [US1] 契约测试：上传/页浏览/重试/重复 409 于
      app/backend/tests/contract/test_documents.py
- [x] T019 [P] [US1] 集成测试：OCR 分流管线（原生页/扫描页/低置信标记）于
      app/backend/tests/integration/test_ocr_pipeline.py

### Implementation for User Story 1

- [x] T020 [US1] 实现入库校验服务（格式白名单、加密/损坏检测、sha256 重复策略）于
      app/backend/app/services/ingest.py
- [x] T021 [US1] 实现文档 API（POST documents、GET pages、POST retry）于
      app/backend/app/api/documents.py、app/backend/app/schemas/document.py
- [x] T022 [US1] 实现 OCR worker（Unstructured 原生解析 + PaddleOCR 扫描页、页级
      置信度、checkpoint 断点续跑）于 app/backend/app/workers/ocr_worker.py
- [x] T023 [US1] 实现前端上传面板与任务进度（SSE/轮询）于
      app/frontend/src/features/documents/UploadPanel.tsx
- [x] T024 [US1] 实现前端按页浏览器（置信度与需人工复核标记）于
      app/frontend/src/features/documents/PageViewer.tsx

**Checkpoint**: US1 独立可用（MVP：文档数字化闭环）

---

## Phase 4: User Story 2 - 关键条款提取与证据定位 (Priority: P1)

**Goal**: 四类条款自动提取、证据跨度强制、原文跳转高亮、网关降级规则兜底

**Independent Test**: 对样例标书运行提取 → 四类齐全且含 excerpt/location → 原文高亮
跳转 → 断网演练降级标识生效（quickstart VS-2 + 降级演练）

### Tests for User Story 2 ⚠️

- [x] T025 [P] [US2] 契约测试：clauses 列表/详情/降级标识于
      app/backend/tests/contract/test_clauses.py
- [x] T026 [P] [US2] 单元测试：规则引擎四类模式与证据跨度于
      app/backend/tests/unit/test_rules_engine.py

### Implementation for User Story 2

- [x] T027 [US2] 创建 ExtractedClause 模型与迁移于 app/backend/app/models/clause.py、
      app/backend/alembic/versions/0002_clauses.py
- [x] T028 [US2] 实现规则引擎（资格条件/评分/废标/时间节点模式库）于
      app/backend/app/services/rules_engine.py
- [x] T029 [US2] 实现提取服务（网关结构化提取 + 熔断降级 + 证据非空校验）于
      app/backend/app/services/extraction.py
- [x] T030 [US2] 实现 extract worker（进度上报、checkpoint）于
      app/backend/app/workers/extract_worker.py
- [x] T031 [US2] 实现 clauses API 于 app/backend/app/api/clauses.py
- [x] T032 [US2] 实现前端条款视图（四类分组、原文跳转高亮抽屉）于
      app/frontend/src/features/clauses/

**Checkpoint**: US1 + US2 独立可用

---

## Phase 5: User Story 3 - 企业资质匹配与审查清单 (Priority: P1)

**Goal**: 资质库构建、双层匹配、满足/缺失/风险清单、双方证据、人工判定、离线可读

**Independent Test**: 上传资质 → 匹配 → 清单三态齐备且证据完整；临期证照 at_risk；
离线演练清单可读并自动同步（quickstart VS-3 + 离线演练）

### Tests for User Story 3 ⚠️

- [x] T033 [P] [US3] 单元测试：有效期硬规则（不覆盖/30 天临期阈值）于
      app/backend/tests/unit/test_validity_rules.py
- [x] T034 [P] [US3] 契约测试：qualifications/match/checklist/conclusions PATCH 于
      app/backend/tests/contract/test_matching.py

### Implementation for User Story 3

- [x] T035 [US3] 创建 QualificationItem/ReviewChecklist/MatchConclusion 模型与迁移于
      app/backend/app/models/matching.py、app/backend/alembic/versions/0003_matching.py
- [x] T036 [US3] 实现资质库构建服务（资质要素抽取、有效期解析、证据落库）于
      app/backend/app/services/qualifications.py
- [x] T037 [US3] 实现匹配引擎（确定性规则层 + LLM 语义层 + 矛盾检测 → at_risk/
      needs_human_review）于 app/backend/app/services/matching.py
- [x] T038 [US3] 实现 match worker（清单 version 递增、降级通知写入）于
      app/backend/app/workers/match_worker.py
- [x] T039 [US3] 实现匹配 API（qualifications、match、checklist?since_version、
      conclusions PATCH）于 app/backend/app/api/matching.py
- [x] T040 [US3] 实现 Dexie 清单离线缓存与增量同步（online 事件触发）于
      app/frontend/src/db/sync.ts
- [x] T041 [US3] 实现前端清单 UI（三态结论、证据抽屉、人工判定、降级横幅）于
      app/frontend/src/features/checklist/
- [x] T042 [US3] 建立匹配回归 harness（samples 标注集准确率/召回率门禁）于
      app/backend/tests/integration/test_matching_regression.py、samples/annotations/

**Checkpoint**: P1 价值闭环完成（上传→提取→清单）

---

## Phase 6: User Story 4 - 投标流程可视化与截止提醒 (Priority: P2)

**Goal**: 时间节点 → 交互式流程图、截止突出、3 天提醒、节点联动条款原文

**Independent Test**: 打开流程视图 → 节点有序且截止突出 → 临近节点 alert → 点击弹出
原文（quickstart VS-4）

### Tests for User Story 4 ⚠️

- [x] T043 [P] [US4] 契约测试：flow 节点/边/alert 语义于
      app/backend/tests/contract/test_flow.py

### Implementation for User Story 4

- [x] T044 [US4] 实现流程构建服务（timeline 条款 → nodes/edges、提醒阈值可配置）于
      app/backend/app/services/flow.py
- [x] T045 [US4] 实现 flow API 于 app/backend/app/api/flow.py
- [x] T046 [US4] 实现前端 React Flow 视图（自定义截止节点、条款抽屉联动、离线缓存）
      于 app/frontend/src/features/flow/

**Checkpoint**: US1~US4 独立可用

---

## Phase 7: User Story 5 - 审查报告导出 (Priority: P2)

**Goal**: ReportIR 同源渲染 Word/PDF（+xlsx 附录）、断点续跑、内容一致性凭证

**Independent Test**: 导出 → 两格式可打开且归一化全文一致 → 中断重试续跑成功
（quickstart VS-5 + 重试演练）

### Tests for User Story 5 ⚠️

- [x] T047 [P] [US5] 集成测试：双格式归一化全文一致性于
      app/backend/tests/integration/test_report_consistency.py

### Implementation for User Story 5

- [x] T048 [US5] 实现 ReportIR 构建器（章节/结论/证据/表格）于
      app/backend/app/services/report/ir.py
- [x] T049 [US5] 实现 docx/pdf/xlsx 三渲染器（同一 IR）于
      app/backend/app/services/report/renderers.py
- [x] T050 [US5] 实现 export worker（checkpoint、content_hash 写入）于
      app/backend/app/workers/export_worker.py
- [x] T051 [US5] 实现报告 API（创建/状态/下载）于 app/backend/app/api/reports.py
- [x] T052 [US5] 实现前端导出面板（状态轮询、三格式下载）于
      app/frontend/src/features/reports/

**Checkpoint**: US1~US5 独立可用

---

## Phase 8: User Story 6 - 历史投标书沉淀与复用 (Priority: P3)

**Goal**: 历史文档分块嵌入入库；缺失/风险结论给出历史引用与建议

**Independent Test**: 上传历史投标书 → missing 结论展示相关历史摘录与来源
（quickstart VS-6）

### Tests for User Story 6 ⚠️

- [x] T053 [P] [US6] 集成测试：历史检索与引用排序于
      app/backend/tests/integration/test_historical_references.py

### Implementation for User Story 6

- [x] T054 [US6] 实现嵌入与 LanceDB 适配器（multilingual-MiniLM、tender_chunks/
      historical_chunks 表）于 app/backend/app/integrations/embeddings.py、
      app/backend/app/integrations/lancedb.py
- [x] T055 [US6] 实现 embed worker（父子分块 1500/400、子块回溯父块）于
      app/backend/app/workers/embed_worker.py
- [x] T056 [US6] 实现引用服务与 /conclusions/{id}/references 于
      app/backend/app/services/references.py、app/backend/app/api/references.py
- [x] T057 [US6] 实现前端结论抽屉历史引用面板于
      app/frontend/src/features/checklist/ReferencesPanel.tsx

**Checkpoint**: 全部六个用户故事独立可用

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: 跨故事质量门禁与收尾

- [x] T058 编写 Playwright E2E 关键流程（上传→清单→导出）于
      app/frontend/tests/e2e/critical-flow.spec.ts
- [x] T059 [P] 编写 Playwright 离线演练 spec（离线可读 + 恢复同步）于
      app/frontend/tests/e2e/offline.spec.ts
- [x] T060 执行 quickstart.md 全量验证（VS-1~VS-6 + 降级/离线/重试/审计演练）
- [x] T061 性能验证 SC-001（100 页端到端 ≤10 分钟）并记录基线于 samples/baselines.md
- [x] T062 [P] 安全加固复核（审计完整性、配置敏感项、网关出口唯一性）于
      app/backend/app/core/
- [x] T063 编写根 README（启动/验证/门禁指引）于 README.md

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 无依赖，立即开始
- **Foundational (Phase 2)**: 依赖 Setup；阻塞所有用户故事
- **US1~US6 (Phase 3~8)**: 依赖 Foundational；故事间按优先级 P1→P2→P3 顺序交付
  - US2 依赖 US1 的文档/页面数据（读取 DocumentPage）
  - US3 依赖 US2 的 ExtractedClause
  - US4 依赖 US2 的 timeline 条款
  - US5 依赖 US3 的清单
  - US6 依赖 US3 的结论（引用挂载点）
- **Polish (Phase 9)**: 依赖目标故事完成

### Within Each User Story

- 测试先写并确认失败（宪法 TDD）→ 模型 → 服务 → worker/API → 前端集成
- 故事完成并独立验证后才进入下一优先级

### Parallel Opportunities

- Phase 1：T002~T005 相互并行
- Phase 2：T008、T011、T014、T016、T017 可与同阶段其他任务并行（不同文件）
- 每个故事内：标记 [P] 的测试任务并行；模型/服务/前端分文件部分可并行
- 人力充足时 US4 与 US5 可并行（均仅依赖 US2/US3 产出）

---

## Parallel Example: User Story 1

```text
# 测试先行（并行启动）:
Task: "T018 [P] [US1] 契约测试 ... test_documents.py"
Task: "T019 [P] [US1] 集成测试 ... test_ocr_pipeline.py"

# 后端与前端分线（部分并行）:
Task: "T020 [US1] ingest 服务"  →  T021 API  →  T022 worker
Task: "T023 [US1] 上传面板"  →  T024 页浏览器
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1 Setup → Phase 2 Foundational
2. Phase 3 US1 → **STOP & VALIDATE**（VS-1）→ 可演示 MVP（文档数字化）
3. 继续 US2 → US3 后达成 P1 完整价值闭环（审查清单）→ 演示/验收
4. US4/US5（P2）→ US6（P3）增量交付，每故事独立验证不破坏前序

### Incremental Delivery

- 每个 Checkpoint 均可独立测试与演示；回归门禁（T042）在 US3 后持续运行

---

## Notes

- [P] = 不同文件、无未完成依赖；[Story] 标签保证可追溯性
- 所有任务描述含精确文件路径；版本与选型以宪法基线为准，偏离需走修订程序
- 每个任务或逻辑组完成后提交；任一 Checkpoint 可停下独立验证
