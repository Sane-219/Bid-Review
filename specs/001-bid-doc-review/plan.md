# Implementation Plan: 招投标文件智能审查平台基线功能

**Branch**: `001-bid-doc-review` | **Date**: 2026-08-17 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-bid-doc-review/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command; its definition describes the execution workflow.

## Summary

为投标专员提供一站式投标审查闭环：上传招标文件/企业资质/历史投标书 → 扫描件识别 →
四类关键条款（资格条件/评分标准/废标条款/时间节点）提取与证据定位 → 资质逐项匹配
生成“满足/缺失/存在风险”清单 → 投标流程可视化 → Word/PDF 报告导出。技术路线采用
宪法锁定的全栈：React 18 + TS + Vite 6 前端（Zustand/TanStack Query/React Flow/
Dexie PWA 离线），Python 3.10 + FastAPI 后端（SQLAlchemy 2.0 async + Alembic +
MySQL 8.0），BullMQ + Memurai 异步任务，PaddleOCR + Unstructured 本地识别，
LangChain 分块 + multilingual-MiniLM 嵌入 + LanceDB 本地向量检索，Claude 经企业
脱敏网关做语义提取/匹配（不可用时规则降级），ReportLab + python-docx + openpyxl
同源双格式报告。详见 [research.md](research.md)。

## Technical Context

**Language/Version**: 前端 TypeScript 5（React 18）；后端 Python 3.10

**Primary Dependencies**: FastAPI 0.115、SQLAlchemy 2.0 async、Alembic、bullmq
（Python 客户端）、paddleocr、unstructured、langchain、sentence-transformers、
lancedb、reportlab、python-docx、openpyxl；前端 Vite 6、Zustand 5、
TanStack Query 5、React Flow 11、Dexie.js 4

**Storage**: MySQL 8.0（utf8mb4）存业务实体；LanceDB 本地文件存向量；服务器本地
文件系统存原件/页图/报告；浏览器 IndexedDB（Dexie）存离线快照

**Testing**: pytest（contract/integration/unit）+ 匹配准确率回归脚本；Playwright
（E2E）；报告一致性比对脚本

**Target Platform**: Windows 内网服务器 + 现代浏览器（PWA）；Memurai 作为
Redis 兼容层

**Project Type**: web-application（前后端分离：app/frontend + app/backend）

**Performance Goals**: 100 页招标文件“上传→清单”端到端 ≤10 分钟（SC-001）；
提取覆盖率 ≥90%（SC-002）；匹配准确率 ≥85%（SC-003）

**Constraints**: 全本地处理、LLM 仅经脱敏网关、离线可用、证据强制、异步可观测、
降级不失败；utf8mb4 全链路中文支持

**Scale/Scope**: v1 单机本地单用户；单项目文档量级 ≤ 千页；并发任务 ≤ 10

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Pre-Phase 0 门禁：PASS**

| 原则 | 状态 | 设计证据 |
|------|------|----------|
| I 数据安全与脱敏优先 | PASS | 统一网关客户端为唯一出口（R-10）；原件/派生数据全本地；AuditLog append-only（data-model） |
| II 本地优先与离线可用 | PASS | OCR/嵌入/向量全本地（R-02/R-04）；Dexie+PWA 离线与增量同步（R-06）；网关不可用规则降级（R-03） |
| III 规格驱动开发 | PASS | 本 plan 完全派生自 spec 001；FR 编号贯穿 contracts 与 quickstart |
| IV 异步任务与可观测 | PASS | 六类任务全部入队（R-01）；ProcessingTask 状态机+checkpoint；结论证据强制（MatchConclusion 校验） |
| V 测试先行与质量门禁 | PASS | contract/unit/integration/E2E/回归五层测试入口（quickstart）；SC 指标即门禁 |
| VI 技术栈锁定与简洁性 | PASS | 全部选型出自宪法基线表；bullmq-python 为锁定 BullMQ 的 Python 实现、aiomysql 为锁定 ORM 的驱动实现（R-01/R-08），未引入新栈层 |

**Post-Phase 1 复评：PASS**

- data-model：`tender_evidence` 非空约束落实 FR-008/原则 IV；有效期硬规则落实
  FR-009；AuditLog 落实 FR-017/原则 I。
- contracts：降级标识与 `since_version` 增量语义落实 FR-013/FR-014/原则 II。
- quickstart：降级/离线/重试/审计四项韧性演练落实原则 I/II/IV；回归门禁落实
  原则 V。
- 无新增宪法外依赖；无违反门禁项，Complexity Tracking 无需记录。

## Project Structure

### Documentation (this feature)

```text
specs/001-bid-doc-review/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
│   └── rest-api.md
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

```text
app/
├── frontend/
│   ├── src/
│   │   ├── components/        # 通用组件：证据抽屉、进度条、复核标记等
│   │   ├── features/
│   │   │   ├── projects/      # 审查项目创建/列表/归档
│   │   │   ├── documents/     # 三类文档上传与按页浏览
│   │   │   ├── clauses/       # 四类条款展示与原文跳转高亮
│   │   │   ├── checklist/     # 满足/缺失/风险清单与人工判定
│   │   │   ├── flow/          # React Flow 投标流程图与截止提醒
│   │   │   └── reports/       # 双格式导出与下载
│   │   ├── services/          # API 客户端 + SSE 订阅
│   │   ├── stores/            # Zustand：UI 状态、离线待同步队列
│   │   ├── db/                # Dexie 离线缓存与增量同步
│   │   └── types/             # 由 contracts/ 派生的类型定义
│   └── tests/e2e/             # Playwright 关键流程
├── backend/
│   ├── app/
│   │   ├── api/               # FastAPI 路由（与 contracts/rest-api.md 一一对应）
│   │   ├── schemas/           # Pydantic 请求/响应模型
│   │   ├── models/            # SQLAlchemy 2.0 ORM（见 data-model.md）
│   │   ├── services/          # 领域服务：extraction/matching/flow/report
│   │   ├── workers/           # bullmq workers：ocr/chunk+embed/match/export
│   │   ├── integrations/      # 适配器：paddleocr/unstructured/llm-gateway/
│   │   │                      #   sentence-transformers/lancedb
│   │   └── core/              # 配置、日志、审计、熔断器
│   ├── alembic/               # 可逆迁移（utf8mb4）
│   └── tests/
│       ├── contract/
│       ├── integration/
│       └── unit/
samples/                        # 样例文档 + 人工标注回归基线（验证门禁数据）
```

**Structure Decision**: 采用宪法“技术栈与架构约束”指定的前后端分离布局
（`app/frontend/` + `app/backend/`），仅经 REST/SSE 通信；后端内部按
api/schemas/models/services/workers/integrations/core 分层，worker 独立进程
运行以隔离重计算；`samples/` 独立于应用代码，作为回归门禁数据。

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

无违反门禁项，无需记录。
