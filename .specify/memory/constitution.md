<!--
Sync Impact Report
- Version change: (template scaffold, unversioned) → 1.0.0
- Change rationale: initial ratification; filled all placeholders based on the project
  positioning of "招投标文件智能审查平台" and the confirmed technology stack.
- Modified principles: none (initial fill)
- Added principles:
  - I. 数据安全与脱敏优先 (NON-NEGOTIABLE)
  - II. 本地优先与离线可用
  - III. 规格驱动开发 (NON-NEGOTIABLE)
  - IV. 异步任务与可观测状态
  - V. 测试先行与质量门禁
  - VI. 技术栈锁定与简洁性
- Added sections: 技术栈与架构约束; 开发工作流与质量门禁
- Removed sections: none
- Deferred TODOs: none
-->

# 招投标文件智能审查平台 Constitution

## Core Principles

### I. 数据安全与脱敏优先 (NON-NEGOTIABLE)

招标文件、企业资质与历史投标书为企业高度机密资产，以下规则不可协商：

- 所有 LLM 调用 MUST 经由企业脱敏网关（Anthropic Claude API）；禁止直连公网模型端点。
- 个人身份信息（PII）与商业秘密 MUST 在离开内网前完成脱敏；脱敏网关为唯一对外出口。
- 文档原件与派生数据 MUST NOT 上传任何第三方云存储；OCR、分块、嵌入与向量存储 MUST 全部在本地完成。
- 敏感数据的每次对外调用 MUST 记录审计日志（时间、数据类别、网关回执），保证可追溯。

Rationale：平台处理企业核心商务机密，一次泄露即造成不可逆损失，故安全约束优先于一切便利性。

### II. 本地优先与离线可用

- OCR（PaddleOCR + Unstructured.io）、分块（LangChain）、嵌入（sentence-transformers）
  与向量检索（LanceDB）MUST 全本地运行，不依赖外部服务。
- 前端 MUST 具备 PWA 离线能力（Dexie.js 4 / IndexedDB）：审查清单、流程图与历史记录
  MUST 可离线查看，网络恢复后自动同步。
- LLM 为唯一允许的外部依赖；LLM 网关不可用时系统 MUST 降级为规则匹配并给出明确
  降级提示，MUST NOT 崩溃或返回空结果。

Rationale：投标审查场景对可用性与保密性要求极高，本地优先同时满足两者。

### III. 规格驱动开发 (NON-NEGOTIABLE)

- 本项目采用 GitHub Spec Kit 工作流：constitution → specify → plan → tasks → implement。
- 禁止无规格写代码：任何功能 MUST 先存在于 spec（`specs/` 目录），再经 plan 与 tasks 分解。
- 任何功能 MUST 可追溯至 spec 条目；改变行为的代码变更 MUST 先更新对应 spec/plan/tasks 工件。
- 宪法与 spec 冲突时以宪法为准；spec 与代码冲突时以 spec 为准，代码 MUST 修正或先行修订 spec。

Rationale：规格驱动保证需求、实现与审查三者一致，避免 AI 辅助开发中的范围漂移。

### IV. 异步任务与可观测状态

- 耗时操作（OCR、分块、嵌入、逐项匹配、报告生成）MUST 提交至 BullMQ + Memurai 任务队列；
  禁止在 API 请求中同步阻塞执行。
- 每个任务 MUST 具有可查询状态（排队/运行中/成功/失败/重试中），并支持失败重试与断点续跑。
- 后端 MUST 提供结构化日志与任务进度事件；前端 MUST 以 TanStack Query 轮询或流式订阅展示进度。
- 每条“满足 / 缺失 / 存在风险”结论 MUST 携带证据来源（原文摘录、页码或定位），禁止无依据结论。

Rationale：文档处理耗时长，异步与可观测是体验基石；审查结论可举证才能被投标人员采信。

### V. 测试先行与质量门禁

- 关键业务流程（上传 → OCR → 提取 → 匹配 → 清单 → 报告导出）MUST 具备 Playwright E2E 覆盖。
- 后端 API MUST 具备契约测试；匹配引擎 MUST 具备基于标注样本集的准确率回归测试。
- 测试用例 MUST 先于实现编写并确认（Red-Green-Refactor）；禁止带着失败测试合入主分支。
- 全部代码 MUST 通过 TypeScript 严格模式与 lint；禁止引入 `any`（有理由并注释者除外）。

Rationale：审查结论的正确性直接影响投标决策，MUST 以自动化回归守护。

### VI. 技术栈锁定与简洁性

- “技术栈与架构约束”一节所列技术栈为唯一基线；引入新框架、库或外部服务 MUST 说明理由
  并按宪法修订程序批准。
- 遵循 YAGNI：不预建未要求的功能；不为假设性需求引入抽象层。
- 优先成熟稳定版本线；主版本升级 MUST 在 plan 阶段先行评估并记录。

Rationale：锁定技术栈降低集成与维护成本；简洁性保证系统可理解、可测试。

## 技术栈与架构约束

以下技术栈为项目唯一基线（版本为基线，升级遵循治理程序）：

| 层次 | 技术 |
|------|------|
| 前端 | React 18 + TypeScript + Vite 6 |
| 状态管理 | Zustand 5 + TanStack Query 5 |
| 流程图 | React Flow 11 |
| 离线存储 | Dexie.js 4（IndexedDB，PWA 离线） |
| 后端 | Python 3.10 + FastAPI 0.115 |
| ORM | SQLAlchemy 2.0 async + Alembic |
| 数据库 | MySQL 8.0（utf8mb4） |
| 向量库 | LanceDB（本地文件，无外部服务） |
| OCR | PaddleOCR + Unstructured.io（全本地） |
| 分块 | LangChain（父 1500 / 子 400 token） |
| 嵌入模型 | sentence-transformers（多语言 MiniLM） |
| LLM | Anthropic Claude API（经企业脱敏网关） |
| 任务队列 | BullMQ + Memurai（Windows Redis 兼容） |
| 报告导出 | ReportLab（PDF）+ python-docx + openpyxl |
| E2E 测试 | Playwright |

架构约束：

- 前后端分离：前端位于 `app/frontend/`，后端位于 `app/backend/`；二者仅通过 REST /
  WebSocket 通信，前端 MUST NOT 直接访问数据库或服务器文件系统。
- 数据库 schema 变更 MUST 通过 Alembic 迁移完成；禁止手工改表；字符集 MUST 为 utf8mb4。
- 分块策略固定为父 1500 / 子 400 token；调整 MUST 附嵌入检索效果评估（召回率对比）。
- 报告导出 MUST 同时支持 Word（python-docx）与 PDF（ReportLab）；两种格式 MUST 由同一
  数据源生成，保证内容一致。
- 部署目标为 Windows 内网环境；全部组件 MUST 可在 Windows 上运行（Memurai 作为
  Redis 兼容层）。

## 开发工作流与质量门禁

工作流：

1. `/speckit.constitution` 确立原则（本文件）。
2. `/speckit.specify` 产出功能规格；需求模糊时先以 `/speckit.clarify` 消歧。
3. `/speckit.plan` 产出实施计划；可以 `/speckit.checklist` 生成质量清单。
4. `/speckit.tasks` 分解可执行任务；实施前可以 `/speckit.analyze` 做一致性检查。
5. `/speckit.implement` 按任务执行；完成后以 `/speckit.converge` 评估并补齐剩余工作。

质量门禁（合入主分支前 MUST 全部通过）：

- 后端：单元与契约测试通过；Alembic 迁移可逆且在验证库执行通过。
- 前端：TypeScript 严格编译零错误；lint 通过。
- E2E：Playwright 关键流程通过。
- 匹配引擎：标注回归集上的准确率 / 召回率 MUST 不低于已记录基线。
- 评审：所有 PR / 审查 MUST 验证宪法合规性；偏离 MUST 记录理由或修正。

## Governance

- 宪法优先于所有其他项目实践；spec、plan、tasks 与代码均 MUST NOT 与之冲突。
- 修订程序：提出变更 → 记录变更理由与影响面 → 按语义化版本更新版本号 → 同步更新
  下游工件（spec / plan / tasks）。
- 版本化策略：MAJOR = 原则删除或重新定义；MINOR = 新增原则 / 章节或实质性扩展；
  PATCH = 措辞澄清、笔误修正等非语义 refinement。
- 合规审查：在每次 `/speckit.plan` 与 `/speckit.analyze` 阶段 MUST 审查方案是否违背
  本宪法原则，审查结论记录于相应工件。
- 复杂度 MUST 被证明合理；对原则的任何偏离 MUST 作为例外记录于对应 spec / plan 并获批准。
- 运行时开发指引使用 Spec Kit 工作流文件（`.specify/`）与规格目录（`specs/`）。

**Version**: 1.0.0 | **Ratified**: 2026-08-17 | **Last Amended**: 2026-08-17
